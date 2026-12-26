"""Organization screening and report endpoint tests using synthetic in-memory data."""

from io import BytesIO

from docx import Document
from fastapi.testclient import TestClient

import app.main as main_module
from app.config import settings
from app.limiting import ConcurrencyGate, RateLimiter
from app.main import app, get_embedder


class FakeEmbedder:
    """Return fixed local vectors without loading a transformer model."""

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [[1.0, 0.0], [1.0, 0.0]]


def _resume() -> bytes:
    output = BytesIO()
    document = Document()
    for text in [
        "Synthetic Candidate", "candidate@example.test", "+1 555 555 0199",
        "SUMMARY", "A software engineer building reliable Python services.",
        "SKILLS", "Python, FastAPI, SQL", "EXPERIENCE", "2021 - Present",
        "- Built APIs with Python and SQL.", "EDUCATION", "Computing degree", "PROJECTS", "Service project",
    ]:
        document.add_paragraph(text)
    document.save(output)
    return output.getvalue()


def _jd() -> str:
    return "Seeking a Python engineer with FastAPI and SQL experience. " + "Build reliable services with teams. " * 3


def _client() -> TestClient:
    app.dependency_overrides[get_embedder] = lambda: FakeEmbedder()
    main_module._rate_limiter = RateLimiter(settings.rate_limit_per_minute, settings.rate_limit_per_day)
    main_module._org_rate_limiter = RateLimiter(settings.org_rate_limit_per_minute, settings.org_rate_limit_per_day)
    main_module._analysis_gate = ConcurrencyGate(settings.max_concurrent_analyses)
    return TestClient(app)


def _report_payload(candidates: list[dict] | None = None) -> dict:
    return {
        "job_title": "Software Engineer",
        "shortlist_size": 2,
        "total_uploaded": 2,
        "total_processed": 2,
        "candidates": candidates if candidates is not None else [
            {"candidate_name": "Selected Example", "overall_score": 80, "keyword_match": 75,
             "semantic_similarity": 82, "structure_quality": 70, "matched_keywords": ["python"],
             "missing_keywords": ["docker"], "experience_months_estimate": 24,
             "warnings": ["1 date range found outside experience."], "selected": True, "rank": 1},
            {"candidate_name": "Summary Only Example", "overall_score": 60, "keyword_match": 50,
             "semantic_similarity": 65, "structure_quality": 55, "matched_keywords": [],
             "missing_keywords": ["python"], "experience_months_estimate": None,
             "warnings": [], "selected": False, "rank": 2},
        ],
    }


def test_org_screen_returns_compact_response_and_never_calls_llm() -> None:
    client = _client()
    llm_called = []
    app.dependency_overrides[main_module.get_llm_client] = lambda: llm_called.append(True)
    response = client.post(
        "/api/org/screen", files={"resume_file": ("synthetic.docx", _resume())},
        data={"job_description": _jd()},
    )
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["candidate_name"] == "Synthetic Candidate"
    assert payload["overall_score"] > 0
    assert payload["keyword_match"] is not None
    assert "python" in payload["matched_keywords"]
    assert set(payload) == {
        "candidate_name", "overall_score", "keyword_match", "semantic_similarity",
        "structure_quality", "matched_keywords", "missing_keywords",
        "experience_months_estimate", "warnings",
    }
    assert "resume_text" not in payload and "SUMMARY" not in str(payload)
    assert not llm_called


def test_org_screen_bad_file_uses_standard_error_contract() -> None:
    response = _client().post(
        "/api/org/screen", files={"resume_file": ("bad.txt", b"not a resume")},
        data={"job_description": _jd()},
    )
    assert response.status_code == 400
    assert set(response.json()) == {"error"}


def test_org_and_individual_rate_limits_use_separate_buckets() -> None:
    client = _client()
    main_module._org_rate_limiter = RateLimiter(1, 10)
    main_module._rate_limiter = RateLimiter(10, 20)
    report = _report_payload(candidates=[])
    assert client.post("/api/org/report/pdf", json=report).status_code == 200
    blocked = client.post("/api/org/report/pdf", json=report)
    assert blocked.status_code == 429
    assert blocked.json().keys() == {"error"}
    assert blocked.headers.get("retry-after")
    individual = client.post(
        "/api/analyze", files={"resume_file": ("synthetic.docx", _resume())},
        data={"job_description": _jd()},
    )
    assert individual.status_code == 200


def test_org_report_pdf_escapes_special_text_and_only_scores_selected_candidates() -> None:
    payload = _report_payload()
    payload["job_title"] = "Engineer <systems> & services"
    payload["candidates"][0]["matched_keywords"] = ["C++ & <safe> Python"]
    response = _client().post("/api/org/report/pdf", json=payload)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/pdf")
    assert response.content.startswith(b"%PDF")
    import pdfplumber

    with pdfplumber.open(BytesIO(response.content)) as pdf:
        text = "\n".join(page.extract_text() or "" for page in pdf.pages)
    assert "Selected Example" in text
    assert "Summary Only Example" in text  # Ranked summary includes all candidates.
    assert "C++ & <safe> Python" in text
    assert "Scores are decision support, not hiring decisions" in text
    # A non-selected candidate appears in the ranked table, but gets no scorecard.
    assert text.count("Summary Only Example") == 1
    assert "Recruiter review" in text


def test_org_report_rejects_more_than_100_candidates_and_gate_is_shared() -> None:
    payload = _report_payload(candidates=[_report_payload()["candidates"][0]] * 101)
    response = _client().post("/api/org/report/pdf", json=payload)
    assert response.status_code == 422
    assert set(response.json()) == {"error"}

    client = _client()
    main_module._analysis_gate = ConcurrencyGate(1)
    assert main_module._analysis_gate.try_acquire()
    response = client.post(
        "/api/org/screen", files={"resume_file": ("synthetic.docx", _resume())},
        data={"job_description": _jd()},
    )
    main_module._analysis_gate.release()
    assert response.status_code == 503
    assert response.headers.get("retry-after")
