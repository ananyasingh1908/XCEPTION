"""Speech provider adapters (Sarvam AI STT/TTS)."""

from careloop_voice_assistant.speech.sarvam_provider import (
    SpeechProviderError,
    create_sarvam_stt,
    create_sarvam_tts,
    get_fallback_reply,
)

__all__ = [
    "SpeechProviderError",
    "create_sarvam_stt",
    "create_sarvam_tts",
    "get_fallback_reply",
]
