"""Configuration tests for optional Gemini behavior."""

from app.config import load_settings
from app.services import suggestions


def test_llm_defaults_allow_app_without_api_key(monkeypatch) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("ENABLE_LLM", raising=False)
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    monkeypatch.delenv("LLM_TIMEOUT_SECONDS", raising=False)
    settings = load_settings()
    assert settings.gemini_api_key == ""
    assert settings.enable_llm is True
    assert settings.gemini_model == "gemini-3.5-flash-lite"
    assert settings.llm_timeout_seconds == 10


def test_default_cors_origins_include_both_local_vite_hosts(monkeypatch) -> None:
    monkeypatch.delenv("ALLOWED_ORIGINS", raising=False)
    settings = load_settings()
    assert settings.allowed_origins == ("http://localhost:5173", "http://127.0.0.1:5173")


def test_llm_configuration_is_environment_controlled(monkeypatch) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setenv("GEMINI_MODEL", "custom-model")
    monkeypatch.setenv("ENABLE_LLM", "false")
    monkeypatch.setenv("LLM_TIMEOUT_SECONDS", "3.5")
    settings = load_settings()
    assert settings.gemini_api_key == "test-key"
    assert settings.gemini_model == "custom-model"
    assert settings.enable_llm is False
    assert settings.llm_timeout_seconds == 3.5


def test_missing_api_key_creates_no_provider_client(monkeypatch) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    configured = load_settings()
    monkeypatch.setattr(suggestions, "settings", configured)
    assert suggestions.configured_gemini_client() is None
