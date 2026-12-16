"""Synthetic profile extraction tests."""

from app.services.profile import extract_profile
from app.services.sections import detect_sections


def test_profile_fields_are_separated_from_contact_section() -> None:
    text = """Taylor Morgan
Software Engineer
taylor@example.com
+91 98765 43210
Address: Pune, Maharashtra
https://linkedin.com/in/taylor
SUMMARY
Builds reliable software systems for customers.
"""
    profile = extract_profile(text)
    sections = detect_sections(text)

    assert profile.name == "Taylor Morgan"
    assert profile.designation == "Software Engineer"
    assert profile.email == "taylor@example.com"
    assert profile.phone == "+919876543210"
    assert profile.address == "Pune, Maharashtra"
    assert profile.links == {"linkedin": "https://linkedin.com/in/taylor"}
    assert "Taylor Morgan" not in sections.get("contact", "")
    assert "Software Engineer" not in sections.get("contact", "")
    assert "taylor@example.com" not in sections.get("contact", "")
    assert "+91 98765 43210" not in sections.get("contact", "")
    assert "Pune, Maharashtra" not in sections.get("contact", "")


def test_no_name_or_address_is_guessed() -> None:
    profile = extract_profile("Software Engineer\ncontact@example.org\nSUMMARY\nBuilds services.")

    assert profile.name is None
    assert profile.address is None
    assert profile.designation == "Software Engineer"


def test_name_like_line_inside_experience_is_not_a_candidate() -> None:
    profile = extract_profile(
        "SUMMARY\nA short summary.\nEXPERIENCE\nTaylor Morgan\nSoftware Engineer at Example Company"
    )

    assert profile.name is None


def test_profile_normalizes_unambiguous_ocr_spacing_and_digit_confusions() -> None:
    profile = extract_profile(
        "Avery Quinn\nProduct Analyst\navery @ example . org\n+91 98O65 43I21\nSUMMARY\nBuilds reliable analytics."
    )

    assert profile.email == "avery@example.org"
    assert profile.phone == "+919806543121"


def test_profile_detects_bare_social_links_without_treating_email_as_a_link() -> None:
    profile = extract_profile(
        "Jordan Example\nSoftware Developer\njordan@example.com\nlinkedin.com/in/jordan\ngithub.com/jordan\nSUMMARY\nBuilds software."
    )

    assert profile.links == {
        "linkedin": "linkedin.com/in/jordan",
        "github": "github.com/jordan",
    }
