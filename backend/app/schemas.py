"""Pydantic response models for the analyze API."""

from pydantic import BaseModel, Field
from typing import Literal


class ScoreBreakdown(BaseModel):
    """Component scores; keyword score is null when no JD skills were found."""

    keyword_match: int | None
    semantic_similarity: int | None
    structure_quality: int


class CandidateProfileResponse(BaseModel):
    """Optional candidate contact fields extracted from the resume."""

    name: str | None = None
    designation: str | None = None
    email: str | None = None
    email_confidence: Literal["high", "low"] | None = None
    phone: str | None = None
    address: str | None = None
    links: dict[str, str] = Field(default_factory=dict)


class Suggestion(BaseModel):
    """A concise, sourced resume improvement suggestion."""

    model_config = {"extra": "forbid"}

    priority: Literal["high", "medium", "low"]
    category: Literal["keywords", "sections", "structure", "experience", "formatting", "content"]
    text: str = Field(min_length=1, max_length=300)
    source: Literal["rule", "llm"]


class AnalyzeResponse(BaseModel):
    """Stable JSON shape returned by POST /api/analyze."""

    overall_score: int
    score_breakdown: ScoreBreakdown
    matched_keywords: list[str]
    missing_keywords: list[str]
    other_terms: list[str] = Field(default_factory=list)
    sections_found: list[str]
    sections_missing: list[str]
    warnings: list[str] = Field(default_factory=list)
    suggestions: list[Suggestion] = Field(default_factory=list, max_length=8)
    candidate_profile: CandidateProfileResponse
    experience_months_estimate: int | None
    languages_found: list[str]
    structure_breakdown: dict[str, int]
