"""Tests for Module D configuration and credential guards."""

import pytest

from careloop_voice_assistant.config import Settings


def test_default_settings_load() -> None:
    cfg = Settings(_env_file=None)
    assert cfg.default_language == "en-IN"
    assert cfg.timezone == "Asia/Kolkata"
    assert cfg.llm_model == "gpt-4o-mini"


def test_missing_credentials_raise_clear_errors() -> None:
    cfg = Settings(_env_file=None)
    with pytest.raises(ValueError, match="LIVEKIT_URL"):
        cfg.require_livekit_credentials()
    with pytest.raises(ValueError, match="SARVAM_API_KEY"):
        cfg.require_sarvam_api_key()
    with pytest.raises(ValueError, match="LLM_API_KEY"):
        cfg.require_llm_api_key()
