"""Environment-backed settings with fail-fast validation."""

from dataclasses import dataclass
import os
from dotenv import load_dotenv

load_dotenv()

def _bounded_int(name: str, default: int, minimum: int, maximum: int) -> int:
    """Load an integer setting and reject invalid or unreasonable values."""
    raw = os.getenv(name, str(default))
    try:
        value = int(raw)
    except ValueError as error:
        raise ValueError(f"{name} must be an integer between {minimum} and {maximum}.") from error
    if not minimum <= value <= maximum:
        raise ValueError(f"{name} must be an integer between {minimum} and {maximum}.")
    return value


def _bounded_float(name: str, default: float, minimum: float, maximum: float) -> float:
    """Load a finite float setting and reject invalid or unreasonable values."""
    raw = os.getenv(name, str(default))
    try:
        value = float(raw)
    except ValueError as error:
        raise ValueError(f"{name} must be between {minimum} and {maximum} seconds.") from error
    if not minimum <= value <= maximum:
        raise ValueError(f"{name} must be between {minimum} and {maximum} seconds.")
    return value


def _boolean(name: str, default: bool) -> bool:
    """Parse a boolean environment variable strictly."""
    raw = os.getenv(name, str(default)).strip().casefold()
    if raw in {"1", "true", "yes", "on"}:
        return True
    if raw in {"0", "false", "no", "off"}:
        return False
    raise ValueError(f"{name} must be one of true, false, 1, or 0.")


@dataclass(frozen=True)
class Settings:
    """Settings used by request handling, parser safety, and optional services."""

    max_file_size_mb: int
    allowed_origins: tuple[str, ...]
    enable_ocr: bool
    ocr_max_pages: int
    ocr_dpi: int
    gemini_api_key: str
    gemini_model: str
    enable_llm: bool
    llm_timeout_seconds: float
    rate_limit_per_minute: int
    rate_limit_per_day: int
    org_rate_limit_per_minute: int
    org_rate_limit_per_day: int
    trusted_proxy_count: int
    max_concurrent_analyses: int
    analyze_timeout_seconds: float
    max_pdf_pages: int
    max_docx_uncompressed_mb: int
    max_docx_paragraphs: int
    enable_docs: bool

    @property
    def max_file_size_bytes(self) -> int:
        """Maximum compressed upload size expressed in bytes."""
        return self.max_file_size_mb * 1024 * 1024

    @property
    def max_docx_uncompressed_bytes(self) -> int:
        """Maximum DOCX ZIP expansion expressed in bytes."""
        return self.max_docx_uncompressed_mb * 1024 * 1024


def load_settings() -> Settings:
    """Load all settings from the environment, rejecting invalid values early."""
    origin_value = os.getenv(
        "ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    )
    origins = tuple(origin.strip() for origin in origin_value.split(",") if origin.strip())
    if not origins or "*" in origins:
        raise ValueError("ALLOWED_ORIGINS must contain one or more explicit origins; wildcards are not allowed.")

    rate_minute = _bounded_int("RATE_LIMIT_PER_MINUTE", 10, 1, 10_000)
    rate_day = _bounded_int("RATE_LIMIT_PER_DAY", 100, 1, 100_000)
    if rate_day < rate_minute:
        raise ValueError("RATE_LIMIT_PER_DAY must be greater than or equal to RATE_LIMIT_PER_MINUTE.")
    org_rate_minute = _bounded_int("ORG_RATE_LIMIT_PER_MINUTE", 60, 1, 10_000)
    org_rate_day = _bounded_int("ORG_RATE_LIMIT_PER_DAY", 500, 1, 100_000)
    if org_rate_day < org_rate_minute:
        raise ValueError("ORG_RATE_LIMIT_PER_DAY must be greater than or equal to ORG_RATE_LIMIT_PER_MINUTE.")

    return Settings(
        max_file_size_mb=_bounded_int("MAX_FILE_SIZE_MB", 5, 1, 50),
        allowed_origins=origins,
        enable_ocr=_boolean("ENABLE_OCR", True),
        ocr_max_pages=_bounded_int("OCR_MAX_PAGES", 3, 1, 10),
        ocr_dpi=_bounded_int("OCR_DPI", 200, 72, 600),
        gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip(),
        enable_llm=_boolean("ENABLE_LLM", True),
        llm_timeout_seconds=_bounded_float("LLM_TIMEOUT_SECONDS", 10.0, 0.1, 30.0),
        rate_limit_per_minute=rate_minute,
        rate_limit_per_day=rate_day,
        org_rate_limit_per_minute=org_rate_minute,
        org_rate_limit_per_day=org_rate_day,
        trusted_proxy_count=_bounded_int("TRUSTED_PROXY_COUNT", 0, 0, 10),
        max_concurrent_analyses=_bounded_int("MAX_CONCURRENT_ANALYSES", 2, 1, 32),
        analyze_timeout_seconds=_bounded_float("ANALYZE_TIMEOUT_SECONDS", 60.0, 1.0, 600.0),
        max_pdf_pages=_bounded_int("MAX_PDF_PAGES", 10, 1, 100),
        max_docx_uncompressed_mb=_bounded_int("MAX_DOCX_UNCOMPRESSED_MB", 50, 1, 200),
        max_docx_paragraphs=_bounded_int("MAX_DOCX_PARAGRAPHS", 10_000, 100, 100_000),
        enable_docs=_boolean("ENABLE_DOCS", True),
    )


settings = load_settings()
