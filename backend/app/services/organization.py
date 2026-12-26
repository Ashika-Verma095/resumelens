"""Local-only organization screening using the individual scoring functions."""

from app.schemas import OrganizationScreenResponse
from app.services.dates import date_section_warnings, estimate_experience_months, extract_date_ranges
from app.services.embeddings import Embedder
from app.services.keywords import compare_skills
from app.services.parser import extract_text_with_source
from app.services.profile import extract_profile
from app.services.scoring import (
    calculate_overall_score,
    keyword_match_score,
    semantic_similarity_score,
    structure_quality_score,
)
from app.services.sections import detect_sections, get_section_status


def screen_resume_bytes(
    content: bytes, filename: str, job_description: str, embedder: Embedder,
) -> OrganizationScreenResponse:
    """Parse and score one in-memory resume without invoking any LLM service."""
    resume_text, extraction_source = extract_text_with_source(content, filename)
    profile = extract_profile(resume_text, email_from_ocr=extraction_source == "ocr")
    sections = detect_sections(resume_text)
    sections_found, _sections_missing = get_section_status(sections)
    ranges = extract_date_ranges(resume_text)
    comparison = compare_skills(resume_text, job_description)
    keyword = keyword_match_score(comparison["jd_skills"], comparison["resume_skills"])
    semantic = semantic_similarity_score(resume_text, job_description, embedder)
    structure, _breakdown = structure_quality_score(sections_found, profile, ranges, resume_text)
    overall, scores = calculate_overall_score(keyword, semantic, structure)
    return OrganizationScreenResponse(
        candidate_name=profile.name,
        overall_score=overall,
        keyword_match=scores["keyword_match"],
        semantic_similarity=scores["semantic_similarity"],
        structure_quality=structure,
        matched_keywords=comparison["matched"],
        missing_keywords=comparison["missing"],
        experience_months_estimate=estimate_experience_months(ranges),
        warnings=date_section_warnings(resume_text, ranges),
    )
