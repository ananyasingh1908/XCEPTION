"""LiveKit Agents worker demo for Module D (requires LiveKit + Sarvam + LLM env vars)."""

from __future__ import annotations

from careloop_voice_assistant.agent.assistant import run_livekit_job
from careloop_voice_assistant.config import get_settings
from careloop_voice_assistant.logging_config import configure_logging


def main() -> None:
    """Launch the LiveKit Agents CLI runner for Module D."""
    settings = get_settings()
    configure_logging(settings.log_level)
    settings.require_livekit_credentials()
    settings.require_sarvam_api_key()
    settings.require_llm_api_key()

    try:
        from livekit.agents import WorkerOptions, cli  # type: ignore[import-not-found]
    except ImportError as exc:
        raise ImportError(
            "LiveKit Agents dependencies are not installed. Install with: "
            "pip install -e './voice-assistant[livekit]'"
        ) from exc

    cli.run_app(WorkerOptions(entrypoint_fnc=run_livekit_job))


if __name__ == "__main__":
    main()
