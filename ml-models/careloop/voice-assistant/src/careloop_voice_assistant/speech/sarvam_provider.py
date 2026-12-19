"""Sarvam AI STT and TTS adapter factory with graceful error handling."""

from __future__ import annotations

import logging
from typing import Any

from careloop_voice_assistant.config import Settings
from careloop_voice_assistant.contracts.models import LanguageCode
from careloop_voice_assistant.languages import SUPPORTED_LANGUAGES, resolve_language

logger = logging.getLogger(__name__)


class SpeechProviderError(RuntimeError):
    """Raised when an external speech provider (Sarvam AI STT/TTS) fails."""

    def __init__(self, message: str, *, fallback_text: str) -> None:
        super().__init__(message)
        self.fallback_text = fallback_text


def get_fallback_reply(language: str | LanguageCode | None = None) -> str:
    """Return a localized elder-friendly fallback message for speech/API failures."""
    try:
        lang = resolve_language(language)
    except ValueError:
        lang = LanguageCode.ENGLISH_IN
    return SUPPORTED_LANGUAGES[lang].error_fallback


def create_sarvam_stt(settings: Settings, language: LanguageCode | None = None) -> Any:
    """Create a LiveKit-compatible Sarvam AI speech-to-text instance."""
    api_key = settings.require_sarvam_api_key()
    try:
        from livekit.plugins import sarvam  # type: ignore[import-not-found]
    except ImportError as exc:
        raise ImportError(
            "Sarvam plugin is not installed. Install with: "
            "pip install -e './voice-assistant[livekit]'"
        ) from exc

    lang_code = (language or resolve_language(settings.default_language)).value
    try:
        return sarvam.STT(
            language=lang_code,
            model=settings.sarvam_stt_model,
            api_key=api_key,
        )
    except Exception as exc:
        logger.exception("Failed to initialize Sarvam STT (%s)", lang_code)
        raise SpeechProviderError(
            f"Sarvam STT initialization failed: {exc}",
            fallback_text=get_fallback_reply(lang_code),
        ) from exc


def create_sarvam_tts(settings: Settings, language: LanguageCode | None = None) -> Any:
    """Create a LiveKit-compatible Sarvam AI text-to-speech instance."""
    api_key = settings.require_sarvam_api_key()
    try:
        from livekit.plugins import sarvam  # type: ignore[import-not-found]
    except ImportError as exc:
        raise ImportError(
            "Sarvam plugin is not installed. Install with: "
            "pip install -e './voice-assistant[livekit]'"
        ) from exc

    lang_code = (language or resolve_language(settings.default_language)).value
    try:
        return sarvam.TTS(
            target_language_code=lang_code,
            model=settings.sarvam_tts_model,
            speaker=settings.sarvam_tts_speaker,
            api_key=api_key,
        )
    except Exception as exc:
        logger.exception("Failed to initialize Sarvam TTS (%s)", lang_code)
        raise SpeechProviderError(
            f"Sarvam TTS initialization failed: {exc}",
            fallback_text=get_fallback_reply(lang_code),
        ) from exc
