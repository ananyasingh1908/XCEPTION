"""Language configuration and elder-friendly prompts for en-IN, hi-IN, and mr-IN."""

from __future__ import annotations

from dataclasses import dataclass

from careloop_voice_assistant.contracts.models import LanguageCode


@dataclass(frozen=True)
class LanguageConfig:
    """Metadata and default greeting for each supported language."""

    code: LanguageCode
    name: str
    native_name: str
    greeting: str
    error_fallback: str


SUPPORTED_LANGUAGES: dict[LanguageCode, LanguageConfig] = {
    LanguageCode.ENGLISH_IN: LanguageConfig(
        code=LanguageCode.ENGLISH_IN,
        name="English (India)",
        native_name="English",
        greeting=(
            "Namaste! I am your CareLoop assistant. "
            "I can help you with reminders and daily tasks. How can I help you today?"
        ),
        error_fallback="Sorry, I could not complete that right now. Please try again in a moment.",
    ),
    LanguageCode.HINDI_IN: LanguageConfig(
        code=LanguageCode.HINDI_IN,
        name="Hindi",
        native_name="हिन्दी",
        greeting=(
            "नमस्ते! मैं आपका केयरलूप सहायक हूँ। "
            "मैं आपकी दवाई, काम और रिमाइंडर में मदद कर सकता हूँ। बताइए, मैं क्या मदद करूँ?"
        ),
        error_fallback="माफ़ कीजिए, अभी मैं यह पूरा नहीं कर सका। कृपया थोड़ी देर में फिर से कोशिश करें।",
    ),
    LanguageCode.MARATHI_IN: LanguageConfig(
        code=LanguageCode.MARATHI_IN,
        name="Marathi",
        native_name="मराठी",
        greeting=(
            "नमस्कार! मी तुमचा केअर लूप सहाय्यक आहे. "
            "मी तुमच्या औषधांच्या आणि दैनंदिन कामांच्या स्मरणपत्रांमध्ये मदत करू शकतो. मी काय मदत करू?"
        ),
        error_fallback="माफ करा, आत्ता मला हे पूर्ण करता आले नाही. कृपया थोड्या वेळाने पुन्हा प्रयत्न करा.",
    ),
}


def resolve_language(value: str | LanguageCode | None) -> LanguageCode:
    """Normalize a string or enum into a supported :class:`LanguageCode`."""
    if isinstance(value, LanguageCode):
        return value
    if not value:
        return LanguageCode.ENGLISH_IN
    normalized = value.strip().lower()
    aliases: dict[str, LanguageCode] = {
        "en": LanguageCode.ENGLISH_IN,
        "en-in": LanguageCode.ENGLISH_IN,
        "english": LanguageCode.ENGLISH_IN,
        "hi": LanguageCode.HINDI_IN,
        "hi-in": LanguageCode.HINDI_IN,
        "hindi": LanguageCode.HINDI_IN,
        "mr": LanguageCode.MARATHI_IN,
        "mr-in": LanguageCode.MARATHI_IN,
        "marathi": LanguageCode.MARATHI_IN,
    }
    if normalized in aliases:
        return aliases[normalized]
    raise ValueError(
        f"Unsupported language '{value}'. Supported values: en-IN, hi-IN, mr-IN."
    )


def build_system_instructions(default_language: LanguageCode, timezone: str = "Asia/Kolkata") -> str:
    """Create concise, elder-friendly system instructions for the tool-calling LLM."""
    lang_cfg = SUPPORTED_LANGUAGES[default_language]
    return (
        "You are CareLoop Module D, a warm, patient, and respectful voice assistant "
        "designed to help older adults manage daily tasks and reminders.\n"
        f"- Default language: {lang_cfg.name} ({lang_cfg.code.value}). "
        "Always reply in the same language the user speaks (English, Hindi, or Marathi).\n"
        f"- Local timezone: {timezone}. Use ISO-8601 timestamps when calling reminder tools.\n"
        "- Keep replies short, calm, clear, and easy to follow — avoid technical jargon.\n"
        "- Always use the provided tools to create, list, complete, snooze, or delete reminders. "
        "Never claim a reminder is saved unless the tool succeeded.\n"
        "- Ask for brief verbal confirmation before deleting a reminder.\n"
        "- You do not give medical diagnoses or emergency dispatch guarantees; "
        "for urgent distress or pain, advise the user to contact a caregiver or emergency services."
    )
