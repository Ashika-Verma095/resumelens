"""Environment-backed application settings."""

from dataclasses import dataclass
import os


@dataclass(frozen=True)
class Settings:
    """Settings used by the API and parser."""

    max_file_size_mb: int
    allowed_origins: tuple[str, ...]
    enable_ocr: bool
    ocr_max_pages: int
    ocr_dpi: int
    gemini_api_key: str
    gemini_model: str
    enable_llm: bool
    llm_timeout_seconds: float

    @property
    def max_file_size_bytes(self) -> int:
        """Maximum upload size expressed in bytes."""
        return self.max_file_size_mb * 1024 * 1024


def load_settings() -> Settings:
    """Load settings from environment variables with documented defaults."""
    max_size = int(os.getenv("MAX_FILE_SIZE_MB", "5"))
    origin_value = os.getenv("ALLOWED_ORIGINS", "http://localhost:5173")
    origins = tuple(origin.strip() for origin in origin_value.split(",") if origin.strip())
    enable_ocr = os.getenv("ENABLE_OCR", "true").strip().casefold() in {"1", "true", "yes", "on"}
    ocr_max_pages = max(1, int(os.getenv("OCR_MAX_PAGES", "3")))
    ocr_dpi = max(72, int(os.getenv("OCR_DPI", "200")))
    enable_llm = os.getenv("ENABLE_LLM", "true").strip().casefold() in {"1", "true", "yes", "on"}
    llm_timeout = max(0.1, float(os.getenv("LLM_TIMEOUT_SECONDS", "10")))
    return Settings(
        max_file_size_mb=max_size,
        allowed_origins=origins,
        enable_ocr=enable_ocr,
        ocr_max_pages=ocr_max_pages,
        ocr_dpi=ocr_dpi,
        gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip(),
        enable_llm=enable_llm,
        llm_timeout_seconds=llm_timeout,
    )


settings = load_settings()
