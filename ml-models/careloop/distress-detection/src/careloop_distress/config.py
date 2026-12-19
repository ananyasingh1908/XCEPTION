"""Typed environment configuration for CareLoop Distress Detection."""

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

    log_level: str = Field(default="INFO", validation_alias="CARELOOP_DD_LOG_LEVEL")

    # Model paths
    model_path: Path = Field(
        default=Path("./models/yamnet.tflite"),
        validation_alias="CARELOOP_DD_MODEL_PATH",
    )
    class_map_path: Path = Field(
        default=Path("./models/yamnet_class_map.csv"),
        validation_alias="CARELOOP_DD_CLASS_MAP_PATH",
    )

    # Audio framing (YAMNet expects 16 kHz mono, 0.975s ≈ 15600 samples)
    sample_rate: int = Field(default=16000, ge=8000, le=48000, validation_alias="CARELOOP_DD_SAMPLE_RATE")
    window_samples: int = Field(default=15600, ge=1600, validation_alias="CARELOOP_DD_WINDOW_SAMPLES")
    hop_samples: int = Field(default=7800, ge=800, validation_alias="CARELOOP_DD_HOP_SAMPLES")

    # Decision engine thresholds & false-positive filters
    rms_threshold: float = Field(default=0.015, ge=0.0, le=1.0, validation_alias="CARELOOP_DD_RMS_THRESHOLD")
    score_threshold: float = Field(default=0.45, ge=0.0, le=1.0, validation_alias="CARELOOP_DD_SCORE_THRESHOLD")
    immediate_escalation_threshold: float = Field(
        default=0.88,
        ge=0.0,
        le=1.0,
        validation_alias="CARELOOP_DD_IMMEDIATE_ESCALATION_THRESHOLD",
    )
    window_size: int = Field(default=4, ge=1, le=30, validation_alias="CARELOOP_DD_WINDOW_SIZE")
    required_hits: int = Field(default=2, ge=1, le=30, validation_alias="CARELOOP_DD_REQUIRED_HITS")
    cooldown_seconds: float = Field(default=30.0, ge=0.0, validation_alias="CARELOOP_DD_COOLDOWN_SECONDS")
    confirmation_timeout_seconds: float = Field(
        default=8.0,
        ge=1.0,
        validation_alias="CARELOOP_DD_CONFIRMATION_TIMEOUT_SECONDS",
    )
    monitoring_enabled: bool = Field(
        default=True,
        validation_alias="CARELOOP_DD_MONITORING_ENABLED",
    )
    suppressor_penalty: float = Field(
        default=0.35,
        ge=0.0,
        le=1.0,
        validation_alias="CARELOOP_DD_SUPPRESSOR_PENALTY",
    )

    # Optional webhook escalation handler
    webhook_url: str | None = Field(default=None, validation_alias="CARELOOP_DD_WEBHOOK_URL")
    webhook_timeout_seconds: float = Field(
        default=5.0,
        ge=1.0,
        le=30.0,
        validation_alias="CARELOOP_DD_WEBHOOK_TIMEOUT_SECONDS",
    )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached process-wide settings instance."""
    return Settings()
