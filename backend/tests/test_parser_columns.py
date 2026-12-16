"""PDF layout tests for single- and two-column resumes."""

from io import BytesIO

from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

from app.services.parser import _detect_column_split, extract_text
from app.services.sections import detect_sections
from app.services.profile import extract_profile


def _make_pdf(draw_pages) -> bytes:
    """Create a PDF in memory by calling a drawing function per page."""
    stream = BytesIO()
    pdf = canvas.Canvas(stream, pagesize=letter)
    for draw_page in draw_pages:
        draw_page(pdf)
        pdf.showPage()
    pdf.save()
    return stream.getvalue()


def _draw_lines(pdf, x: float, start_y: float, lines: list[str], gap: float = 24) -> None:
    """Draw lines top-to-bottom using PDF baseline coordinates."""
    for index, line in enumerate(lines):
        pdf.drawString(x, start_y - index * gap, line)


def _assert_order(text: str, markers: list[str]) -> None:
    """Assert that all unique text markers occur in their requested order."""
    positions = [text.index(marker) for marker in markers]
    assert positions == sorted(positions)


def test_single_column_pdf_preserves_order_without_splitting() -> None:
    lines = [
        "SINGLE_COLUMN_FIRST_MARKER: Product engineer with extensive experience.",
        "SINGLE_COLUMN_SECOND_MARKER: Built reliable services for customers.",
        "SINGLE_COLUMN_THIRD_MARKER: Education and qualifications follow.",
    ]
    pdf_bytes = _make_pdf([lambda pdf: _draw_lines(pdf, 54, 730, lines)])

    text = extract_text(pdf_bytes, "single-column.pdf")

    _assert_order(text, ["SINGLE_COLUMN_FIRST_MARKER", "SINGLE_COLUMN_SECOND_MARKER", "SINGLE_COLUMN_THIRD_MARKER"])
    assert text.count("SINGLE_COLUMN_FIRST_MARKER") == 1


def test_two_columns_are_read_left_then_right_and_keep_line_order() -> None:
    left = ["LEFT_CONTACT_ALPHA", "LEFT_SKILLS_BRAVO", "LEFT_LANGUAGES_CHARLIE"]
    right = ["RIGHT_SUMMARY_DELTA", "RIGHT_EXPERIENCE_ECHO", "RIGHT_EDUCATION_FOXTROT"]
    pdf_bytes = _make_pdf(
        [
            lambda pdf: (
                _draw_lines(pdf, 32, 730, left),
                _draw_lines(pdf, 340, 730, right),
            )
        ]
    )

    text = extract_text(pdf_bytes, "two-column.pdf")

    _assert_order(text, left)
    _assert_order(text, right)
    assert max(text.index(marker) for marker in left) < min(text.index(marker) for marker in right)


def test_full_width_header_is_extracted_before_both_columns() -> None:
    header = "RESUME_HEADER_CANDIDATE_NAME_AND_TITLE"
    left = ["HEADER_TEST_LEFT_ONE", "HEADER_TEST_LEFT_TWO"]
    right = ["HEADER_TEST_RIGHT_ONE", "HEADER_TEST_RIGHT_TWO"]

    def draw(pdf) -> None:
        pdf.drawCentredString(306, 752, header)
        _draw_lines(pdf, 32, 690, left)
        _draw_lines(pdf, 340, 690, right)

    text = extract_text(_make_pdf([draw]), "two-column-header.pdf")

    assert text.index(header) < text.index(left[0])
    _assert_order(text, left)
    _assert_order(text, right)
    assert max(text.index(marker) for marker in left) < min(text.index(marker) for marker in right)


def test_centered_single_column_text_is_not_detected_as_columns() -> None:
    lines = [
        "CENTERED_FIRST_MARKER A long centered sentence spanning the middle of the page.",
        "CENTERED_SECOND_MARKER Another centered sentence continues the paragraph.",
        "CENTERED_THIRD_MARKER Final centered line preserves normal reading order.",
    ]

    def draw(pdf) -> None:
        for index, line in enumerate(lines):
            pdf.drawCentredString(306, 720 - index * 32, line)

    pdf_bytes = _make_pdf([draw])
    text = extract_text(pdf_bytes, "centered-single-column.pdf")

    _assert_order(text, ["CENTERED_FIRST_MARKER", "CENTERED_SECOND_MARKER", "CENTERED_THIRD_MARKER"])

    import pdfplumber

    with pdfplumber.open(BytesIO(pdf_bytes)) as pdf:
        assert _detect_column_split(pdf.pages[0].extract_words(), pdf.pages[0].width) is None


def test_multi_page_pdf_detects_columns_per_page() -> None:
    left = ["PAGE_ONE_LEFT_FIRST", "PAGE_ONE_LEFT_SECOND"]
    right = ["PAGE_ONE_RIGHT_FIRST", "PAGE_ONE_RIGHT_SECOND"]
    page_two = [
        "PAGE_TWO_SINGLE_FIRST: broad text continues across the page as one column.",
        "PAGE_TWO_SINGLE_SECOND: these lines retain their natural order.",
    ]

    pdf_bytes = _make_pdf(
        [
            lambda pdf: (
                _draw_lines(pdf, 32, 730, left),
                _draw_lines(pdf, 340, 730, right),
            ),
            lambda pdf: _draw_lines(pdf, 54, 730, page_two),
        ]
    )
    text = extract_text(pdf_bytes, "mixed-pages.pdf")

    assert max(text.index(marker) for marker in left) < min(text.index(marker) for marker in right)
    _assert_order(text, page_two)
    assert text.index(page_two[0].split(":")[0]) > text.index(right[-1])


def test_bullet_heavy_left_column_keeps_bullet_markers() -> None:
    left = [
        "– BULLET_COLUMN_FIRST: Python",
        "– BULLET_COLUMN_SECOND: FastAPI",
        "– BULLET_COLUMN_THIRD: Writing",
    ]
    right = ["BULLET_RIGHT_SUMMARY", "BULLET_RIGHT_EXPERIENCE"]
    pdf_bytes = _make_pdf(
        [
            lambda pdf: (
                _draw_lines(pdf, 32, 730, left),
                _draw_lines(pdf, 340, 730, right),
            )
        ]
    )

    text = extract_text(pdf_bytes, "bullets.pdf")

    assert "- BULLET_COLUMN_FIRST" in text
    assert "- BULLET_COLUMN_SECOND" in text
    assert "- BULLET_COLUMN_THIRD" in text
    assert max(text.index(marker) for marker in ["BULLET_COLUMN_FIRST", "BULLET_COLUMN_SECOND", "BULLET_COLUMN_THIRD"]) < min(
        text.index(marker) for marker in right
    )


def test_searchable_two_column_pdf_with_ocr_like_noise() -> None:
    left = ["PHONE", "+91 98O65 43I21", "S K I L L S", "Python, SQL"]
    right = ["Work Experlence", "Built dependable services.", "EDUCATION", "Degree details."]
    pdf_bytes = _make_pdf(
        [lambda pdf: (_draw_lines(pdf, 32, 730, left), _draw_lines(pdf, 340, 730, right))]
    )

    text = extract_text(pdf_bytes, "noisy-two-column.pdf")
    sections = detect_sections(text)
    profile = extract_profile(text)

    assert sections["skills"] == "Python, SQL"
    assert sections["experience"] == "Built dependable services."
    assert profile.phone == "+919806543121"
