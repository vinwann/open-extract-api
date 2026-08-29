"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration for the extraction service."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = "development"
    host: str = "127.0.0.1"
    port: int = 8000

    run_data_dir: Path = Path(".data/runs")

    doc_native_quality_threshold: float = 0.85
    ocr_quality_threshold: float = 0.80

    enable_ocr_fallback: bool = True
    enable_gemini_fallback: bool = True

    gemini_api_key: str = ""
    gemini_model: str = ""

    unlimited_ocr_model: str = ""
    unlimited_ocr_max_tokens: int = 8192

    page_render_scale: float = 2.0
    max_pdf_pages: int = 200
    max_upload_size_mb: int = 100

    log_level: str = "INFO"

    @property
    def gemini_fallback_available(self) -> bool:
        """Return whether Gemini fallback can run given the current configuration."""
        return self.enable_gemini_fallback and bool(self.gemini_api_key)


@lru_cache
def get_settings() -> Settings:
    """Return the cached application settings singleton."""
    return Settings()
