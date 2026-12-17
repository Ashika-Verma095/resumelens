"""Keep the checked-in frontend mock sample aligned with the API schema."""

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.schemas import AnalyzeResponse


def test_sample_analyze_response_matches_schema() -> None:
    """Validate the synthetic API response fixture against the Pydantic contract."""
    sample_path = Path(__file__).parents[2] / "docs" / "sample_analyze_response.json"
    response = AnalyzeResponse.model_validate(json.loads(sample_path.read_text(encoding="utf-8")))
    assert 0 <= len(response.suggestions) <= 8
    frontend_sample = sample_path.parents[1] / "frontend" / "src" / "mocks" / "sampleResponse.json"
    assert frontend_sample.read_bytes() == sample_path.read_bytes()


def test_response_schema_rejects_more_than_eight_suggestions() -> None:
    """The API response model enforces the documented upper bound."""
    sample_path = Path(__file__).parents[2] / "docs" / "sample_analyze_response.json"
    payload = json.loads(sample_path.read_text(encoding="utf-8"))
    payload["suggestions"] = payload["suggestions"] * 5
    with pytest.raises(ValidationError):
        AnalyzeResponse.model_validate(payload)
