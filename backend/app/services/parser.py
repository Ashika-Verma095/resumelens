"""In-memory extraction and cleanup for PDF and DOCX resumes."""

from io import BytesIO
import re
import unicodedata
import pdfplumber
from docx import Document
from docx.oxml.table import CT_Tbl
from docx.oxml.text.paragraph import CT_P
from docx.table import Table
from docx.text.paragraph import Paragraph

from app.config import settings


class UnsupportedFileTypeError(ValueError):
    """The extension or file signature is not a supported document type."""


class FileTooLargeError(ValueError):
    """The uploaded file exceeds the configured byte limit."""


class EmptyTextError(ValueError):
    """The document contains too little extractable text to analyze."""


class CorruptFileError(ValueError):
    """The uploaded document is damaged or cannot be opened."""


def extract_text(file_bytes: bytes, filename: str) -> str:
    """Extract clean text from an in-memory PDF or DOCX upload."""
    if len(file_bytes) > settings.max_file_size_bytes:
        raise FileTooLargeError(
            f"File exceeds the maximum size of {settings.max_file_size_mb} MB."
        )
    file_type = _detect_file_type(file_bytes, filename)
    try:
        raw_text = _extract_pdf(file_bytes) if file_type == "pdf" else _extract_docx(file_bytes)
    except CorruptFileError:
        raise
    except Exception as error:
        raise CorruptFileError("The uploaded file is corrupt or unreadable.") from error

    cleaned = _clean_text(raw_text)
    if len(cleaned) < 50:
        raise EmptyTextError(
            "The document contains too little readable text. Scanned or image-only PDFs are not supported."
        )
    return cleaned


def _detect_file_type(file_bytes: bytes, filename: str) -> str:
    """Match a supported filename extension with its magic bytes."""
    extension = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if extension == ".pdf" and file_bytes.startswith(b"%PDF"):
        return "pdf"
    if extension == ".docx" and file_bytes.startswith(b"PK"):
        return "docx"
    if extension not in {".pdf", ".docx"}:
        raise UnsupportedFileTypeError("Unsupported file type. Upload a PDF or DOCX file.")
    raise UnsupportedFileTypeError("The file extension does not match its contents.")


def _extract_pdf(file_bytes: bytes) -> str:
    """Extract text page by page from a PDF held in memory."""
    with pdfplumber.open(BytesIO(file_bytes)) as pdf:
        return "\n".join(page.extract_text() or "" for page in pdf.pages)


def _extract_docx(file_bytes: bytes) -> str:
    """Extract paragraphs and table cells in their document order."""
    document = Document(BytesIO(file_bytes))
    parts: list[str] = []
    body = document.element.body
    for child in body.iterchildren():
        if isinstance(child, CT_P):
            parts.append(Paragraph(child, document).text)
        elif isinstance(child, CT_Tbl):
            table = Table(child, document)
            parts.extend(cell.text for row in table.rows for cell in row.cells)
    return "\n".join(parts)


def _clean_text(text: str) -> str:
    """Normalize Unicode, bullets, whitespace, and blank lines."""
    normalized = unicodedata.normalize("NFKC", text).replace("\u00a0", " ")
    bullet_chars = "•●▪◦‣∙–—−"
    normalized = re.sub(f"([{re.escape(bullet_chars)}])\\s*", "- ", normalized)
    normalized = re.sub(r"[ \t\f\v]+", " ", normalized)
    lines = [line.rstrip() for line in normalized.splitlines()]
    normalized = "\n".join(lines)
    normalized = re.sub(r"\n{3,}", "\n\n", normalized)
    return normalized.strip()
