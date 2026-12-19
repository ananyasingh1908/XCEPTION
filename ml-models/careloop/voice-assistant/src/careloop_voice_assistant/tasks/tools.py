"""Framework-agnostic tool wrappers and LiveKit Agents tool bindings."""

from __future__ import annotations

import json
import logging
from typing import Any

from careloop_voice_assistant.tasks.service import ClarificationRequiredError, TaskService

logger = logging.getLogger(__name__)


class ReminderToolAdapter:
    """Plain Python callable adapter over :class:`TaskService` returning JSON strings.

    Zero LiveKit dependency — reusable with any agent framework or unit test suite.
    """

    def __init__(self, task_service: TaskService) -> None:
        self._service = task_service

    def create_reminder(
        self,
        title: str,
        due_time_iso: str,
        recurrence: str = "none",
        language: str = "en-IN",
        notes: str | None = None,
    ) -> str:
        """Create a new reminder or daily task."""
        try:
            reminder = self._service.create_reminder(
                title=title,
                due_time_iso=due_time_iso,
                recurrence=recurrence,
                language=language,
                notes=notes,
            )
            return json.dumps(
                {"ok": True, "reminder": reminder.model_dump(mode="json")},
                ensure_ascii=False,
            )
        except ClarificationRequiredError as exc:
            return json.dumps(
                {"ok": False, "needs_clarification": True, "field": exc.field, "error": str(exc)},
                ensure_ascii=False,
            )
        except Exception as exc:
            logger.warning("create_reminder failed: %s", exc)
            return json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False)

    def get_reminders(
        self,
        status: str | None = None,
        date_filter: str | None = None,
        query: str | None = None,
    ) -> str:
        """Retrieve reminders filtered by optional status, YYYY-MM-DD date, or search text."""
        try:
            items = self._service.get_reminders(
                status=status,
                date_filter=date_filter,
                query=query,
            )
            return json.dumps(
                {
                    "ok": True,
                    "count": len(items),
                    "reminders": [item.model_dump(mode="json") for item in items],
                },
                ensure_ascii=False,
            )
        except Exception as exc:
            logger.warning("get_reminders failed: %s", exc)
            return json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False)

    def list_reminders(
        self,
        status: str | None = None,
        date_filter: str | None = None,
    ) -> str:
        """Alias for :meth:`get_reminders`."""
        return self.get_reminders(status=status, date_filter=date_filter)

    def update_reminder(
        self,
        reminder_id: str,
        title: str | None = None,
        due_time_iso: str | None = None,
        recurrence: str | None = None,
        notes: str | None = None,
    ) -> str:
        """Update an existing reminder's title, time, recurrence, or notes."""
        try:
            reminder = self._service.update_reminder(
                reminder_id,
                title=title,
                due_time_iso=due_time_iso,
                recurrence=recurrence,
                notes=notes,
            )
            return json.dumps(
                {"ok": True, "reminder": reminder.model_dump(mode="json")},
                ensure_ascii=False,
            )
        except ClarificationRequiredError as exc:
            return json.dumps(
                {"ok": False, "needs_clarification": True, "field": exc.field, "error": str(exc)},
                ensure_ascii=False,
            )
        except Exception as exc:
            logger.warning("update_reminder failed: %s", exc)
            return json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False)

    def mark_completed(self, reminder_id: str) -> str:
        """Mark an existing reminder as completed."""
        try:
            reminder = self._service.mark_completed(reminder_id)
            return json.dumps(
                {"ok": True, "reminder": reminder.model_dump(mode="json")},
                ensure_ascii=False,
            )
        except Exception as exc:
            logger.warning("mark_completed failed: %s", exc)
            return json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False)

    def complete_reminder(self, reminder_id: str) -> str:
        """Alias for :meth:`mark_completed`."""
        return self.mark_completed(reminder_id)

    def snooze_reminder(self, reminder_id: str, minutes: int = 15) -> str:
        """Snooze a reminder forward by the specified number of minutes."""
        try:
            reminder = self._service.snooze_reminder(reminder_id, minutes=minutes)
            return json.dumps(
                {"ok": True, "reminder": reminder.model_dump(mode="json")},
                ensure_ascii=False,
            )
        except Exception as exc:
            logger.warning("snooze_reminder failed: %s", exc)
            return json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False)

    def delete_reminder(self, reminder_id: str) -> str:
        """Delete a reminder by its ID."""
        try:
            reminder = self._service.delete_reminder(reminder_id)
            return json.dumps(
                {"ok": True, "deleted": reminder.model_dump(mode="json")},
                ensure_ascii=False,
            )
        except Exception as exc:
            logger.warning("delete_reminder failed: %s", exc)
            return json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False)

    def daily_summary(self) -> str:
        """Return a summary of pending, snoozed, completed, and upcoming reminders."""
        try:
            summary = self._service.daily_summary()
            return json.dumps(
                {"ok": True, "summary": summary.model_dump(mode="json")},
                ensure_ascii=False,
            )
        except Exception as exc:
            logger.warning("daily_summary failed: %s", exc)
            return json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False)

    def get_daily_summary(self) -> str:
        """Alias for :meth:`daily_summary`."""
        return self.daily_summary()


def build_livekit_tools(task_service: TaskService) -> list[Any]:
    """Bind :class:`ReminderToolAdapter` methods as LiveKit Agents ``function_tool`` objects."""
    try:
        from livekit.agents import function_tool  # type: ignore[import-not-found]
    except ImportError as exc:
        raise ImportError(
            "livekit-agents is not installed. Install with: "
            "pip install -e './voice-assistant[livekit]'"
        ) from exc

    adapter = ReminderToolAdapter(task_service)

    @function_tool()
    async def create_reminder(
        title: str,
        due_time_iso: str,
        recurrence: str = "none",
        language: str = "en-IN",
        notes: str | None = None,
    ) -> str:
        """Create a reminder or daily task for the elder user."""
        return adapter.create_reminder(title, due_time_iso, recurrence, language, notes)

    @function_tool()
    async def get_reminders(
        status: str | None = None,
        date_filter: str | None = None,
        query: str | None = None,
    ) -> str:
        """Get saved reminders, optionally filtered by status, YYYY-MM-DD date, or text."""
        return adapter.get_reminders(status=status, date_filter=date_filter, query=query)

    @function_tool()
    async def update_reminder(
        reminder_id: str,
        title: str | None = None,
        due_time_iso: str | None = None,
        recurrence: str | None = None,
        notes: str | None = None,
    ) -> str:
        """Update an existing reminder's title, date/time, recurrence, or notes."""
        return adapter.update_reminder(
            reminder_id,
            title=title,
            due_time_iso=due_time_iso,
            recurrence=recurrence,
            notes=notes,
        )

    @function_tool()
    async def mark_completed(reminder_id: str) -> str:
        """Mark a reminder as completed using its ID."""
        return adapter.mark_completed(reminder_id)

    @function_tool()
    async def snooze_reminder(reminder_id: str, minutes: int = 15) -> str:
        """Snooze a reminder forward by 1 to 1440 minutes."""
        return adapter.snooze_reminder(reminder_id, minutes=minutes)

    @function_tool()
    async def delete_reminder(reminder_id: str) -> str:
        """Delete a reminder after confirming with the user."""
        return adapter.delete_reminder(reminder_id)

    @function_tool()
    async def daily_summary() -> str:
        """Get counts and upcoming reminders for the elder's daily summary."""
        return adapter.daily_summary()

    return [
        create_reminder,
        get_reminders,
        update_reminder,
        mark_completed,
        snooze_reminder,
        delete_reminder,
        daily_summary,
    ]
