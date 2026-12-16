"""Parser tests using generated documents and in-memory bytes."""

from io import BytesIO

import pytest
from docx import Document
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader
from PIL import Image, ImageDraw, ImageFont

from app.services.parser import (
    CorruptFileError,
    EmptyTextError,
    FileTooLargeError,
    UnsupportedFileTypeError,
    _clean_text,
    _fix_common_ocr_errors,
    extract_text,
    extract_text_with_source,
)


LONG_TEXT = "Ada Lovelace is a software engineer with experience building reliable systems."


def make_docx() -> bytes:
    """Build a resume-like DOCX with a paragraph and table."""
    stream = BytesIO()
    document = Document()
    document.add_paragraph("Ada Lovelace - Software Engineer")
    table = document.add_table(rows=1, cols=1)
    table.cell(0, 0).text = LONG_TEXT
    document.save(stream)
    return stream.getvalue()


def make_pdf() -> bytes:
    """Build a one-page text PDF using reportlab."""
    stream = BytesIO()
    pdf = canvas.Canvas(stream)
    pdf.drawString(72, 720, LONG_TEXT)
    pdf.save()
    return stream.getvalue()


def test_docx_paragraph_and_table_content() -> None:
    result = extract_text(make_docx(), "resume.docx")
    assert "Ada Lovelace - Software Engineer" in result
    assert LONG_TEXT in result


def test_generated_pdf_content() -> None:
    assert LONG_TEXT in extract_text(make_pdf(), "resume.pdf")


def test_generated_pdf_reports_text_layer_source() -> None:
    text, source = extract_text_with_source(make_pdf(), "resume.pdf")

    assert LONG_TEXT in text
    assert source == "text_layer"


def test_unsupported_extension() -> None:
    with pytest.raises(UnsupportedFileTypeError):
        extract_text(b"plain text" * 10, "resume.txt")


def test_pdf_extension_with_non_pdf_bytes() -> None:
    with pytest.raises(UnsupportedFileTypeError, match="does not match"):
        extract_text(b"not a pdf" * 10, "resume.pdf")


def test_corrupt_pdf_raises_specific_error() -> None:
    with pytest.raises(CorruptFileError):
        extract_text(b"%PDF corrupt contents " * 5, "resume.pdf")


def test_file_over_limit() -> None:
    with pytest.raises(FileTooLargeError):
        extract_text(b"x" * (5 * 1024 * 1024 + 1), "resume.pdf")


def test_near_empty_document() -> None:
    stream = BytesIO()
    document = Document()
    document.add_paragraph("Short text")
    document.save(stream)
    with pytest.raises(EmptyTextError, match="Scanned or image-only"):
        extract_text(stream.getvalue(), "resume.docx")


def test_clean_text_bullets_whitespace_and_unicode() -> None:
    result = _clean_text("Ａda\u00a0 Lovelace\n•  Python   expert\n\n\n● SQL")
    assert result == "Ada Lovelace\n- Python expert\n\n- SQL"


def make_image_only_pdf() -> bytes:
    """Generate a readable image-only PDF in memory for optional OCR tests."""
    image = Image.new("RGB", (1400, 1800), "white")
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=40)
    lines = [
        "SUMMARY: builds dependable software systems for customers.",
        "SKILLS: Python, databases, and cloud platforms.",
        "EXPERIENCE: develops reliable services with measurable results.",
    ]
    for index, line in enumerate(lines):
        draw.text((100, 180 + index * 160), line, fill="black", font=font)
    image_stream = BytesIO()
    image.save(image_stream, format="PNG")
    pdf_stream = BytesIO()
    pdf = canvas.Canvas(pdf_stream)
    pdf.drawImage(ImageReader(BytesIO(image_stream.getvalue())), 0, 0, width=612, height=792)
    pdf.save()
    return pdf_stream.getvalue()


def test_ocr_output_cleanup_only_joins_email_punctuation() -> None:
    assert _fix_common_ocr_errors(
        "email name @ example . com\nDec 2020\ufffdPresent\nordinary  text"
    ) == "email name@example.com\nDec 2020 - Present\nordinary  text"


def test_image_only_pdf_uses_optional_ocr() -> None:
    pytest.importorskip("rapidocr_onnxruntime")
    text = extract_text(make_image_only_pdf(), "synthetic-scan.pdf")

    assert len(text) >= 50
    assert "SUMMARY" in text.upper()


def test_image_only_pdf_has_clean_error_when_ocr_is_unavailable(monkeypatch) -> None:
    from app.services import parser

    def unavailable():
        raise ImportError("simulated missing optional package")

    monkeypatch.setattr(parser, "_get_ocr_engine", unavailable)
    with pytest.raises(EmptyTextError, match="requirements-ocr.txt"):
        extract_text(make_image_only_pdf(), "synthetic-scan.pdf")


def test_image_only_pdf_has_enable_message_when_ocr_is_disabled(monkeypatch) -> None:
    from dataclasses import replace
    from app.services import parser

    monkeypatch.setattr(parser, "settings", replace(parser.settings, enable_ocr=False))
    with pytest.raises(EmptyTextError, match="ENABLE_OCR=true"):
        extract_text(make_image_only_pdf(), "synthetic-scan.pdf")
