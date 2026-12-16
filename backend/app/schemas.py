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
    suggestions: list[dict[str, str]] = Field(default_factory=list)
    candidate_profile: CandidateProfileResponse
    experience_months_estimate: int | None
    languages_found: list[str]
    structure_breakdown: dict[str, int]
