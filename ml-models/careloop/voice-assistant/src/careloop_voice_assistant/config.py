"""Typed environment configuration for Module D (Voice Assistant)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings loaded from environment variables or a local ``.env`` file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
        populate_by_name=True,
    )

    # General
    log_level: str = Field(default="INFO", validation_alias="CARELOOP_VA_LOG_LEVEL")
    default_language: str = Field(
        default="en-IN",
        validation_alias="CARELOOP_VA_DEFAULT_LANGUAGE",
    )
    timezone: str = Field(default="Asia/Kolkata", validation_alias="CARELOOP_VA_TIMEZONE")
    db_path: Path = Field(
        default=Path("./data/careloop_reminders.db"),
        validation_alias="CARELOOP_VA_DB_PATH",
    )

    # LiveKit
    livekit_url: str | None = Field(default=None, validation_alias="LIVEKIT_URL")
    livekit_api_key: str | None = Field(default=None, validation_alias="LIVEKIT_API_KEY")
    livekit_api_secret: str | None = Field(default=None, validation_alias="LIVEKIT_API_SECRET")

    # Sarvam AI
    sarvam_api_key: str | None = Field(default=None, validation_alias="SARVAM_API_KEY")
    sarvam_stt_model: str = Field(
        default="saarika:v2.5",
        validation_alias="CARELOOP_VA_SARVAM_STT_MODEL",
    )
    sarvam_tts_model: str = Field(
        default="bulbul:v2",
        validation_alias="CARELOOP_VA_SARVAM_TTS_MODEL",
    )
    sarvam_tts_speaker: str = Field(
        default="anushka",
        validation_alias="CARELOOP_VA_SARVAM_TTS_SPEAKER",
    )

    # Tool-calling LLM (OpenAI-compatible)
    llm_api_key: str | None = Field(default=None, validation_alias="LLM_API_KEY")
    llm_base_url: str = Field(
        default="https://api.openai.com/v1",
        validation_alias="LLM_BASE_URL",
    )
    llm_model: str = Field(default="gpt-4o-mini", validation_alias="LLM_MODEL")
    llm_temperature: float = Field(
        default=0.2,
        ge=0.0,
        le=2.0,
        validation_alias="LLM_TEMPERATURE",
    )

    def require_livekit_credentials(self) -> tuple[str, str, str]:
        """Return ``(url, api_key, api_secret)`` or raise a clear configuration error."""
        missing = [
            name
            for name, value in (
                ("LIVEKIT_URL", self.livekit_url),
                ("LIVEKIT_API_KEY", self.livekit_api_key),
                ("LIVEKIT_API_SECRET", self.livekit_api_secret),
            )
            if not value
        ]
        if missing:
            raise ValueError(
                f"Missing required LiveKit environment variables: {', '.join(missing)}. "
                "Copy .env.example to .env and populate them."
            )
        return str(self.livekit_url), str(self.livekit_api_key), str(self.livekit_api_secret)

    def require_sarvam_api_key(self) -> str:
        """Return ``SARVAM_API_KEY`` or raise a clear configuration error."""
        if not self.sarvam_api_key:
            raise ValueError(
                "Missing required environment variable: SARVAM_API_KEY. "
                "Copy .env.example to .env and set your Sarvam AI API key."
            )
        return self.sarvam_api_key

    def require_llm_api_key(self) -> str:
        """Return ``LLM_API_KEY`` or raise a clear configuration error."""
        if not self.llm_api_key:
            raise ValueError(
                "Missing required environment variable: LLM_API_KEY. "
                "Copy .env.example to .env and set your LLM provider API key."
            )
        return self.llm_api_key


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached process-wide settings instance."""
    return Settings()
