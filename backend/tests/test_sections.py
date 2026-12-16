"""Tests for resume section heading recognition and status."""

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

    assert sections["contact"] == "Morgan Example\nmorgan@example.com"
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

    assert with_contact["contact"] == "Morgan Example\nmorgan@example.com"
    assert without_contact["other"] == "A short introduction."


def test_missing_sections_are_reported_in_expected_order() -> None:
    found, missing = get_section_status({"summary": "Short summary", "experience": "Work"})

    assert found == ["summary", "experience"]
    assert missing == ["skills", "education", "projects"]


def test_empty_input_has_no_sections_and_all_core_sections_missing() -> None:
    sections = detect_sections("")

    assert sections == {}
    assert get_section_status(sections) == ([], ["summary", "skills", "experience", "education", "projects"])
