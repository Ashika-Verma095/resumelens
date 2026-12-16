"""Date extraction and experience interval tests."""

from datetime import date

from app.services.dates import (
    DateRange, date_section_warnings, estimate_experience_months, extract_date_ranges,
)


def test_supported_month_year_and_present_formats_are_normalized() -> None:
    text = """EXPERIENCE
Jan 2020 - Present
January 2020 to March 2022
03/2020 - 05/2021
2019 - 2021
2018-Present
Sept. 2021 - Current
2022 - Till date
EDUCATION
2021
"""
    ranges = extract_date_ranges(text)
    valid = [item for item in ranges if not item.invalid]

    assert [(item.start, item.end, item.is_present) for item in valid[:7]] == [
        ("2020-01", None, True), ("2020-01", "2022-03", False),
        ("2020-03", "2021-05", False), ("2019", "2021", False),
        ("2018", None, True), ("2021-09", None, True), ("2022", None, True),
    ]
    assert valid[-1].section == "education"
    assert valid[-1].start == "2021"


def test_impossible_or_reversed_dates_are_marked_invalid() -> None:
    ranges = extract_date_ranges("EXPERIENCE\n13/2020 - 05/2021\n2022 - 2020\n1960")

    assert len(ranges) == 3
    assert all(item.invalid for item in ranges)


def test_phone_pincode_birth_date_and_version_are_not_dates() -> None:
    ranges = extract_date_ranges(
        "CONTACT\n+91 98765 43210\nPostal code 560001\nDOB 14/05/2000\nVersion 3.11"
    )

    assert ranges == []


def test_experience_month_estimate_merges_overlaps_and_ignores_other_sections() -> None:
    ranges = [
        DateRange("2020-01 to 2021-01", "2020-01", "2021-01", False, 0, "experience"),
        DateRange("2020-06 to 2022-01", "2020-06", "2022-01", False, 1, "experience"),
        DateRange("2010-01 to 2020-01", "2010-01", "2020-01", False, 2, "education"),
    ]

    assert estimate_experience_months(ranges) == 24


def test_experience_estimate_returns_none_without_complete_reliable_range() -> None:
    assert estimate_experience_months([DateRange("2020", "2020", None, False, 0, "experience")]) is None
    assert estimate_experience_months([]) is None


def test_present_range_starting_44_months_before_today() -> None:
    ranges = [DateRange("Apr 2023 - Present", "2023-04", None, True, 1, "experience")]
    assert estimate_experience_months(ranges, today=date(2026, 12, 16)) == 44


def test_present_range_starting_in_current_month_returns_zero() -> None:
    ranges = [DateRange("Dec 2026 - Present", "2026-12", None, True, 1, "experience")]
    assert estimate_experience_months(ranges, today=date(2026, 12, 16)) == 0


def test_future_start_is_excluded() -> None:
    ranges = [DateRange("Jan 2027 - Present", "2027-01", None, True, 1, "experience")]
    assert estimate_experience_months(ranges, today=date(2026, 12, 16)) is None


def test_overlapping_ranges_are_not_double_counted_with_injected_today() -> None:
    ranges = [
        DateRange("Jan 2020 - Jan 2022", "2020-01", "2022-01", False, 1, "experience"),
        DateRange("Jun 2021 - Jan 2023", "2021-06", "2023-01", False, 2, "experience"),
    ]
    assert estimate_experience_months(ranges, today=date(2026, 12, 16)) == 36


def test_completed_experience_range_uses_month_difference() -> None:
    ranges = [DateRange("Jan 2022 - Jan 2024", "2022-01", "2024-01", False, 1, "experience")]
    assert estimate_experience_months(ranges, today=date(2026, 12, 16)) == 24


def test_same_month_interval_is_zero_not_missing() -> None:
    ranges = [DateRange("Dec 2026 - Dec 2026", "2026-12", "2026-12", False, 1, "experience")]
    assert estimate_experience_months(ranges, today=date(2026, 12, 16)) == 0


def test_date_warning_is_generic_and_counts_only_possible_jobs() -> None:
    text = """SKILLS
Python
Senior Engineer | Synthetic Company
April 2023 - Present
EDUCATION
Synthetic University
Aug 2019 - May 2023
"""
    warnings = date_section_warnings(text, extract_date_ranges(text))
    assert warnings == [
        "1 date range found outside experience; section attribution may be unreliable."
    ]
    assert "Synthetic" not in warnings[0]
