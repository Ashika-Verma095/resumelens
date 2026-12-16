"""Conservative date range extraction with section attribution."""

from dataclasses import dataclass
from datetime import date
import re

from app.services.sections import _detect_heading


MONTHS = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3,
    "apr": 4, "april": 4, "may": 5, "jun": 6, "june": 6, "jul": 7,
    "july": 7, "aug": 8, "august": 8, "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
}
_MONTH_PATTERN = "(?:" + "|".join(sorted(MONTHS, key=len, reverse=True)) + r")\.?"
_ATOM = rf"(?:{_MONTH_PATTERN}\s+\d{{4}}|\d{{1,2}}/\d{{4}}|(?<![\d.])\d{{4}}(?![\d.]))"
_PRESENT = r"(?:present|current|till\s+date|to\s+date)"
_PHONE_LINE = re.compile(r"(?<!\w)\+?\d[\d\s().-]{7,}\d(?!\w)")
_RANGE_PATTERN = re.compile(rf"(?P<start>{_ATOM})\s*(?:-|–|—|\bto\b)\s*(?P<end>{_ATOM}|{_PRESENT})", re.I)
_SINGLE_PATTERN = re.compile(rf"(?<![\d./])(?P<date>{_ATOM})(?![\d./])", re.I)


@dataclass(frozen=True)
class DateRange:
    """A date or range in normalized year/month form, with source location."""

    raw: str
    start: str | None
    end: str | None
    is_present: bool
    line_index: int
    section: str | None = None
    invalid: bool = False


def extract_date_ranges(text: str) -> list[DateRange]:
    """Extract supported date formats without inferring missing months or years."""
    found: list[DateRange] = []
    current_section: str | None = None
    current_year = date.today().year
    for line_index, line in enumerate(text.splitlines()):
        heading, _body = _detect_heading(line)
        if heading:
            current_section = heading
        # Full dates, phone numbers, and software versions are outside this date grammar.
        if (
            re.search(r"\b\d{1,2}/\d{1,2}/\d{4}\b", line)
            or re.search(r"\b\d+\.\d+\b", line)
            or any(sum(char.isdigit() for char in match.group()) >= 9 for match in _PHONE_LINE.finditer(line))
        ):
            continue
        ranges = list(_RANGE_PATTERN.finditer(line))
        occupied: list[tuple[int, int]] = []
        for match in ranges:
            start, start_year, start_month = _parse_atom(match.group("start"))
            end_text = match.group("end")
            is_present = bool(re.fullmatch(_PRESENT, end_text, re.I))
            end = None if is_present else _parse_atom(end_text)[0]
            end_year, end_month = (None, None) if is_present else _parse_atom(end_text)[1:]
            invalid = (
                start_year < 1970 or start_year > current_year + 1
                or (start_month is not None and not 1 <= start_month <= 12)
                or (end_year is not None and (end_year < 1970 or end_year > current_year + 1))
                or (end_month is not None and not 1 <= end_month <= 12)
                or (end_year is not None and _date_key(end_year, end_month) < _date_key(start_year, start_month))
            )
            found.append(DateRange(match.group(), start, end, is_present, line_index, current_section, invalid))
            occupied.append(match.span())
        for match in _SINGLE_PATTERN.finditer(line):
            if any(match.start() < end and match.end() > begin for begin, end in occupied):
                continue
            normalized, year, month = _parse_atom(match.group("date"))
            invalid = year < 1970 or year > current_year + 1 or (month is not None and not 1 <= month <= 12)
            found.append(DateRange(match.group(), normalized, None, False, line_index, current_section, invalid))
            occupied.append(match.span())
    return found


def estimate_experience_months(ranges: list[DateRange]) -> int | None:
    """Sum reliable experience periods, merging overlaps; return None if none qualify."""
    now = date.today()
    current_key = now.year * 12 + now.month
    intervals: list[tuple[int, int]] = []
    for item in ranges:
        if item.section != "experience" or item.invalid or not item.start:
            continue
        start = _normalized_key(item.start)
        if start is None:
            continue
        if item.is_present:
            end = current_key
        elif item.end:
            end = _normalized_key(item.end)
            if end is None:
                continue
        else:
            continue
        if end >= start:
            intervals.append((start, end))
    if not intervals:
        return None
    intervals.sort()
    merged: list[list[int]] = []
    for start, end in intervals:
        if not merged or start > merged[-1][1]:
            merged.append([start, end])
        else:
            merged[-1][1] = max(merged[-1][1], end)
    return sum(end - start for start, end in merged)


def _parse_atom(value: str) -> tuple[str, int, int | None]:
    """Normalize a year, month/year, or named-month/year date atom."""
    value = value.strip().rstrip(".")
    if "/" in value:
        month_text, year_text = value.split("/", 1)
        month, year = int(month_text), int(year_text)
        return f"{year:04d}-{month:02d}", year, month
    month_match = re.fullmatch(rf"({_MONTH_PATTERN})\s+(\d{{4}})", value, re.I)
    if month_match:
        month_name = month_match.group(1).rstrip(".").casefold()
        month, year = MONTHS[month_name], int(month_match.group(2))
        return f"{year:04d}-{month:02d}", year, month
    year = int(value)
    return f"{year:04d}", year, None


def _date_key(year: int, month: int | None) -> int:
    """Convert a year/month to an orderable integer without inventing a month."""
    return year * 12 + (month or 1)


def _normalized_key(value: str) -> int | None:
    """Convert normalized year or year-month text to a comparable month index."""
    match = re.fullmatch(r"(\d{4})(?:-(\d{2}))?", value)
    if not match:
        return None
    year = int(match.group(1))
    month = int(match.group(2) or "1")
    return year * 12 + month
