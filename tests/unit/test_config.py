"""Tests for settings-derived Gemini fallback gating."""

from src.core.config import Settings


def test_gemini_fallback_unavailable_without_api_key() -> None:
    settings = Settings(gemini_api_key="", enable_gemini_fallback=True)
    assert settings.gemini_fallback_available is False


def test_gemini_fallback_unavailable_when_disabled_even_with_key() -> None:
    settings = Settings(gemini_api_key="fake-key", enable_gemini_fallback=False)
    assert settings.gemini_fallback_available is False


def test_gemini_fallback_available_when_enabled_with_key() -> None:
    settings = Settings(gemini_api_key="fake-key", enable_gemini_fallback=True)
    assert settings.gemini_fallback_available is True
