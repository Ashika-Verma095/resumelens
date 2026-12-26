"""Fail-fast configuration validation tests."""

import pytest

from app.config import load_settings


def test_hardening_configuration_defaults(monkeypatch) -> None:
    for name in (
        "RATE_LIMIT_PER_MINUTE", "RATE_LIMIT_PER_DAY", "TRUSTED_PROXY_COUNT",
        "ORG_RATE_LIMIT_PER_MINUTE", "ORG_RATE_LIMIT_PER_DAY",
        "MAX_CONCURRENT_ANALYSES", "ANALYZE_TIMEOUT_SECONDS", "MAX_PDF_PAGES",
        "MAX_DOCX_UNCOMPRESSED_MB", "MAX_DOCX_PARAGRAPHS", "ENABLE_DOCS",
    ):
        monkeypatch.delenv(name, raising=False)
    settings = load_settings()
    assert settings.rate_limit_per_minute == 10
    assert settings.rate_limit_per_day == 100
    assert settings.org_rate_limit_per_minute == 60
    assert settings.org_rate_limit_per_day == 500
    assert settings.trusted_proxy_count == 0
    assert settings.max_concurrent_analyses == 2
    assert settings.analyze_timeout_seconds == 60
    assert settings.max_pdf_pages == 10
    assert settings.max_docx_uncompressed_mb == 50
    assert settings.enable_docs is True


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("RATE_LIMIT_PER_MINUTE", "0"),
        ("RATE_LIMIT_PER_DAY", "not-a-number"),
        ("ORG_RATE_LIMIT_PER_MINUTE", "0"),
        ("ORG_RATE_LIMIT_PER_DAY", "not-a-number"),
        ("MAX_CONCURRENT_ANALYSES", "999"),
        ("ANALYZE_TIMEOUT_SECONDS", "nan"),
        ("MAX_PDF_PAGES", "0"),
        ("MAX_DOCX_UNCOMPRESSED_MB", "5000"),
        ("ENABLE_DOCS", "maybe"),
    ],
)
def test_invalid_config_fails_without_echoing_value(monkeypatch, name: str, value: str) -> None:
    monkeypatch.setenv(name, value)
    with pytest.raises(ValueError, match=name) as error:
        load_settings()
    assert "private-setting-value" not in str(error.value)


def test_wildcard_cors_fails_fast(monkeypatch) -> None:
    monkeypatch.setenv("ALLOWED_ORIGINS", "*")
    with pytest.raises(ValueError, match="wildcards"):
        load_settings()
