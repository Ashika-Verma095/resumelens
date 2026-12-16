"""Tests for resume section heading recognition and status."""

import pytest

from app.services.sections import detect_sections, get_section_status


def test_detect_sections_from_standard_resume() -> None:
    text = """CONTACT
Morgan Example
morgan@example.com
SUMMARY
Software engineer building reliable applications.
TECHNICAL SKILLS
Python, FastAPI, PostgreSQL
PROFESSIONAL EXPERIENCE
Built internal services for the analytics team.
EDUCATION
BSc Computer Science
PROJECTS
ResumeLens analyzer
"""

    sections = detect_sections(text)

    assert "contact" not in sections
    assert "reliable applications" in sections["summary"]
    assert sections["skills"] == "Python, FastAPI, PostgreSQL"
    assert "Built internal services" in sections["experience"]
    assert sections["education"] == "BSc Computer Science"
    assert sections["projects"] == "ResumeLens analyzer"


def test_heading_synonyms_map_to_canonical_sections() -> None:
    text = """About Me
Summary text.
Core Competencies
Python and databases.
Work History
Employment details.
Academic Background
Degree details.
Awards
Team award.
"""

    sections = detect_sections(text)

    assert set(sections) == {"summary", "skills", "experience", "education", "achievements"}


def test_all_caps_title_case_and_colon_headings_are_recognized() -> None:
    text = """OBJECTIVE
Seeking an engineering role.
Professional Experience
Built software systems.
Certifications:
Cloud practitioner certificate.
"""

    sections = detect_sections(text)

    assert set(sections) == {"summary", "experience", "certifications"}


def test_bullet_line_containing_experience_is_not_a_heading() -> None:
    text = """Skills:
Python
- Experience with Python and SQL in production systems.
Education
BSc Computer Science
"""

    sections = detect_sections(text)

    assert "experience" not in sections
    assert "- Experience with Python and SQL in production systems." in sections["skills"]


def test_text_before_first_heading_is_contact_or_other() -> None:
    with_contact = detect_sections("Morgan Example\nmorgan@example.com\nSUMMARY\nBuilds software.")
    without_contact = detect_sections("A short introduction.\nSUMMARY\nBuilds software.")

    assert "contact" not in with_contact  # structured identity fields are removed from generic contact text
    assert without_contact["other"] == "A short introduction."


def test_missing_sections_are_reported_in_expected_order() -> None:
    found, missing = get_section_status({"summary": "Short summary", "experience": "Work"})

    assert found == ["summary", "experience"]
    assert missing == ["skills", "education", "projects"]


def test_empty_input_has_no_sections_and_all_core_sections_missing() -> None:
    sections = detect_sections("")

    assert sections == {}
    assert get_section_status(sections) == ([], ["summary", "skills", "experience", "education", "projects"])


def test_ocr_spacing_noise_and_fuzzy_experience_heading() -> None:
    sections = detect_sections("S K I L L S\nPython, SQL\nWork Experlence\nBuilt reliable services.")

    assert sections["skills"] == "Python, SQL"
    assert sections["experience"] == "Built reliable services."


def test_same_line_heading_and_content_are_split() -> None:
    sections = detect_sections("Skills: Python, SQL\nProfessional Summary: Builds useful systems.")

    assert sections["skills"] == "Python, SQL"
    assert sections["summary"] == "Builds useful systems."


def test_languages_are_optional_and_unknown_caps_heading_starts_other() -> None:
    sections = detect_sections("EXPERIENCE\nBuilt useful tools.\nCUSTOM SECTION\nUnclassified notes.\nLANGUAGES\nHindi, English")

    found, missing = get_section_status(sections)
    assert sections["other"] == "Unclassified notes."
    assert sections["languages"] == "Hindi, English"
    assert "languages" not in missing
    assert "languages" not in found


def test_languages_category_inside_skills_stays_with_technical_skills() -> None:
    sections = detect_sections(
        "SKILLS\nLanguages\nPython, Java\nTools\nGit, Docker\n"
        "CERTIFICATIONS\nCloud Certificate\nLANGUAGES\nEnglish, Mandarin"
    )

    assert "Python, Java" in sections["skills"]
    assert "Git, Docker" in sections["skills"]
    assert sections["languages"] == "English, Mandarin"


@pytest.mark.parametrize(
    ("heading", "canonical"),
    [
        ("Professional Summary", "summary"), ("Career Objective", "summary"),
        ("Internships", "experience"), ("Employment History", "experience"),
        ("Skills & Tools", "skills"), ("Technologies", "skills"),
        ("Academic Qualifications", "education"), ("Qualifications", "education"),
        ("Academic Projects", "projects"), ("Key Projects", "projects"),
        ("Courses", "certifications"), ("Training", "certifications"),
        ("Licenses", "certifications"), ("Languages", "languages"),
        ("Honors", "achievements"),
    ],
)
def test_additional_heading_synonyms(heading: str, canonical: str) -> None:
    assert detect_sections(f"{heading}\nExample content.")[canonical] == "Example content."
