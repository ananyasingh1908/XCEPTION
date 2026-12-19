"""Public wake-word-ready integration interface for host mobile applications (e.g. Android).

Design note:
    A Python desktop wake-word listener is NOT suitable for Android background execution.
    The host mobile application performs low-power local wake-word detection on-device and
    then invokes :meth:`CareLoopVoiceAssistantHost.activate_session` with a
    :class:`WakeWordActivationRequest` payload (or connects to the LiveKit room).
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field

from careloop_voice_assistant.contracts.events import ReminderEvent
from careloop_voice_assistant.contracts.models import (
    AssistantState,
    LanguageCode,
    utc_now,
)
from careloop_voice_assistant.conversation.session import (
    ConversationEngine,
    ConversationResponse,
    SessionContext,
)
from careloop_voice_assistant.languages import SUPPORTED_LANGUAGES, resolve_language
from careloop_voice_assistant.tasks.repository import TaskRepository
from careloop_voice_assistant.tasks.service import EventListener, TaskService
from careloop_voice_assistant.tasks.sqlite_repo import SqliteTaskRepository

logger = logging.getLogger(__name__)


class WakeWordActivationRequest(BaseModel):
    """Payload sent by the Android host app after local wake-word detection."""

    session_id: str = Field(default_factory=lambda: str(uuid4()))
    wake_word: str = Field(default="hey careloop")
    detected_at: datetime = Field(default_factory=utc_now)
    preferred_language: LanguageCode = LanguageCode.ENGLISH_IN
    room_name: str | None = None
    initial_utterance: str | None = None


class HostSessionResponse(BaseModel):
    """JSON-serializable response returned to the host application."""

    session_id: str
    state: AssistantState
    language: LanguageCode
    reply_text: str
    needs_clarification: bool = False
    intent: str = "greeting"
    referenced_reminder_id: str | None = None
    data: dict[str, Any] = Field(default_factory=dict)


class CareLoopVoiceAssistantHost:
    """Clean, framework-agnostic entry point for integrating Module D into a host app."""

    def __init__(
        self,
        *,
        repository: TaskRepository | None = None,
        db_path: str = "./data/careloop_reminders.db",
        default_language: LanguageCode = LanguageCode.ENGLISH_IN,
        timezone_name: str = "Asia/Kolkata",
        event_listener: EventListener | None = None,
    ) -> None:
        self._repo = repository or SqliteTaskRepository(db_path)
        self._emitted_events: list[ReminderEvent] = []

        def _fanout(event: ReminderEvent) -> None:
            self._emitted_events.append(event)
            if event_listener is not None:
                event_listener(event)

        self.task_service = TaskService(
            self._repo,
            event_listener=_fanout,
            default_language=default_language,
            timezone_name=timezone_name,
        )
        self.conversation = ConversationEngine(
            self.task_service,
            default_language=default_language,
        )
        self._sessions: dict[str, SessionContext] = {}

    def activate_session(self, request: WakeWordActivationRequest) -> HostSessionResponse:
        """Start a new assistant session after host-app wake-word detection."""
        lang = resolve_language(request.preferred_language)
        session = self.conversation.new_session(request.session_id, language=lang)
        self._sessions[request.session_id] = session
        logger.info(
            "Activated voice session %s via wake word '%s' (lang=%s)",
            request.session_id,
            request.wake_word,
            lang.value,
        )

        if request.initial_utterance:
            return self.send_utterance(request.session_id, request.initial_utterance)

        return HostSessionResponse(
            session_id=request.session_id,
            state=AssistantState.LISTENING,
            language=lang,
            reply_text=SUPPORTED_LANGUAGES[lang].greeting,
            intent="greeting",
        )

    def send_utterance(
        self,
        session_id: str,
        text: str,
        *,
        reference_dt: datetime | None = None,
    ) -> HostSessionResponse:
        """Handle a transcribed utterance within an active session (mock/offline engine)."""
        session = self._sessions.get(session_id)
        if session is None:
            session = self.conversation.new_session(session_id)
            self._sessions[session_id] = session

        conv: ConversationResponse = self.conversation.handle_message(
            text,
            session,
            reference_dt=reference_dt,
        )
        return HostSessionResponse(
            session_id=session_id,
            state=AssistantState.LISTENING if conv.needs_clarification else AssistantState.SPEAKING,
            language=conv.language,
            reply_text=conv.text,
            needs_clarification=conv.needs_clarification,
            intent=conv.intent.value,
            referenced_reminder_id=conv.referenced_reminder_id,
            data=conv.data,
        )

    def end_session(self, session_id: str) -> None:
        """Clean up session context when the host app returns to idle/wake-word listening."""
        self._sessions.pop(session_id, None)
        logger.info("Ended voice session %s", session_id)

    def drain_events(self) -> list[ReminderEvent]:
        """Return and clear accumulated :class:`ReminderEvent` records."""
        events = list(self._emitted_events)
        self._emitted_events.clear()
        return events
