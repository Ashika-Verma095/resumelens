"""Environment-backed application settings."""

from dataclasses import dataclass
import os


@dataclass(frozen=True)
class Settings:
    """Settings used by the API and parser."""

    max_file_size_mb: int
    allowed_origins: tuple[str, ...]

    @property
    def max_file_size_bytes(self) -> int:
        """Maximum upload size expressed in bytes."""
        return self.max_file_size_mb * 1024 * 1024


def load_settings() -> Settings:
    """Load settings from environment variables with documented defaults."""
    max_size = int(os.getenv("MAX_FILE_SIZE_MB", "5"))
    origin_value = os.getenv("ALLOWED_ORIGINS", "http://localhost:5173")
    origins = tuple(origin.strip() for origin in origin_value.split(",") if origin.strip())
    return Settings(max_file_size_mb=max_size, allowed_origins=origins)


settings = load_settings()
