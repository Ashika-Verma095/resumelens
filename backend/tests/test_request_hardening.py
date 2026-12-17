"""Endpoint tests for limits, headers, logging hygiene, and stateless uploads."""

from dataclasses import replace
import asyncio
import builtins
from io import BytesIO
import io
import tempfile
import time

from docx import Document
from fastapi.testclient import TestClient

from app import main
from app.config import settings
from app.limiting import ConcurrencyGate, RateLimiter


class FakeEmbedder:
    """Return deterministic vectors without loading or downloading models."""

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [[1.0, 0.0], [1.0, 0.0]]


def _docx(name: str = "Synthetic Candidate", email: str = "candidate@example.invalid") -> bytes:
    """Build a generated resume document in memory."""
    output = BytesIO()
    document = Document()
    for line in [
        name, "Software Engineer", email, "+1 555 555 0100", "SUMMARY",
        "Software engineer focused on reliable Python services and applications.",
        "SKILLS", "Python, FastAPI, SQL", "EXPERIENCE", "2020 - Present",
        "- Built Python services with FastAPI and SQL.", "EDUCATION", "Computing degree",
        "PROJECTS", "Python reporting application.",
    ]:
        document.add_paragraph(line)
    document.save(output)
    return output.getvalue()


def _jd() -> str:
    """Return a synthetic valid-length job description."""
    return "Seeking a Python engineer with FastAPI and SQL experience. " + "Build dependable services and collaborate across teams. " * 2


def _client() -> TestClient:
    """Build a client with deterministic dependencies and a clean rate-limit store."""
    main.app.dependency_overrides[main.get_embedder] = lambda: FakeEmbedder()
    main.app.dependency_overrides[main.get_llm_client] = lambda: None
    main._rate_limiter = RateLimiter(settings.rate_limit_per_minute, settings.rate_limit_per_day)
    main._analysis_gate = ConcurrencyGate(settings.max_concurrent_analyses)
    return TestClient(main.app)


def _post(client: TestClient, *, headers: dict[str, str] | None = None):
    """Submit the in-memory generated fixture to the analyze route."""
    return client.post(
        "/api/analyze",
        files={"resume_file": ("generated.docx", _docx())},
        data={"job_description": _jd()},
        headers=headers,
    )


def test_request_id_and_security_headers_are_added() -> None:
    response = _post(_client())
    assert response.status_code == 200
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["referrer-policy"] == "no-referrer"
    assert response.headers["cache-control"] == "no-store"
    assert len(response.headers["x-request-id"]) == 32


def test_rate_limit_returns_429_retry_after_and_health_is_exempt() -> None:
    client = _client()
    main._rate_limiter = RateLimiter(1, 100)

    assert client.get("/api/health").status_code == 200
    assert client.get("/api/health").status_code == 200
    assert _post(client).status_code == 200
    limited = _post(client)
    assert limited.status_code == 429
    assert limited.json() == {"error": "Analysis rate limit exceeded. Try again later."}
    assert limited.headers["retry-after"] == "60"
    assert limited.headers.get("x-request-id")


def test_forwarded_for_spoof_is_ignored_by_default() -> None:
    client = _client()
    main._rate_limiter = RateLimiter(1, 100)

    assert _post(client, headers={"X-Forwarded-For": "198.51.100.1"}).status_code == 200
    blocked = _post(client, headers={"X-Forwarded-For": "203.0.113.8"})
    assert blocked.status_code == 429


def test_rate_limit_resets_with_injected_clock() -> None:
    now = [0.0]
    client = _client()
    main._rate_limiter = RateLimiter(1, 10, clock=lambda: now[0])

    assert _post(client).status_code == 200
    assert _post(client).status_code == 429
    now[0] = 60.0
    assert _post(client).status_code == 200


def test_cors_allows_only_configured_origin_and_methods() -> None:
    client = _client()
    allowed = client.options(
        "/api/analyze",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert allowed.status_code == 200
    assert allowed.headers["access-control-allow-origin"] == "http://localhost:5173"
    methods = {item.strip() for item in allowed.headers["access-control-allow-methods"].split(",")}
    assert methods == {"GET", "POST", "OPTIONS"}
    assert "*" not in allowed.headers.get("access-control-allow-origin", "")

    denied = client.options(
        "/api/analyze",
        headers={"Origin": "https://attacker.invalid", "Access-Control-Request-Method": "POST"},
    )
    assert "access-control-allow-origin" not in denied.headers


def test_oversized_content_length_is_rejected_before_body_parse() -> None:
    client = _client()
    response = client.post(
        "/api/analyze",
        content=b"ignored",
        headers={"Content-Length": str(main.MAX_REQUEST_BODY_BYTES + 1)},
    )
    assert response.status_code == 413
    assert response.json().get("error")
    assert response.headers.get("x-request-id")


def test_streamed_body_limit_rejects_oversize_without_content_length() -> None:
    sent = []
    called_application = False

    async def application(_scope, _receive, _send):
        nonlocal called_application
        called_application = True

    async def receive():
        return {"type": "http.request", "body": b"12345", "more_body": False}

    async def send(message):
        sent.append(message)

    async def run():
        middleware = main.InMemoryUploadMiddleware(application, max_body_bytes=4)
        await middleware(
            {"type": "http", "path": "/api/analyze", "method": "POST", "headers": []},
            receive,
            send,
        )

    asyncio.run(run())
    assert not called_application
    start = next(message for message in sent if message["type"] == "http.response.start")
    body = next(message for message in sent if message["type"] == "http.response.body")
    assert start["status"] == 413
    assert b'"error"' in body["body"]


def test_analysis_timeout_keeps_slot_until_worker_finishes(monkeypatch) -> None:
    client = _client()
    monkeypatch.setattr(main, "settings", replace(settings, analyze_timeout_seconds=1.0 / 100))
    main._analysis_gate = ConcurrencyGate(1)

    def slow_analysis(*_args):
        time.sleep(0.25)
        raise RuntimeError("finished synthetic slow analysis")

    monkeypatch.setattr(main, "_analyze_bytes", slow_analysis)
    timed_out = _post(client)
    assert timed_out.status_code == 504
    assert timed_out.json().get("error")
    assert timed_out.headers.get("x-request-id")

    busy = _post(client)
    assert busy.status_code == 503
    assert busy.headers["retry-after"] == str(main.RETRY_AFTER_BUSY_SECONDS)
    time.sleep(0.3)
    assert main._analysis_gate.active == 0


def test_resume_name_and_email_never_appear_in_request_logs(caplog) -> None:
    name = "SyntheticLogMarkerZeta"
    email = "synthetic-log-marker@example.invalid"
    client = _client()
    response = client.post(
        "/api/analyze",
        files={"resume_file": ("generated.docx", _docx(name, email))},
        data={"job_description": _jd()},
    )
    assert response.status_code == 200
    combined_logs = "\n".join(record.getMessage() for record in caplog.records)
    assert name not in combined_logs
    assert email not in combined_logs


def test_analysis_never_writes_upload_or_ocr_data_to_disk(monkeypatch) -> None:
    client = _client()
    from app.services import parser

    # Force the OCR fallback branch while keeping the recognizer synthetic.
    monkeypatch.setattr(parser, "_extract_pdf", lambda _content: "")
    monkeypatch.setattr(parser, "_ocr_pdf", lambda _content: "Synthetic OCR result with enough readable content for analysis.")

    write_calls: list[str] = []
    original_open = builtins.open
    original_io_open = io.open

    def reject_write(open_function, path, mode="r", *args, **kwargs):
        if any(flag in mode for flag in "wax+"):
            write_calls.append(str(path))
            raise AssertionError("Upload analysis attempted a disk write.")
        return open_function(path, mode, *args, **kwargs)

    monkeypatch.setattr(builtins, "open", lambda path, mode="r", *a, **kw: reject_write(original_open, path, mode, *a, **kw))
    monkeypatch.setattr(io, "open", lambda path, mode="r", *a, **kw: reject_write(original_io_open, path, mode, *a, **kw))
    for function_name in ("NamedTemporaryFile", "TemporaryFile", "mkstemp"):
        monkeypatch.setattr(tempfile, function_name, lambda *_a, **_kw: (_ for _ in ()).throw(AssertionError("Temporary disk file requested.")))

    response = client.post(
        "/api/analyze",
        files={"resume_file": ("synthetic.pdf", b"%PDF-generated", "application/pdf")},
        data={"job_description": _jd()},
    )
    assert response.status_code == 200, response.text
    assert write_calls == []
