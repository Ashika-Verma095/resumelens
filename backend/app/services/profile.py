"""Conservative extraction of identity and contact fields from resume text."""

from dataclasses import dataclass, field
from difflib import SequenceMatcher
import re
from urllib.parse import urlparse

from app.services.sections import SECTION_SYNONYMS, _detect_heading, _normalize_heading


ROLE_WORDS = (
    "engineer", "developer", "analyst", "intern", "manager", "designer", "scientist",
    "consultant", "architect", "administrator", "specialist", "director", "officer",
    "researcher", "technician", "coordinator", "lead", "product owner", "accountant",
)
_EMAIL = re.compile(r"(?<![\w.+-])[^\s@<>]+(?:\s*@\s*|@)[^\s@<>]+(?:\s*\.\s*[A-Za-z]{2,})+", re.I)
_PHONE_CANDIDATE = re.compile(r"(?<!\w)\+?[\dOolI][\dOolI\s().-]{7,}[\dOolI](?!\w)", re.I)
_URL = re.compile(
    r"(?:https?://|www\.)[^\s,;<>]+|(?<![@\w])[\w-]+\.(?:com|org|net|io|dev|me|co)(?:/[^\s,;<>]*)?",
    re.I,
)
_POSTCODE = re.compile(r"\b\d{5,6}\b")
COMMON_EMAIL_DOMAINS = ("gmail.com", "yahoo.com", "outlook.com", "hotmail.com", "icloud.com")


@dataclass
class CandidateProfile:
    """Identity fields found in a resume; absent or uncertain data stays None."""

    name: str | None = None
    designation: str | None = None
    email: str | None = None
    email_confidence: str | None = None
    phone: str | None = None
    address: str | None = None
    links: dict[str, str] = field(default_factory=dict)


def extract_profile(text: str, email_from_ocr: bool = False) -> CandidateProfile:
    """Extract likely profile details from the document's opening contact block."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    block = _top_block(lines)
    contact_scan = _contact_scan(lines)
    profile = CandidateProfile()

    for line in contact_scan:
        if profile.email is None:
            email_match = _EMAIL.search(line)
            if email_match:
                # Preserve the detected string; confidence may flag it but never repairs it.
                profile.email = email_match.group()
                profile.email_confidence = _email_confidence(profile.email, email_from_ocr)
        if profile.phone is None:
            phone_match = _PHONE_CANDIDATE.search(line)
            if phone_match:
                profile.phone = _normalize_phone(phone_match.group())
        url_line = _EMAIL.sub("", line)
        for match in _URL.finditer(url_line):
            url = match.group().rstrip(".,)")
            link_type = _link_type(url)
            if link_type and link_type not in profile.links:
                profile.links[link_type] = url

    profile.name = _find_name(block or contact_scan)
    profile.designation = _find_designation(block or contact_scan, profile.name)
    profile.address = _find_address(contact_scan, profile)
    return profile


def _top_block(lines: list[str]) -> list[str]:
    """Return lines before the first known or likely section heading."""
    for index, line in enumerate(lines):
        heading, _body = _detect_heading(line)
        if heading and heading != "other":
            return lines[:index]
    return lines[:12]


def _find_name(lines: list[str]) -> str | None:
    """Pick a short, formatted alphabetic line that is not a role or heading."""
    candidates = list(lines[:6])
    # OCR can place each part of a stacked name on its own short line.
    for first, second in zip(lines[:5], lines[1:6]):
        if len(first.split()) == len(second.split()) == 1 and first.isalpha() and second.isalpha():
            candidates.append(f"{first} {second}")
    for line in candidates:
        words = line.split()
        letters = [char for char in line if char.isalpha()]
        if not 2 <= len(words) <= 4 or not letters or sum(char.isalpha() for char in line) / len(line) < 0.7:
            continue
        if re.search(r"\d|[@:/\\]", line) or _is_section_heading(line):
            continue
        if any(role in line.casefold() for role in ROLE_WORDS):
            continue
        if line.isupper() or line.istitle():
            return line
    return None


def _find_designation(lines: list[str], name: str | None) -> str | None:
    """Find a nearby role-like line in the top contact block."""
    for line in lines[:8]:
        if line == name or _is_section_heading(line) or re.search(r"[@\d]", line):
            continue
        if len(line.split()) <= 8 and any(re.search(rf"\b{re.escape(word)}\b", line, re.I) for word in ROLE_WORDS):
            return line
    return None


def _find_address(lines: list[str], profile: CandidateProfile) -> str | None:
    """Return a location-like contact line only when there is a visible cue."""
    excluded = {value.casefold() for value in (profile.name, profile.designation, profile.email, profile.phone) if value}
    for line in lines:
        label_match = re.match(r"^\s*(?:address|location|residence)\s*:\s*(.+)$", line, re.I)
        if label_match:
            return label_match.group(1).strip() or None
        if line.casefold() in excluded or _is_section_heading(line) or _URL.search(line):
            continue
        if _EMAIL.search(line) or _PHONE_CANDIDATE.search(line):
            continue
        has_postcode = _POSTCODE.search(line) is not None
        comma_parts = [part.strip() for part in line.split(",") if part.strip()]
        if has_postcode or (2 <= len(comma_parts) <= 4 and all(len(part.split()) <= 5 for part in comma_parts)):
            return line
    return None


def _contact_scan(lines: list[str]) -> list[str]:
    """Inspect the opening contact column until substantive resume content begins."""
    substantive = {"summary", "skills", "experience", "education", "projects", "languages", "certifications", "achievements"}
    scanned: list[str] = []
    for line in lines[:40]:
        heading, _body = _detect_heading(line)
        if heading in substantive:
            break
        scanned.append(line)
    return scanned


def _normalize_email(raw: str) -> str:
    """Remove OCR whitespace around email punctuation without guessing characters."""
    value = re.sub(r"\s*@\s*", "@", raw.strip())
    return re.sub(r"\s*\.\s*", ".", value)


def _email_confidence(raw: str, email_from_ocr: bool) -> str:
    """Flag provider near-misses or unusual OCR strings without modifying the address."""
    if "@" not in raw:
        return "low"
    domain = re.sub(r"\s+", "", raw.rsplit("@", 1)[1]).casefold()
    if any(0 < _difflib_edit_distance(domain, provider) <= 2 for provider in COMMON_EMAIL_DOMAINS):
        return "low"
    unusual_character = any(character.isspace() or character in "|{}![]\\" for character in raw)
    if email_from_ocr and (unusual_character or re.search(r"\d", domain)):
        return "low"
    return "high"


def _difflib_edit_distance(left: str, right: str) -> int:
    """Estimate small domain edit distance from standard-library difflib opcodes."""
    matcher = SequenceMatcher(None, left, right, autojunk=False)
    return sum(
        max(i2 - i1, j2 - j1)
        for tag, i1, i2, j1, j2 in matcher.get_opcodes()
        if tag != "equal"
    )


def _normalize_phone(raw: str) -> str:
    """Normalize O/l only in a digit-like sequence, preserving other ambiguity."""
    compact = re.sub(r"[\s().-]", "", raw)
    if not re.fullmatch(r"\+?[\dOolI]+", compact, re.I):
        return raw.strip()
    # Require enough unambiguous digits to avoid turning letter-only strings into phone numbers.
    if sum(character.isdigit() for character in compact) < 7:
        return raw.strip()
    return compact.translate(str.maketrans({"O": "0", "o": "0", "l": "1", "I": "1", "i": "1"}))


def _link_type(url: str) -> str | None:
    """Classify an extracted URL by its visible host."""
    host = urlparse(url if "://" in url else f"https://{url}").netloc.casefold()
    if "linkedin." in host:
        return "linkedin"
    if "github." in host:
        return "github"
    if host and "linkedin." not in host and "github." not in host:
        return "portfolio"
    return None


def _is_section_heading(line: str) -> bool:
    """Check exact recognized section labels independently of section parsing."""
    normalized = _normalize_heading(line.rstrip(":"))
    return any(normalized == alias for aliases in SECTION_SYNONYMS.values() for alias in aliases)
