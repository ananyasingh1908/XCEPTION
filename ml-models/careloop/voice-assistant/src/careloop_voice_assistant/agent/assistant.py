"""LiveKit Agents entrypoint for CareLoop Module D (Voice Assistant)."""

from __future__ import annotations

import logging
from typing import Any

from careloop_voice_assistant.config import Settings, get_settings
from careloop_voice_assistant.contracts.events import ReminderEvent
from careloop_voice_assistant.languages import (
    SUPPORTED_LANGUAGES,
    build_system_instructions,
    resolve_language,
)
from careloop_voice_assistant.llm.provider import create_llm
from careloop_voice_assistant.speech.sarvam_provider import create_sarvam_stt, create_sarvam_tts
from careloop_voice_assistant.tasks.sqlite_repo import SqliteTaskRepository
from careloop_voice_assistant.tasks.service import TaskService
from careloop_voice_assistant.tasks.tools import build_livekit_tools

logger = logging.getLogger(__name__)


def build_agent_session_components(
    settings: Settings | None = None,
    *,
    event_listener: Any | None = None,
) -> dict[str, Any]:
    """Assemble LiveKit Agent components with explicit dependency checks.

    Returns a dictionary containing ``agent``, ``session``, and ``task_service``.
    """
    cfg = settings or get_settings()
    cfg.require_livekit_credentials()
    default_lang = resolve_language(cfg.default_language)

    try:
        from livekit.agents import Agent, AgentSession  # type: ignore[import-not-found]
        from livekit.plugins import silero  # type: ignore[import-not-found]
    except ImportError as exc:
        raise ImportError(
            "LiveKit Agents dependencies are not installed. Install with: "
            "pip install -e './voice-assistant[livekit]'"
        ) from exc

    repository = SqliteTaskRepository(cfg.db_path)
    task_service = TaskService(
        repository,
        event_listener=event_listener,
        default_language=default_lang,
    )
    tools = build_livekit_tools(task_service)
    instructions = build_system_instructions(default_lang, timezone=cfg.timezone)

    agent = Agent(instructions=instructions, tools=tools)
    session = AgentSession(
        vad=silero.VAD.load(),
        stt=create_sarvam_stt(cfg, default_lang),
        llm=create_llm(cfg),
        tts=create_sarvam_tts(cfg, default_lang),
    )
    return {
        "agent": agent,
        "session": session,
        "task_service": task_service,
        "greeting": SUPPORTED_LANGUAGES[default_lang].greeting,
    }


async def run_livekit_job(ctx: Any) -> None:
    """LiveKit worker job handler bridging room events to ``ReminderEvent`` payloads."""
    settings = get_settings()
    await ctx.connect()

    def publish_event(event: ReminderEvent) -> None:
        logger.info("Emitting reminder event %s (%s)", event.event_type.value, event.reminder.id)
        try:
            import asyncio

            payload = event.to_json_payload().encode("utf-8")
            asyncio.create_task(
                ctx.room.local_participant.publish_data(payload, topic="careloop.reminders")
            )
        except Exception:
            logger.exception("Failed to publish reminder event to LiveKit data channel")

    components = build_agent_session_components(settings, event_listener=publish_event)
    session = components["session"]
    await session.start(room=ctx.room, agent=components["agent"])
    await session.generate_reply(instructions=f"Greet the user warmly: {components['greeting']}")
