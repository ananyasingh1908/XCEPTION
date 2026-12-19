"""Public domain models and integration contracts for Module D."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from uuid import uuid4

from pydantic import BaseModel, Field


class LanguageCode(str, Enum):
    """Supported BCP-47 Indian language codes."""

    ENGLISH_IN = "en-IN"
    HINDI_IN = "hi-IN"
    MARATHI_IN = "mr-IN"


class RecurrenceRule(str, Enum):
    """Simple recurrence options suitable for elder daily routines."""

    NONE = "none"
    DAILY = "daily"
    WEEKDAYS = "weekdays"
    WEEKLY = "weekly"


class ReminderStatus(str, Enum):
    """Lifecycle states of a reminder or daily task."""

    PENDING = "pending"
    COMPLETED = "completed"
    SNOOZED = "snoozed"
    CANCELLED = "cancelled"


class AssistantState(str, Enum):
    """Voice assistant session state emitted to host applications."""

    IDLE = "idle"
    LISTENING = "listening"
    THINKING = "thinking"
    SPEAKING = "speaking"
    ERROR = "error"


def utc_now() -> datetime:
    """Return current timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


class Reminder(BaseModel):
    """Serializable reminder / daily task record."""

    id: str = Field(default_factory=lambda: str(uuid4()))
    title: str = Field(..., min_length=1, max_length=200)
    due_time: datetime
    recurrence: RecurrenceRule = RecurrenceRule.NONE
    status: ReminderStatus = ReminderStatus.PENDING
    language: LanguageCode = LanguageCode.ENGLISH_IN
    notes: str | None = Field(default=None, max_length=500)
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class DailySummary(BaseModel):
    """Structured snapshot of an elder's daily tasks and reminders."""

    generated_at: datetime = Field(default_factory=utc_now)
    language: LanguageCode = LanguageCode.ENGLISH_IN
    pending_count: int
    snoozed_count: int
    completed_count: int
    upcoming: list[Reminder] = Field(default_factory=list)
