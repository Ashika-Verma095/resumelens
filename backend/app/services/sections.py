"""Detect named resume sections from plain text."""

import re


EXPECTED_CORE_SECTIONS = ("summary", "skills", "experience", "education", "projects")

SECTION_SYNONYMS = {
    "contact": {
        "contact", "contact details", "contact information", "personal details", "personal information"
    },
    "summary": {
        "summary", "professional summary", "profile", "professional profile",
        "objective", "career objective", "about me"
    },
    "skills": {
        "skills", "technical skills", "core competencies", "competencies", "key skills",
        "areas of expertise", "technology stack"
    },
    "experience": {
        "experience", "work experience", "professional experience", "employment",
        "employment history", "work history", "career history"
    },
    "education": {
        "education", "academic background", "educational background", "education and qualifications"
    },
    "projects": {"projects", "personal projects", "selected projects", "project experience"},
    "certifications": {
        "certifications", "certificates", "licenses and certifications", "licenses", "licences"
    },
    "achievements": {
        "achievements", "awards", "honors", "honours", "accomplishments", "awards and honors"
    },
}

EMAIL_PATTERN = re.compile(r"\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b")
PHONE_PATTERN = re.compile(r"(?<!\w)\+?\d[\d\s().-]{7,}\d(?!\w)")
BULLET_PREFIX_PATTERN = re.compile(r"^\s*[-*•●▪◦‣]\s*")


def detect_sections(text: str) -> dict[str, str]:
    """Map recognized canonical headings to their following text content."""
    sections: dict[str, str] = {}
    preamble: list[str] = []
    current_section: str | None = None
    section_lines: list[str] = []

    for line in text.splitlines():
        heading = _detect_heading(line)
        if heading is None:
            (preamble if current_section is None else section_lines).append(line)
            continue

        if current_section is None:
            _append_preamble(sections, preamble)
        else:
            _append_section(sections, current_section, section_lines)
        current_section = heading
        section_lines = []

    if current_section is None:
        _append_preamble(sections, preamble)
    else:
        _append_section(sections, current_section, section_lines)
    return sections


def get_section_status(sections: dict[str, str]) -> tuple[list[str], list[str]]:
    """Return present and missing core sections in a stable order."""
    found = [
        name for name in EXPECTED_CORE_SECTIONS
        if sections.get(name, "").strip()
    ]
    missing = [name for name in EXPECTED_CORE_SECTIONS if name not in found]
    return found, missing


def _detect_heading(line: str) -> str | None:
    """Recognize a short formatted heading without treating bullets as headings."""
    candidate = line.strip()
    if not candidate or BULLET_PREFIX_PATTERN.match(candidate):
        return None
    if len(candidate.split()) > 5:
        return None

    has_heading_case = (
        (any(char.isalpha() for char in candidate) and candidate.upper() == candidate)
        or candidate.istitle()
        or candidate.endswith(":")
    )
    if not has_heading_case:
        return None

    normalized = _normalize_heading(candidate)
    for canonical, synonyms in SECTION_SYNONYMS.items():
        if normalized in synonyms:
            return canonical
    return None


def _normalize_heading(line: str) -> str:
    """Lowercase a heading and reduce punctuation to spaces."""
    without_colon = re.sub(r":+$", "", line.strip())
    normalized = re.sub(r"[^\w]+", " ", without_colon.lower(), flags=re.UNICODE)
    return " ".join(normalized.split())


def _append_preamble(sections: dict[str, str], lines: list[str]) -> None:
    """Store pre-heading text as contact details or unclassified content."""
    content = "\n".join(lines).strip()
    if not content:
        return
    has_email = EMAIL_PATTERN.search(content) is not None
    has_phone = any(sum(character.isdigit() for character in match.group()) >= 9
                    for match in PHONE_PATTERN.finditer(content))
    target = "contact" if has_email or has_phone else "other"
    _append_content(sections, target, content)


def _append_section(sections: dict[str, str], name: str, lines: list[str]) -> None:
    """Append a section body, combining repeated headings when present."""
    content = "\n".join(lines).strip()
    if content:
        _append_content(sections, name, content)
    else:
        sections.setdefault(name, "")


def _append_content(sections: dict[str, str], name: str, content: str) -> None:
    """Add content to a section while preserving repeated-section order."""
    existing = sections.get(name, "")
    sections[name] = f"{existing}\n{content}" if existing else content
