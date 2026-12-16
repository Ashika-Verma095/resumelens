"""Date extraction and experience interval tests."""

from app.services.dates import DateRange, estimate_experience_months, extract_date_ranges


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
