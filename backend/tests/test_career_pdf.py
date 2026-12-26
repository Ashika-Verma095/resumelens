"""Focused PDF endpoint tests with synthetic roadmap inputs."""

from fastapi.testclient import TestClient

from app import main
from app.limiting import ConcurrencyGate, RateLimiter


def _roadmap_payload() -> dict:
    """Return a small synthetic roadmap that needs no LLM or resume data."""
    return {
        "goal": "Prepare for a backend role",
        "roadmap": {
            "source": "rule",
            "phases": [{
                "title": "Build API foundations <safe> & test them",
                "weeks_label": "Weeks 1-4",
                "skills": ["fastapi", "sql"],
                "actions": ["Learn request validation."],
                "project_idea": "Create a small CRUD service.",
                "deliverables": ["Build a validated CRUD API with at least 5 tests."],
                "milestone": "The API runs locally and all 5 tests pass.",
            }],
        },
    }


def _client() -> TestClient:
    """Create a client with isolated shared limiter and concurrency state."""
    main._rate_limiter = RateLimiter(main.settings.rate_limit_per_minute, main.settings.rate_limit_per_day)
    main._analysis_gate = ConcurrencyGate(main.settings.max_concurrent_analyses)
    return TestClient(main.app)


def test_pdf_endpoint_returns_downloadable_pdf_and_handles_markup_characters() -> None:
    response = _client().post("/api/career/roadmap/pdf", json=_roadmap_payload())
    assert response.status_code == 200
    assert response.content.startswith(b"%PDF")
    assert response.headers["content-type"].startswith("application/pdf")
    assert response.headers["content-disposition"] == 'attachment; filename="roadmap.pdf"'
    assert response.headers["cache-control"] == "no-store"
    assert response.headers.get("x-request-id")


def test_pdf_endpoint_rejects_oversized_roadmap_fields_with_validation_error() -> None:
    payload = _roadmap_payload()
    payload["goal"] = "g" * 101
    response = _client().post("/api/career/roadmap/pdf", json=payload)
    assert response.status_code == 422
    assert set(response.json()) == {"error"}


def test_pdf_endpoint_rejects_oversized_json_body_before_parsing() -> None:
    client = _client()
    response = client.post(
        "/api/career/roadmap/pdf",
        content=b" " * (main.MAX_REQUEST_BODY_BYTES + 1),
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 413
    assert set(response.json()) == {"error"}


def test_pdf_endpoint_uses_existing_rate_limit() -> None:
    client = _client()
    main._rate_limiter = RateLimiter(1, 100)
    first = client.post("/api/career/roadmap/pdf", json=_roadmap_payload())
    second = client.post("/api/career/roadmap/pdf", json=_roadmap_payload())
    assert first.status_code == 200
    assert second.status_code == 429
    assert second.json() == {"error": "Analysis rate limit exceeded. Try again later."}
