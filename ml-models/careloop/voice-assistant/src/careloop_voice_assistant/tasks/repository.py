"""Abstract storage interface for reminders and daily tasks."""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime

from careloop_voice_assistant.contracts.models import Reminder, ReminderStatus


class TaskRepository(ABC):
    """Repository interface so host apps can swap SQLite for a remote API or database."""

    @abstractmethod
    def create(self, reminder: Reminder) -> Reminder:
        """Persist a new reminder and return it."""

    @abstractmethod
    def get(self, reminder_id: str) -> Reminder | None:
        """Return a reminder by ID, or ``None`` if not found."""

    @abstractmethod
    def list(
        self,
        *,
        status: ReminderStatus | None = None,
        due_before: datetime | None = None,
        due_after: datetime | None = None,
    ) -> list[Reminder]:
        """List reminders matching optional filters, ordered by ``due_time`` ascending."""

    @abstractmethod
    def update(self, reminder: Reminder) -> Reminder:
        """Persist changes to an existing reminder."""

    @abstractmethod
    def delete(self, reminder_id: str) -> bool:
        """Delete a reminder by ID. Returns ``True`` if a record was removed."""
