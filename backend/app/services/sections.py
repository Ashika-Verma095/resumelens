"""Detect resume sections from plain text, including common OCR variants."""

from __future__ import annotations

from difflib import SequenceMatcher
import re
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.services.profile import CandidateProfile


EXPECTED_CORE_SECTIONS = ("summary", "skills", "experience", "education", "projects")
# Fuzzy comparison is intentionally strict so ordinary prose is not a heading.
HEADING_FUZZY_CUTOFF = 0.90

SECTION_SYNONYMS: dict[str, set[str]] = {
    "contact": {"contact", "contact details", "contact information", "personal details", "personal information", "details", "address", "phone", "telephone", "email", "e mail", "date of birth", "dateofbirth", "dob", "website", "linkedin", "github"},
    "summary": {"summary", "professional summary", "profile", "professional profile", "objective", "career objective", "about me"},
    "skills": {"skills", "technical skills", "core competencies", "competencies", "key skills", "skills tools", "areas of expertise", "technology stack", "technologies"},
    "experience": {"experience", "work experience", "professional experience", "employment", "employment history", "work history", "career history", "internships"},
    "education": {"education", "academic background", "educational background", "education and qualifications", "academic qualifications", "qualifications"},
    "projects": {"projects", "personal projects", "selected projects", "project experience", "academic projects", "key projects"},
    "certifications": {"certifications", "certificates", "licenses and certifications", "licenses", "licences", "courses", "training"},
    "languages": {"languages", "spoken languages", "language skills"},
    "achievements": {"achievements", "awards", "honors", "honours", "accomplishments", "awards and honors"},
}
_EMAIL_PATTERN = re.compile(r"[\w.+-]+\s*@\s*[\w.-]+(?:\s*\.\s*[A-Za-z]{2,})+", re.I)
_PHONE_PATTERN = re.compile(r"(?<!\w)\+?\d[\d\s().-]{7,}\d(?!\w)")
_BULLET_PREFIX_PATTERN = re.compile(r"^\s*[-*•●▪◦‣]\s*")


def detect_sections(text: str) -> dict[str, str]:
    """Map canonical section names to their text, retaining unknown headings as other."""
    sections: dict[str, str] = {}
    preamble: list[str] = []
    current_section: str | None = None
    section_lines: list[str] = []

    for line in text.splitlines():
        heading, inline_content = _detect_heading(line)
        # "Languages" inside a Skills block is commonly a programming-language category.
        # Keep it with technical skills; standalone Languages headings remain separate.
        if heading == "languages" and current_section == "skills":
            section_lines.append(line)
            continue
        if heading is None:
            (preamble if current_section is None else section_lines).append(line)
            continue
        if current_section is None:
            _append_preamble(sections, preamble)
        else:
            _append_section(sections, current_section, section_lines)
        current_section = heading
        section_lines = [inline_content] if inline_content else []

    if current_section is None:
        _append_preamble(sections, preamble)
    else:
        _append_section(sections, current_section, section_lines)

    # Identity fields are exposed by profile extraction, not repeated as generic contact text.
    if sections.get("contact"):
        from app.services.profile import extract_profile

        profile = extract_profile(text)
        remaining = [line for line in sections["contact"].splitlines()
                     if not _is_profile_line(line, profile)]
        sections["contact"] = "\n".join(remaining).strip()
        if not sections["contact"]:
            del sections["contact"]
    return sections


def _is_profile_line(line: str, profile: CandidateProfile) -> bool:
    """Identify contact lines already represented as structured profile fields."""
    normalized = line.casefold().strip()
    exact_values = [profile.name, profile.designation, profile.address, *profile.links.values()]
    if any(value and normalized == value.casefold().strip() for value in exact_values):
        return True
    if profile.email and _EMAIL_PATTERN.search(line):
        return True
    if profile.phone and _PHONE_PATTERN.search(line):
        digits = re.sub(r"\D", "", line)
        normalized_digits = re.sub(r"\D", "", profile.phone)
        return bool(digits and normalized_digits and digits.endswith(normalized_digits[-8:]))
    if profile.address and profile.address.casefold() in normalized:
        return True
    if profile.address and normalized in {part.strip().casefold() for part in profile.address.split(",")}:
        return True
    return False


def get_section_status(sections: dict[str, str]) -> tuple[list[str], list[str]]:
    """Return present and missing core sections in stable order; optional sections are ignored."""
    found = [name for name in EXPECTED_CORE_SECTIONS if sections.get(name, "").strip()]
    return found, [name for name in EXPECTED_CORE_SECTIONS if name not in found]


def extract_languages(section_text: str) -> list[str]:
    """Split visible spoken-language entries without treating them as technical skills."""
    items: list[str] = []
    for line in section_text.splitlines():
        line = re.sub(r"^\s*[-*•●▪◦‣]+\s*", "", line)
        items.extend(part.strip() for part in re.split(r"[,;|]+", line) if part.strip())
    return items


def _detect_heading(line: str) -> tuple[str | None, str]:
    """Return a recognized heading and same-line body, if present."""
    candidate = line.strip()
    if not candidate or _BULLET_PREFIX_PATTERN.match(candidate) or len(candidate.split()) > 8:
        return None, ""

    heading_part, separator, body = candidate.partition(":")
    normalized = _normalize_heading(heading_part if separator else candidate)
    case_formatted = (
        (any(char.isalpha() for char in heading_part) and heading_part.upper() == heading_part)
        or heading_part.istitle()
        or bool(separator)
    )
    if not case_formatted:
        # OCR often inserts spaces between individual heading letters.
        case_formatted = bool(re.fullmatch(r"(?:[A-Z]\s+){2,}[A-Z]", heading_part.strip()))
    if not case_formatted:
        return None, ""

    canonical = _match_heading(normalized)
    if canonical:
        return canonical, body.strip()

    # A short ALL CAPS line can mark an unknown section; start a new other block.
    if not separator and 2 <= len(candidate.split()) <= 5 and any(ch.isalpha() for ch in candidate) and candidate.upper() == candidate:
        return "other", ""
    return None, ""


def _match_heading(normalized: str) -> str | None:
    """Match exact headings first and OCR-noisy forms at a high similarity cutoff."""
    for canonical, synonyms in SECTION_SYNONYMS.items():
        if normalized in synonyms:
            return canonical
    best: tuple[float, str] | None = None
    for canonical, synonyms in SECTION_SYNONYMS.items():
        for synonym in synonyms:
            score = SequenceMatcher(None, normalized, synonym).ratio()
            if best is None or score > best[0]:
                best = (score, canonical)
    if best and best[0] >= HEADING_FUZZY_CUTOFF:
        return best[1]
    # Remove OCR-inserted letter spaces (e.g. S K I L L S).
    compact = normalized.replace(" ", "")
    for canonical, synonyms in SECTION_SYNONYMS.items():
        if any(compact == synonym.replace(" ", "") for synonym in synonyms):
            return canonical
    return None


def _normalize_heading(line: str) -> str:
    """Lowercase a heading and reduce punctuation to spaces."""
    normalized = re.sub(r"[^\w]+", " ", line.strip().rstrip(":").lower(), flags=re.UNICODE)
    return " ".join(normalized.split())


def _append_preamble(sections: dict[str, str], lines: list[str]) -> None:
    """Store text before a heading under contact when it contains contact data."""
    content = "\n".join(lines).strip()
    if not content:
        return
    has_email = _EMAIL_PATTERN.search(content) is not None
    has_phone = any(sum(character.isdigit() for character in match.group()) >= 9
                    for match in _PHONE_PATTERN.finditer(content))
    _append_content(sections, "contact" if has_email or has_phone else "other", content)


def _append_section(sections: dict[str, str], name: str, lines: list[str]) -> None:
    """Append section body, combining repeated sections while preserving order."""
    content = "\n".join(lines).strip()
    if content:
        _append_content(sections, name, content)
    else:
        sections.setdefault(name, "")


def _append_content(sections: dict[str, str], name: str, content: str) -> None:
    """Add content to a section."""
    existing = sections.get(name, "")
    sections[name] = f"{existing}\n{content}" if existing else content
