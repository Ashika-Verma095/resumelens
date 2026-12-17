"""Explicitly opt-in real-provider test; ordinary test runs are always offline."""

import os

import pytest

from app.services.suggestions import GeminiClient


_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
_RUN_LIVE = os.getenv("RUN_GEMINI_LIVE_TEST", "").casefold() in {"1", "true", "yes"}


@pytest.mark.live
@pytest.mark.skipif(not (_API_KEY and _RUN_LIVE), reason="requires GEMINI_API_KEY and RUN_GEMINI_LIVE_TEST=1")
def test_live_gemini_returns_valid_suggestion_list() -> None:
    # Live provider responses can take longer than the production request budget.
    client = GeminiClient(_API_KEY, _MODEL, timeout_seconds=30)
    result = client.generate_suggestions({
        "matched_keywords": [],
        "missing_keywords": ["docker"],
        "sections_found": ["experience", "skills"],
        "sections_missing": ["projects"],
        "scores": {"keyword_match": 0, "semantic_similarity": 50, "structure_quality": 60},
        "overall_score": 46,
        "resume_sections": {"experience": "Built and maintained reliable web services."},
    })
    assert 0 <= len(result) <= 8

