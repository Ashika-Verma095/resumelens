"""Parser tests using generated documents and in-memory bytes."""

from io import BytesIO

import pytest
from docx import Document
from reportlab.pdfgen import canvas

from app.services.parser import (
    CorruptFileError,
    EmptyTextError,
    FileTooLargeError,
    UnsupportedFileTypeError,
    _clean_text,
    extract_text,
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
