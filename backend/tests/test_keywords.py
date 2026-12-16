"""Tests for skill aliases, matching, and conservative spaCy candidates."""

import json
from pathlib import Path

from app.services.keywords import (
    _load_skill_data,
    compare_skills,
    extract_skill_candidates,
    extract_skills_from_section,
    extract_skills,
)


def test_skills_catalog_is_curated_and_has_expected_categories() -> None:
    data_path = Path(__file__).parents[1] / "app" / "data" / "skills.json"
    catalog = json.loads(data_path.read_text(encoding="utf-8"))
    expected_categories = {
        "language", "frontend", "backend", "database", "cloud", "devops",
        "data_ml", "tools", "testing", "soft_skill", "methodology",
    }

    assert 400 <= len(catalog) <= 500
    assert {entry["category"] for entry in catalog.values()} == expected_categories
    assert all(isinstance(entry["aliases"], list) for entry in catalog.values())
    assert _load_skill_data() == catalog


def test_special_character_skills_are_matched_whole() -> None:
    skills = extract_skills("C++, C#, .NET, Node.js, and CI/CD are in use.")

    assert set(skills) == {"c++", "c#", ".net", "node.js", "ci/cd"}


def test_aliases_and_javascript_do_not_create_java_false_match() -> None:
    skills = extract_skills("JS powers JavaScript apps, while Java runs another service.")

    assert skills == ["javascript", "java"]


def test_matching_is_case_insensitive_and_deduplicated() -> None:
    assert extract_skills("PYTHON with python and Py") == ["python"]


def test_short_language_names_require_programming_context() -> None:
    assert extract_skills("I go to work and read books.") == []
    assert extract_skills("Built tooling with Go programming, R language, and C code.") == [
        "go", "r", "c"
    ]


def test_compare_skills_reports_matched_and_missing() -> None:
    result = compare_skills(
        "Python and React experience.",
        "Python, PostgreSQL, and Amazon Web Services are required.",
    )

    assert result["jd_skills"] == ["python", "postgresql", "aws"]
    assert result["resume_skills"] == ["python", "react"]
    assert result["matched"] == ["python"]
    assert result["missing"] == ["postgresql", "aws"]
    assert isinstance(result["extra_jd_candidates"], list)


def test_candidate_extraction_filters_generic_and_stopword_phrases() -> None:
    candidates = extract_skill_candidates(
        "The team and company have experience with advanced feature stores and retrieval systems."
    )

    assert len(candidates) <= 15
    assert all(candidate not in {"the", "and", "with", "team", "company", "experience"} for candidate in candidates)
    assert not any({"team", "company", "experience"} & set(candidate.split()) for candidate in candidates)


def test_candidate_extraction_drops_generic_resume_phrases() -> None:
    candidates = extract_skill_candidates(
        "Strong knowledge is an advantage for applications and a software engineer role. "
        "The person may support third-party APIs and backend services."
    )
    candidate_text = " ".join(candidates)
    assert "strong knowledge" not in candidate_text
    assert "advantage" not in candidate_text
    assert "applications" not in candidate_text
    assert "software engineer" not in candidate_text
    assert "backend services" not in candidate_text


def test_skills_section_splits_categories_and_preserves_unknown_casing() -> None:
    items = extract_skills_from_section(
        "Languages: Python, Java\nTools: Git | Docker\n- Unreal Engine\nCommunication; Good; Python"
    )

    assert items == [
        {"raw": "Python", "canonical": "python"},
        {"raw": "Java", "canonical": "java"},
        {"raw": "Git", "canonical": "git"},
        {"raw": "Docker", "canonical": "docker"},
        {"raw": "Unreal Engine", "canonical": None},
        {"raw": "Communication", "canonical": "communication"},
    ]


def test_skill_section_keeps_ci_cd_and_node_js_as_single_entries() -> None:
    items = extract_skills_from_section("Node.js / CI/CD; C++; C#; .NET")

    assert [item["canonical"] for item in items] == ["node.js", "ci/cd", "c++", "c#", ".net"]


def test_compare_excludes_spoken_languages_from_technical_skill_results() -> None:
    result = compare_skills(
        "LANGUAGES\nJava, Hindi\nSKILLS\nPython",
        "Java and Python required.",
    )

    assert result["resume_skills"] == ["python"]
    assert result["missing"] == ["java"]


def test_programming_languages_under_skills_remain_technical_skills() -> None:
    result = compare_skills(
        "SKILLS\nLanguages\nPython, Java\nCERTIFICATIONS\nCloud Certificate\nLANGUAGES\nEnglish, Mandarin",
        "Python and Java required.",
    )

    assert result["resume_skills"] == ["python", "java"]
    assert result["matched"] == ["python", "java"]
