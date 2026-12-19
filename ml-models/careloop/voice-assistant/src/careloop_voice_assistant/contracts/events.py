"""JSON-serializable event contracts emitted by Module D."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from uuid import uuid4

from pydantic import BaseModel, Field

from careloop_voice_assistant.contracts.models import (
    LanguageCode,
    Reminder,
    utc_now,
)


class ReminderEventType(str, Enum):
    """Event names emitted whenever reminders or tasks change."""

    CREATED = "reminder.created"
    UPDATED = "reminder.updated"
    COMPLETED = "reminder.completed"
    SNOOZED = "reminder.snoozed"
    DELETED = "reminder.deleted"


class ReminderEvent(BaseModel):
    """Contract payload sent to host apps (e.g. Android over LiveKit data channel)."""

    event_id: str = Field(default_factory=lambda: str(uuid4()))
    event_type: ReminderEventType
    timestamp: datetime = Field(default_factory=utc_now)
    language: LanguageCode = LanguageCode.ENGLISH_IN
    reminder: Reminder
    metadata: dict[str, str] = Field(default_factory=dict)

    def to_json_payload(self) -> str:
        """Serialize as compact UTF-8 JSON string preserving Devanagari text."""
        return self.model_dump_json()
