import re
from fastapi.testclient import TestClient

from app.main import _rate_limiter, app, get_llm_client
import pytest


@pytest.fixture(autouse=True)
def clear_builder_rate_bucket():
    """Keep request-level PDF tests independent of the shared in-memory limiter."""
    old_minute = _rate_limiter._per_minute
    old_day = _rate_limiter._per_day
    _rate_limiter._per_minute = 100
    _rate_limiter._per_day = 100
    with _rate_limiter._lock:
        _rate_limiter._events.clear()
    yield
    _rate_limiter._per_minute = old_minute
    _rate_limiter._per_day = old_day


class FakeLLM:
    def __init__(self, result):
        self.result = result
        self.calls = 0

    def generate_json(self, prompt, schema):
        self.calls += 1
        return self.result


def _draft():
    return {
        "name": "Casey Example", "designation": "Developer", "summary": "Builds web services.",
        "skills": ["Python"], "education": ["Example degree"],
        "experience": ["Developer at Example Works, 2020 - 2022"], "projects": [],
        "missing": [{"id": "skill:docker", "question": "Any Docker experience?", "answer": "No"}],
    }


def test_builder_extract_without_resume_returns_deterministic_questions():
    client = TestClient(app)
    response = client.post("/api/builder/extract", data={"job_description": "Python Docker " + "engineering role " * 12})
    assert response.status_code == 200
    body = response.json()
    assert any(item["id"] == "projects" for item in body["missing"])
    assert any(item["id"] == "skill:docker" for item in body["missing"])


def test_builder_extract_does_not_call_llm():
    fake = FakeLLM({})
    app.dependency_overrides[get_llm_client] = lambda: fake
    try:
        response = TestClient(app).post("/api/builder/extract", data={"job_description": "Role details " * 12})
        assert response.status_code == 200
        assert fake.calls == 0
    finally:
        app.dependency_overrides.pop(get_llm_client, None)


def test_builder_generate_filters_unsupported_skill_and_fabricated_employer():
    fake = FakeLLM({
        "summary": "Developer. Visit https://example.invalid for more.", "skills": ["Python", "Kubernetes"],
        "experience": [{"title": "Developer", "company": "Invented Corp", "dates": "2020 - 2022", "bullets": ["Built services."]}],
        "projects": [], "education": ["Fabricated degree"],
    })
    app.dependency_overrides[get_llm_client] = lambda: fake
    try:
        response = TestClient(app).post("/api/builder/generate", json={"draft": _draft(), "job_description": "Role details " * 12})
        assert response.status_code == 200
        body = response.json()
        assert body["source"] == "llm"
        assert body["resume"]["skills"] == ["Python"]
        assert body["resume"]["experience"] == []
        assert body["resume"]["education"] == ["Example degree"]
        assert "https://" not in body["resume"]["summary"]
        assert fake.calls == 1
    finally:
        app.dependency_overrides.pop(get_llm_client, None)


def test_builder_generation_falls_back_without_llm():
    app.dependency_overrides[get_llm_client] = lambda: None
    try:
        body = TestClient(app).post("/api/builder/generate", json={"draft": _draft(), "job_description": "Role details " * 12}).json()
        assert body["source"] == "rule"
        assert body["resume"]["skills"] == ["Python"]
        assert body["resume"]["summary"] == "Builds web services."
    finally:
        app.dependency_overrides.pop(get_llm_client, None)


def test_builder_pdf_is_in_memory_and_escapes_markup():
    response = TestClient(app).post("/api/builder/pdf", json={"resume": {"name": "A < B & C", "summary": "Safe <text> & details"}})
    assert response.status_code == 200
    assert response.content.startswith(b"%PDF")
    assert response.headers["content-type"].startswith("application/pdf")


def test_builder_pdf_all_templates_and_default():
    client = TestClient(app)
    resume = {"name": "Synthetic Candidate", "summary": "Synthetic summary."}
    default = client.post("/api/builder/pdf", json={"resume": resume})
    explicit = client.post("/api/builder/pdf", json={"resume": resume, "template": "modern"})
    assert default.status_code == explicit.status_code == 200
    for template in ("minimal", "contemporary"):
        response = client.post("/api/builder/pdf", json={"resume": resume, "template": template})
        assert response.status_code == 200
        assert response.content.startswith(b"%PDF")


def test_builder_pdf_invalid_template_returns_422():
    client = TestClient(app, client=("198.51.100.71", 5000))
    response = client.post("/api/builder/pdf", json={"resume": {}, "template": "classic"})
    assert response.status_code == 422
    assert set(response.json()) == {"error"}


def test_builder_pdf_long_resume_breaks_across_pages():
    resume = {
        "name": "Synthetic Candidate",
        "experience": [{"title": f"Role {index}", "company": "Example", "dates": "2020 - 2024",
                        "bullets": ["Completed a detailed synthetic responsibility with readable text. " * 3 for _ in range(8)]}
                       for index in range(20)],
    }
    response = TestClient(app, client=("198.51.100.72", 5000)).post("/api/builder/pdf", json={"resume": resume})
    assert response.status_code == 200
    page_count = len(re.findall(rb"/Type\s*/Page(?!s)", response.content))
    assert page_count > 1


def test_builder_rejects_oversized_resume_fields():
    response = TestClient(app, client=("198.51.100.73", 5000)).post("/api/builder/pdf", json={"resume": {"summary": "x" * 3001}})
    assert response.status_code == 422
    assert set(response.json()) == {"error"}
