"""Parser resource-limit tests using generated documents."""

from dataclasses import replace
from io import BytesIO
import zipfile

import pytest
from docx import Document
from reportlab.pdfgen import canvas

from app.services import parser
from app.services.parser import FileTooLargeError, extract_text


def _pdf(page_count: int) -> bytes:
    """Create a PDF with a deterministic number of generated pages."""
    output = BytesIO()
    document = canvas.Canvas(output)
    for index in range(page_count):
        document.drawString(72, 720, f"Synthetic page {index} with generated text content.")
        document.showPage()
    document.save()
    return output.getvalue()


def _docx(paragraph_count: int) -> bytes:
    """Create a DOCX with generated paragraphs."""
    output = BytesIO()
    document = Document()
    for index in range(paragraph_count):
        document.add_paragraph(f"Synthetic paragraph number {index} with enough descriptive content.")
    document.save(output)
    return output.getvalue()


def test_pdf_page_limit_is_enforced(monkeypatch) -> None:
    monkeypatch.setattr(parser, "settings", replace(parser.settings, max_pdf_pages=1))
    with pytest.raises(FileTooLargeError, match="maximum of 1 pages"):
        extract_text(_pdf(2), "generated.pdf")


def test_docx_uncompressed_size_limit_is_checked_before_parsing(monkeypatch) -> None:
    document = _docx(1)
    expanded = BytesIO()
    with zipfile.ZipFile(BytesIO(document)) as source, zipfile.ZipFile(expanded, "w") as target:
        for item in source.infolist():
            target.writestr(item.filename, source.read(item.filename))
        target.writestr("word/oversized.xml", b"x" * (2 * 1024 * 1024))
    monkeypatch.setattr(parser, "settings", replace(parser.settings, max_docx_uncompressed_mb=1))
    monkeypatch.setattr(parser, "Document", lambda *_args, **_kwargs: pytest.fail("DOCX parsed before zip size check"))

    with pytest.raises(FileTooLargeError, match="uncompressed size limit"):
        extract_text(expanded.getvalue(), "generated.docx")


def test_docx_paragraph_limit_is_enforced(monkeypatch) -> None:
    monkeypatch.setattr(parser, "settings", replace(parser.settings, max_docx_paragraphs=100))
    with pytest.raises(FileTooLargeError, match="maximum of 100 paragraphs"):
        extract_text(_docx(101), "generated.docx")
