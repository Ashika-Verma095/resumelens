"""Pure scoring functions for transparent resume/JD comparisons."""

from __future__ import annotations

import math
import re
from typing import Any

from app.services.embeddings import Embedder

# Related MiniLM pairs commonly score between 0.20 and 0.70; map that range to 0..100.
SIM_FLOOR = 0.20
SIM_CEIL = 0.70
SCORE_WEIGHTS = {"keyword_match": 0.4, "semantic_similarity": 0.4, "structure_quality": 0.2}


def keyword_match_score(jd_skills: list[str], resume_skills: list[str]) -> int | None:
    """Return matched JD skills as a percentage, or None when JD skills are absent."""
    required = {skill.casefold() for skill in jd_skills}
    if not required:
        return None
    present = {skill.casefold() for skill in resume_skills}
    return round(100 * len(required & present) / len(required))


def semantic_similarity_score(resume_text: str, jd_text: str, embedder: Embedder) -> int | None:
    """Embed both texts and rescale their cosine similarity to an integer percentage."""
    if not resume_text.strip() or not jd_text.strip():
        return None
    vectors = embedder.embed([resume_text, jd_text])
    if len(vectors) != 2 or not vectors[0] or len(vectors[0]) != len(vectors[1]):
        return None
    left, right = vectors
    denominator = math.sqrt(sum(value * value for value in left) * sum(value * value for value in right))
    if denominator == 0:
        return None
    cosine = sum(a * b for a, b in zip(left, right)) / denominator
    scaled = (cosine - SIM_FLOOR) / (SIM_CEIL - SIM_FLOOR) * 100
    return round(max(0.0, min(100.0, scaled)))


def structure_quality_score(
    sections_found: list[str], profile: Any, date_ranges: list[Any], text: str,
) -> tuple[int, dict[str, int]]:
    """Score structure with explicit points: five core sections 8 each, email+phone 15,
    valid experience date 15, bullets 10, 250-1000 words 10, and name 10.
    """
    points = {name: 0 for name in (
        "summary", "skills", "experience", "education", "projects",
        "contact", "experience_dates", "bullets", "reasonable_length", "name",
    )}
    core = {"summary", "skills", "experience", "education", "projects"}
    for section in core & set(sections_found):
        points[section] = 8
    if getattr(profile, "email", None) and getattr(profile, "phone", None):
        points["contact"] = 15
    if any(
        getattr(item, "section", None) == "experience"
        and not getattr(item, "invalid", False)
        and getattr(item, "start", None)
        and (getattr(item, "end", None) or getattr(item, "is_present", False))
        for item in date_ranges
    ):
        points["experience_dates"] = 15
    if re.search(r"(?m)^\s*[-*•●▪◦‣]\s+", text):
        points["bullets"] = 10
    word_count = len(text.split())
    if 250 <= word_count <= 1000:
        points["reasonable_length"] = 10
    if getattr(profile, "name", None):
        points["name"] = 10
    score = sum(points.values())
    points["word_count"] = word_count
    return score, points


def calculate_overall_score(
    keyword: int | None, semantic: int | None, structure: int,
) -> tuple[int, dict[str, int | None]]:
    """Combine components with 40/40/20 weights, renormalized over available values."""
    values: dict[str, int | None] = {
        "keyword_match": keyword,
        "semantic_similarity": semantic,
        "structure_quality": structure,
    }
    weights = SCORE_WEIGHTS
    available_weight = sum(weights[key] for key, value in values.items() if value is not None)
    if not available_weight:
        raise ValueError("At least one score component is required.")
    total = sum((value or 0) * weights[key] for key, value in values.items() if value is not None)
    return round(total / available_weight), values
