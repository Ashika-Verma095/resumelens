"""JSON endpoint tests for stateless career assistance and fallback behavior."""

from dataclasses import replace
import json

from fastapi.testclient import TestClient

from app import main
from app.config import settings
from app.limiting import ConcurrencyGate, RateLimiter
from app.services.agent_prompt import CHAT_JSON_SCHEMA, ROADMAP_JSON_SCHEMA


def _context() -> dict:
    return {
        "overall_score": 70,
        "keyword_match": 50,
        "semantic_similarity": 75,
        "structure_quality": 70,
        "matched_keywords": ["python"],
        "missing_keywords": ["docker", "aws"],
        "other_terms": [],
        "sections_found": ["skills", "experience"],
        "sections_missing": ["projects"],
        "skill_evidence": {"python": ["skills", "experience"]},
        "experience_months_estimate": 24,
    }


class FakeLLM:
    """Return route-specific structured JSON or raise a controlled fake failure."""

    def __init__(self, fail: bool = False) -> None:
        self.fail = fail
        self.calls = 0

    def generate_json(self, prompt: str, schema: dict) -> dict:
        self.calls += 1
        assert "untrusted data" in prompt
        if self.fail:
            raise RuntimeError("synthetic failure containing private marker")
        if schema == CHAT_JSON_SCHEMA:
            return {"answer": "The analysis shows Python in the skills section."}
        assert schema == ROADMAP_JSON_SCHEMA
        return {"phases": [{
            "title": "Practice Docker", "weeks_label": "untrusted",
            "skills": ["docker"], "actions": ["Build a small Docker example."],
            "project_idea": "Build a small containerized sample.",
        }]}


def _client(monkeypatch, fake: FakeLLM | None = None, *, llm_enabled: bool = False, api_key: str = "") -> TestClient:
    monkeypatch.setattr(main, "settings", replace(settings, enable_llm=llm_enabled, gemini_api_key=api_key))
    main.app.dependency_overrides[main.get_llm_client] = lambda: fake
    main._rate_limiter = RateLimiter(settings.rate_limit_per_minute, settings.rate_limit_per_day)
    main._analysis_gate = ConcurrencyGate(settings.max_concurrent_analyses)
    return TestClient(main.app)


def test_roadmap_endpoint_llm_success_and_fallback(monkeypatch) -> None:
    fake = FakeLLM()
    response = _client(monkeypatch, fake, llm_enabled=True, api_key="test-key").post(
        "/api/career/roadmap", json={"context": _context(), "goal": "Build confidence", "weeks": 8},
    )
    assert response.status_code == 200
    assert response.json()["source"] == "llm"
    assert response.json()["phases"][0]["weeks_label"] == "Weeks 1-8"
    assert fake.calls == 1

    failing = FakeLLM(fail=True)
    fallback = _client(monkeypatch, failing, llm_enabled=True, api_key="test-key").post(
        "/api/career/roadmap", json={"context": _context()},
    )
    assert fallback.status_code == 200 and fallback.json()["source"] == "rule"
    assert failing.calls == 1


def test_chat_endpoint_llm_success_failure_and_no_key(monkeypatch) -> None:
    payload = {"context": _context(), "message": "Where does Python appear?", "history": []}
    fake = FakeLLM()
    response = _client(monkeypatch, fake, llm_enabled=True, api_key="test-key").post("/api/career/chat", json=payload)
    assert response.status_code == 200 and response.json()["source"] == "llm"
    assert fake.calls == 1

    failing = FakeLLM(fail=True)
    fallback = _client(monkeypatch, failing, llm_enabled=True, api_key="test-key").post("/api/career/chat", json=payload)
    assert fallback.status_code == 200 and fallback.json()["source"] == "rule"
    assert failing.calls == 1

    disabled = FakeLLM()
    no_key = _client(monkeypatch, disabled, llm_enabled=True, api_key="").post("/api/career/chat", json=payload)
    assert no_key.status_code == 200 and no_key.json()["source"] == "rule"
    assert disabled.calls == 0


def test_career_routes_use_shared_rate_limit_and_no_store_headers(monkeypatch) -> None:
    client = _client(monkeypatch)
    main._rate_limiter = RateLimiter(1, 100)
    payload = {"context": _context(), "message": "What should I improve?"}
    first = client.post("/api/career/chat", json=payload)
    second = client.post("/api/career/roadmap", json={"context": _context()})
    assert first.status_code == 200
    assert first.headers["cache-control"] == "no-store"
    assert first.headers.get("x-request-id")
    assert second.status_code == 429
    assert second.json() == {"error": "Analysis rate limit exceeded. Try again later."}


def test_history_over_limit_is_422_and_error_shape(monkeypatch) -> None:
    history = [{"role": "user", "content": "prior"}] * 9
    response = _client(monkeypatch).post(
        "/api/career/chat", json={"context": _context(), "message": "question", "history": history},
    )
    assert response.status_code == 422
    assert set(response.json()) == {"error"}


def test_distinctive_chat_message_never_appears_in_logs(monkeypatch, caplog) -> None:
    marker = "PrivateChatMarkerQuasar"
    response = _client(monkeypatch).post(
        "/api/career/chat", json={"context": _context(), "message": marker},
    )
    assert response.status_code == 200
    assert marker not in "\n".join(record.getMessage() for record in caplog.records)
