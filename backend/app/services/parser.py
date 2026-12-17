"""In-memory extraction and cleanup for PDF and DOCX resumes."""

from io import BytesIO
import re
import unicodedata
import math
import zipfile
from functools import lru_cache
from typing import Any
import pdfplumber
from docx import Document
from docx.oxml.table import CT_Tbl
from docx.oxml.text.paragraph import CT_P
from docx.table import Table
from docx.text.paragraph import Paragraph
from pdfplumber.page import Page

from app.config import settings

# Restrict split candidates to page interior so margins cannot look like columns.
COLUMN_SEARCH_MIN_RATIO = 0.15
COLUMN_SEARCH_MAX_RATIO = 0.85
# Each detected column must contain a meaningful share of the page's words.
MIN_COLUMN_WORD_RATIO = 0.15
# Repeated vertical rows on both sides distinguish columns from wide word gaps.
MIN_COLUMN_LINE_COUNT = 2
# Use pdfplumber's default vertical tolerance when grouping words into rows.
PDF_TEXT_LINE_Y_TOLERANCE = 3.0
# Allow narrow real gutters while retaining an absolute and page-relative floor.
MIN_GUTTER_ABSOLUTE_WIDTH = 10.0
MIN_GUTTER_WIDTH_RATIO = 0.02
# A true gutter should be clearly larger than ordinary word spacing.
GUTTER_TO_WORD_SPACE_RATIO = 3.0
# Require a clear gutter on most rows that have words on both sides of it.
MIN_CLEAR_GUTTER_LINE_RATIO = 0.70
# A small number of full-width header words may cross an otherwise clear gutter.
MAX_GUTTER_CROSSING_WORD_RATIO = 0.05
# The inspected centered name sits in the top 5.3% of the page; allow a little more room.
HEADER_SCAN_HEIGHT_RATIO = 0.12
# Centered header words may sit beside, rather than cross, the detected gutter.
HEADER_CENTER_TOLERANCE_RATIO = 0.08
# Raster inspection showed scan headers may begin below the text-layer top margin.
OCR_HEADER_SCAN_HEIGHT_RATIO = 0.20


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
    text, _source = extract_text_with_source(file_bytes, filename)
    return text


def extract_text_with_source(file_bytes: bytes, filename: str) -> tuple[str, str]:
    """Return cleaned text and its extraction source without persisting upload bytes."""
    if len(file_bytes) > settings.max_file_size_bytes:
        raise FileTooLargeError(
            f"File exceeds the maximum size of {settings.max_file_size_mb} MB."
        )
    file_type = _detect_file_type(file_bytes, filename)
    source = "text_layer" if file_type == "pdf" else "docx"
    try:
        raw_text = _extract_pdf(file_bytes) if file_type == "pdf" else _extract_docx(file_bytes)
    except (CorruptFileError, FileTooLargeError):
        raise
    except Exception as error:
        raise CorruptFileError("The uploaded file is corrupt or unreadable.") from error

    cleaned = _clean_text(raw_text)
    if len(cleaned) < 50:
        if file_type == "pdf" and settings.enable_ocr:
            try:
                raw_text = _ocr_pdf(file_bytes)
            except ImportError as error:
                raise EmptyTextError(
                    "This PDF appears scanned or image-only. Install optional OCR with "
                    "'backend\\.venv\\Scripts\\python.exe -m pip install -r backend\\requirements-ocr.txt' "
                    "or set ENABLE_OCR=false."
                ) from error
            except Exception:
                raise EmptyTextError(
                    "OCR could not read this scanned PDF. Verify the optional OCR installation, "
                    "then retry or set ENABLE_OCR=false."
                ) from error
            cleaned = _clean_text(_fix_common_ocr_errors(raw_text))
            source = "ocr"
        if len(cleaned) < 50:
            if file_type == "pdf" and not settings.enable_ocr:
                raise EmptyTextError(
                    "This PDF appears scanned or image-only. Enable OCR with ENABLE_OCR=true and "
                    "install backend\\requirements-ocr.txt."
                )
            raise EmptyTextError(
                "The document contains too little readable text. Scanned or image-only PDFs need "
                "OCR; check the scan quality or set ENABLE_OCR=false."
            )
    return cleaned, source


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
        if len(pdf.pages) > settings.max_pdf_pages:
            raise FileTooLargeError(
                f"PDF exceeds the maximum of {settings.max_pdf_pages} pages."
            )
        return "\n".join(_extract_page_text(page) for page in pdf.pages)


@lru_cache(maxsize=1)
def _get_ocr_engine() -> Any:
    """Load the optional CPU OCR engine only when a scanned PDF needs it."""
    from rapidocr_onnxruntime import RapidOCR

    return RapidOCR()


def _ocr_pdf(file_bytes: bytes) -> str:
    """OCR a bounded number of PDF pages in memory, preserving column order where possible."""
    import numpy as np

    engine = _get_ocr_engine()
    page_texts: list[str] = []
    with pdfplumber.open(BytesIO(file_bytes)) as pdf:
        for page in pdf.pages[: settings.ocr_max_pages]:
            safe_dpi = max(
                1.0,
                min(float(settings.ocr_dpi), 2400 * 72 / max(page.width, page.height)),
            )
            image = page.to_image(resolution=safe_dpi).original
            result, _elapsed = engine(np.asarray(image))
            page_texts.append(_order_ocr_lines(result or [], page.width, page.height))
    return "\n".join(page_texts)


def _order_ocr_lines(result: list[Any], page_width: float, page_height: float) -> str:
    """Read OCR line boxes top-to-bottom, or left column then right when a gutter is clear."""
    lines: list[tuple[dict[str, float], str]] = []
    for item in result:
        if len(item) < 2 or not item[1]:
            continue
        box = item[0]
        xs = [float(point[0]) for point in box]
        ys = [float(point[1]) for point in box]
        lines.append(({
            "x0": min(xs), "x1": max(xs), "top": min(ys), "bottom": max(ys),
            "text": str(item[1]),
        }, str(item[1])))
    words = [box for box, _line in lines]
    # OCR coordinates are pixels; use the word-box dimensions rather than PDF points.
    raster_width = max((box["x1"] for box in words), default=page_width)
    raster_height = max((box["bottom"] for box in words), default=page_height)
    split = _detect_column_split(words, raster_width)
    if split is None:
        return "\n".join(text for _box, text in sorted(lines, key=lambda pair: (pair[0]["top"], pair[0]["x0"])))

    header = _detect_header_region(
        words, split, raster_width, raster_height, OCR_HEADER_SCAN_HEIGHT_RATIO
    )
    header_lines: list[tuple[dict[str, float], str]] = []
    left_lines: list[tuple[dict[str, float], str]] = []
    right_lines: list[tuple[dict[str, float], str]] = []
    header_bottom = header[0] if header else -1.0
    header_side = header[1] if header else ""
    for box, text in lines:
        if header and box["top"] <= header_bottom:
            if header_side == "full" or (header_side == "left" and box["x1"] <= split) or (header_side == "right" and box["x0"] >= split):
                header_lines.append((box, text))
                continue
        (left_lines if box["x1"] <= split else right_lines).append((box, text))
    ordered = header_lines + sorted(left_lines, key=lambda pair: pair[0]["top"]) + sorted(right_lines, key=lambda pair: pair[0]["top"])
    return "\n".join(text for _box, text in ordered)


def _fix_common_ocr_errors(text: str) -> str:
    """Apply only low-risk typography cleanup to OCR output, never word substitutions."""
    # Join OCR-inserted spaces only around email punctuation on lines containing an @ sign.
    fixed_lines: list[str] = []
    for line in text.splitlines():
        # Replace an undecodable dash only when it visibly separates date atoms.
        line = re.sub(
            r"(?<=\d)\s*\ufffd\s*(?=(?:\d{4}|present\b|current\b|till\s+date\b|to\s+date\b))",
            " - ", line, flags=re.IGNORECASE,
        )
        if "@" in line:
            line = re.sub(r"\s*@\s*", "@", line)
            line = re.sub(r"(?<=\w)\s*\.\s*(?=\w)", ".", line)
        fixed_lines.append(line)
    return "\n".join(fixed_lines)


def _detect_column_split(
    words: list[dict[str, Any]], page_width: float, page: Page | None = None,
) -> float | None:
    """Find the widest clear vertical gutter separating two word groups."""
    if len(words) < 2 or page_width <= 0:
        return None

    search_min = page_width * COLUMN_SEARCH_MIN_RATIO
    search_max = page_width * COLUMN_SEARCH_MAX_RATIO
    minimum_gap = max(MIN_GUTTER_ABSOLUTE_WIDTH, page_width * MIN_GUTTER_WIDTH_RATIO)
    word_lines = _group_word_lines(words)
    typical_spacing = _typical_word_spacing(word_lines, page_width)
    minimum_gap = max(minimum_gap, typical_spacing * GUTTER_TO_WORD_SPACE_RATIO)
    edges = {search_min, search_max}
    for word in words:
        for edge in (word["x0"], word["x1"]):
            if search_min < edge < search_max:
                edges.add(edge)

    minimum_side_words = max(1, int(len(words) * MIN_COLUMN_WORD_RATIO + 0.9999))
    maximum_crossing_words = max(
        1, int(len(words) * MAX_GUTTER_CROSSING_WORD_RATIO + 0.9999)
    )
    widest_split: float | None = None
    widest_gap = 0.0

    sorted_edges = sorted(edges)
    for gap_start, gap_end in zip(sorted_edges, sorted_edges[1:]):
        gap_width = gap_end - gap_start
        if gap_width < minimum_gap:
            continue

        split = (gap_start + gap_end) / 2
        left_words = [word for word in words if word["x1"] <= split]
        right_words = [word for word in words if word["x0"] >= split]
        left_count = len(left_words)
        right_count = len(right_words)
        crossing_count = len(words) - left_count - right_count
        eligible_line_count = 0
        clear_line_count = 0
        for line in word_lines:
            has_left = any(word["x1"] <= split for word in line)
            has_right = any(word["x0"] >= split for word in line)
            if has_left and has_right:
                eligible_line_count += 1
                if not any(word["x0"] < split < word["x1"] for word in line):
                    clear_line_count += 1
        clear_line_ratio = clear_line_count / eligible_line_count if eligible_line_count else 0.0
        if (
            left_count >= minimum_side_words
            and right_count >= minimum_side_words
            and len(_group_word_lines(left_words)) >= MIN_COLUMN_LINE_COUNT
            and len(_group_word_lines(right_words)) >= MIN_COLUMN_LINE_COUNT
            and crossing_count <= maximum_crossing_words
            and eligible_line_count >= MIN_COLUMN_LINE_COUNT
            and clear_line_ratio >= MIN_CLEAR_GUTTER_LINE_RATIO
            and gap_width > widest_gap
        ):
            widest_split = split
            widest_gap = gap_width

    if widest_split is not None and page is not None:
        if _is_dominant_table_layout(page, widest_split, words):
            return None
    return widest_split


def _group_word_lines(words: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    """Group word boxes by their top coordinate using the PDF line tolerance."""
    lines: list[list[dict[str, Any]]] = []
    line_tops: list[float] = []
    for word in sorted(words, key=lambda item: (item["top"], item["x0"])):
        matching_index = next(
            (index for index, top in enumerate(line_tops)
             if abs(top - word["top"]) <= PDF_TEXT_LINE_Y_TOLERANCE),
            None,
        )
        if matching_index is None:
            line_tops.append(word["top"])
            lines.append([word])
        else:
            lines[matching_index].append(word)
    return lines


def _typical_word_spacing(lines: list[list[dict[str, Any]]], page_width: float) -> float:
    """Estimate ordinary inter-word gaps, excluding page-scale blank regions."""
    gaps: list[float] = []
    for line in lines:
        ordered = sorted(line, key=lambda word: word["x0"])
        for left, right in zip(ordered, ordered[1:]):
            gap = right["x0"] - left["x1"]
            if 0 < gap < page_width * MIN_GUTTER_WIDTH_RATIO:
                gaps.append(gap)
    if not gaps:
        return 0.0
    return sorted(gaps)[len(gaps) // 2]


def _is_dominant_table_layout(page: Page, split: float, words: list[dict[str, Any]]) -> bool:
    """Avoid treating a page dominated by a wide, ruled table as resume columns."""
    try:
        tables = page.find_tables()
    except Exception:
        return False
    for table in tables:
        x0, _top, x1, _bottom = table.bbox
        if x0 < split < x1 and x1 - x0 >= page.width * 0.75:
            table_words = [
                word for word in words
                if x0 <= word["x0"] and word["x1"] <= x1
                and table.bbox[1] <= word["top"] <= table.bbox[3]
            ]
            if len(table_words) / max(len(words), 1) >= 0.70:
                return True
    return False


def _detect_header_region(
    words: list[dict[str, Any]], split: float, page_width: float, page_height: float,
    scan_height_ratio: float = HEADER_SCAN_HEIGHT_RATIO,
) -> tuple[float, str] | None:
    """Find a top header and the page side(s) that contain it."""
    scan_limit = page_height * scan_height_ratio
    center_tolerance = page_width * HEADER_CENTER_TOLERANCE_RATIO
    header_scan_words = [word for word in words if word["top"] <= scan_limit]
    header_scan_words = _exclude_section_heading_lines(header_scan_words, split)
    crossing_words = [
        word
        for word in header_scan_words
        if word["x0"] < split < word["x1"]
        and not _is_section_heading_word(word)
    ]
    if crossing_words:
        return max(word["bottom"] for word in crossing_words), "full"

    header_words = [
        word
        for word in header_scan_words
        if abs((word["x0"] + word["x1"]) / 2 - page_width / 2) <= center_tolerance
        and not _is_section_heading_word(word)
    ]
    if not header_words:
        return None

    sides = {
        "left" if word["x1"] <= split else "right"
        for word in header_words
    }
    # A centered single-column heading can sit near the page center; require evidence on both sides.
    if len(sides) < 2:
        return None
    header_side = "full"
    return max(word["bottom"] for word in header_words), header_side


def _exclude_section_heading_lines(words: list[dict[str, Any]], split: float) -> list[dict[str, Any]]:
    """Remove word groups that combine into a recognized heading, not a page header."""
    lines: list[list[dict[str, Any]]] = []
    for word in sorted(words, key=lambda item: (item["top"], item["x0"])):
        side = _word_column(word, split)
        line = next((items for items in lines
                     if _word_column(items[0], split) == side
                     and abs(items[0]["top"] - word["top"]) <= PDF_TEXT_LINE_Y_TOLERANCE), None)
        if line is None:
            lines.append([word])
        else:
            line.append(word)
    excluded_ids: set[int] = set()
    for line in lines:
        line_text = " ".join(str(item.get("text", "")) for item in sorted(line, key=lambda item: item["x0"]))
        from app.services.sections import _detect_heading

        heading, _body = _detect_heading(line_text)
        if heading is not None and heading != "other":
            excluded_ids.update(id(item) for item in line)
    return [word for word in words if id(word) not in excluded_ids]


def _word_column(word: dict[str, Any], split: float) -> str:
    """Classify a word box relative to the detected gutter."""
    if word["x1"] <= split:
        return "left"
    if word["x0"] >= split:
        return "right"
    return "crossing"


def _is_section_heading_word(word: dict[str, Any]) -> bool:
    """Avoid mistaking a centered section heading for a full-width document header."""
    text = str(word.get("text", ""))
    if not text:
        return False
    from app.services.sections import _detect_heading

    heading, _body = _detect_heading(text)
    return heading is not None and heading != "other"


def _extract_page_text(page: Page) -> str:
    """Extract a single-column page normally or read its detected columns in order."""
    words = page.extract_words()
    split = _detect_column_split(words, page.width, page)
    if split is None:
        return page.extract_text() or ""

    header_region = _detect_header_region(words, split, page.width, page.height)
    blocks: list[str] = []
    left_top = 0.0
    right_top = 0.0
    if header_region is not None:
        header_bottom, header_side = header_region
        if header_side == "left":
            header_x0, header_x1 = 0, split
            left_top = math.nextafter(header_bottom, math.inf)
        elif header_side == "right":
            header_x0, header_x1 = split, page.width
            right_top = math.nextafter(header_bottom, math.inf)
        else:
            header_x0, header_x1 = 0, page.width
            left_top = right_top = math.nextafter(header_bottom, math.inf)

        header_text = page.crop((header_x0, 0, header_x1, header_bottom)).extract_text()
        if header_text:
            blocks.append(header_text)

    left_text = page.crop((0, left_top, split, page.height)).extract_text()
    right_text = page.crop((split, right_top, page.width, page.height)).extract_text()
    blocks.extend(text for text in (left_text, right_text) if text)
    return "\n".join(blocks)


def _extract_docx(file_bytes: bytes) -> str:
    """Extract paragraphs and table cells in their document order."""
    with zipfile.ZipFile(BytesIO(file_bytes)) as archive:
        uncompressed_size = sum(item.file_size for item in archive.infolist())
    if uncompressed_size > settings.max_docx_uncompressed_bytes:
        raise FileTooLargeError(
            "DOCX expands beyond the configured uncompressed size limit."
        )

    document = Document(BytesIO(file_bytes))
    paragraph_count = sum(1 for item in document.element.body.iter() if isinstance(item, CT_P))
    if paragraph_count > settings.max_docx_paragraphs:
        raise FileTooLargeError(
            f"DOCX exceeds the maximum of {settings.max_docx_paragraphs} paragraphs."
        )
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
