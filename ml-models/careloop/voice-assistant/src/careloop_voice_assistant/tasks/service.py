"""Business logic for reminder & daily task management with validation and event callbacks."""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from careloop_voice_assistant.contracts.events import ReminderEvent, ReminderEventType
from careloop_voice_assistant.contracts.models import (
    DailySummary,
    LanguageCode,
    RecurrenceRule,
    Reminder,
    ReminderStatus,
    utc_now,
)
from careloop_voice_assistant.languages import resolve_language
from careloop_voice_assistant.tasks.repository import TaskRepository

logger = logging.getLogger(__name__)

EventListener = Callable[[ReminderEvent], None]


class ClarificationRequiredError(ValueError):
    """Raised when a reminder request is missing required details or is ambiguous."""

    def __init__(self, message: str, *, field: str, candidates: list[Reminder] | None = None) -> None:
        super().__init__(message)
        self.field = field
        self.candidates = candidates or []


def resolve_timezone(tz_name: str) -> timezone | ZoneInfo:
    """Resolve an IANA timezone name, falling back to IST (+05:30) on Windows without tzdata."""
    try:
        return ZoneInfo(tz_name)
    except ZoneInfoNotFoundError:
        if tz_name == "Asia/Kolkata":
            return timezone(timedelta(hours=5, minutes=30), name="IST")
        logger.warning("Timezone '%s' not found; falling back to UTC.", tz_name)
        return timezone.utc


class TaskService:
    """High-level service managing reminders and emitting structured JSON-ready events.

    Provides both descriptive method names (``list_reminders``, ``complete_reminder``,
    ``get_daily_summary``) and the canonical CareLoop Module D names (``get_reminders``,
    ``update_reminder``, ``mark_completed``, ``daily_summary``).
    """

    def __init__(
        self,
        repository: TaskRepository,
        *,
        event_listener: EventListener | None = None,
        default_language: LanguageCode = LanguageCode.ENGLISH_IN,
        timezone_name: str = "Asia/Kolkata",
    ) -> None:
        self._repo = repository
        self._event_listener = event_listener
        self._default_language = default_language
        self._tz = resolve_timezone(timezone_name)

    def _emit(self, event_type: ReminderEventType, reminder: Reminder) -> None:
        if self._event_listener is None:
            return
        event = ReminderEvent(
            event_type=event_type,
            language=reminder.language,
            reminder=reminder,
        )
        try:
            self._event_listener(event)
        except Exception:
            logger.exception("Event listener failed for %s (%s)", event_type.value, reminder.id)

    def _parse_and_validate_due_time(self, due_time_iso: str, *, allow_past: bool = False) -> datetime:
        """Parse an ISO-8601 datetime string and validate it is well-formed."""
        raw = (due_time_iso or "").strip()
        if not raw:
            raise ClarificationRequiredError(
                "Please tell me the date and time for this reminder.",
                field="due_time",
            )
        try:
            due_time = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ClarificationRequiredError(
                f"I could not understand the date/time '{raw}'. Please provide a valid date and time.",
                field="due_time",
            ) from exc

        if due_time.tzinfo is None:
            due_time = due_time.replace(tzinfo=self._tz)

        if not allow_past and due_time < (utc_now() - timedelta(minutes=5)):
            raise ValueError(
                "The reminder time appears to be in the past. Please choose a future date and time."
            )
        return due_time

    def create_reminder(
        self,
        *,
        title: str,
        due_time_iso: str,
        recurrence: str = "none",
        language: str | None = None,
        notes: str | None = None,
        allow_past: bool = False,
    ) -> Reminder:
        """Create and persist a new reminder. Raises if validation or persistence fails."""
        clean_title = (title or "").strip()
        if not clean_title:
            raise ClarificationRequiredError(
                "What would you like me to remind you about?",
                field="title",
            )

        due_time = self._parse_and_validate_due_time(due_time_iso, allow_past=allow_past)

        try:
            rule = RecurrenceRule(recurrence.strip().lower())
        except ValueError as exc:
            raise ValueError(
                f"Invalid recurrence '{recurrence}'. Choose from: none, daily, weekdays, weekly."
            ) from exc

        lang = resolve_language(language) if language else self._default_language

        reminder = Reminder(
            title=clean_title,
            due_time=due_time,
            recurrence=rule,
            language=lang,
            notes=notes.strip() if notes else None,
        )
        saved = self._repo.create(reminder)
        logger.info("Created reminder %s: '%s' due %s", saved.id, saved.title, saved.due_time)
        self._emit(ReminderEventType.CREATED, saved)
        return saved

    def get_reminders(
        self,
        *,
        status: str | None = None,
        date_filter: str | None = None,
        query: str | None = None,
    ) -> list[Reminder]:
        """Retrieve reminders filtered by optional status, ISO date (YYYY-MM-DD), or title text."""
        parsed_status = ReminderStatus(status.strip().lower()) if status else None
        items = self._repo.list(status=parsed_status)

        if date_filter:
            try:
                target_day = date.fromisoformat(date_filter.strip())
            except ValueError as exc:
                raise ValueError(
                    f"Invalid date_filter '{date_filter}'. Expected format YYYY-MM-DD."
                ) from exc
            items = [
                item
                for item in items
                if item.due_time.astimezone(self._tz).date() == target_day
            ]

        if query:
            needle = query.strip().lower()
            items = [
                item
                for item in items
                if needle in item.title.lower() or (item.notes and needle in item.notes.lower())
            ]
        return items

    def list_reminders(
        self,
        *,
        status: str | None = None,
        date_filter: str | None = None,
        query: str | None = None,
    ) -> list[Reminder]:
        """Backward-compatible alias for :meth:`get_reminders`."""
        return self.get_reminders(status=status, date_filter=date_filter, query=query)

    def find_matching_reminders(
        self,
        title_query: str,
        *,
        include_completed: bool = False,
    ) -> list[Reminder]:
        """Find reminders matching a partial title (case-insensitive) for natural voice requests."""
        needle = (title_query or "").strip().lower()
        if not needle:
            return []
        candidates = self._repo.list()
        if not include_completed:
            candidates = [r for r in candidates if r.status != ReminderStatus.COMPLETED]
        return [
            r
            for r in candidates
            if needle in r.title.lower() or r.title.lower() in needle
        ]

    def update_reminder(
        self,
        reminder_id: str,
        *,
        title: str | None = None,
        due_time_iso: str | None = None,
        recurrence: str | None = None,
        notes: str | None = None,
        status: str | None = None,
        language: str | None = None,
        allow_past: bool = False,
    ) -> Reminder:
        """Update one or more fields of an existing reminder and persist changes."""
        existing = self._repo.get(reminder_id)
        if existing is None:
            raise KeyError(f"Reminder not found: {reminder_id}")

        updates: dict[str, object] = {"updated_at": utc_now()}

        if title is not None:
            clean_title = title.strip()
            if not clean_title:
                raise ValueError("Reminder title cannot be empty.")
            updates["title"] = clean_title

        if due_time_iso is not None:
            updates["due_time"] = self._parse_and_validate_due_time(
                due_time_iso, allow_past=allow_past
            )

        if recurrence is not None:
            try:
                updates["recurrence"] = RecurrenceRule(recurrence.strip().lower())
            except ValueError as exc:
                raise ValueError(
                    f"Invalid recurrence '{recurrence}'. Choose from: none, daily, weekdays, weekly."
                ) from exc

        if notes is not None:
            updates["notes"] = notes.strip() or None

        if status is not None:
            updates["status"] = ReminderStatus(status.strip().lower())

        if language is not None:
            updates["language"] = resolve_language(language)

        updated = existing.model_copy(update=updates)
        saved = self._repo.update(updated)
        logger.info("Updated reminder %s", saved.id)
        self._emit(ReminderEventType.UPDATED, saved)
        return saved

    def mark_completed(self, reminder_id: str) -> Reminder:
        """Mark an existing reminder as completed."""
        existing = self._repo.get(reminder_id)
        if existing is None:
            raise KeyError(f"Reminder not found: {reminder_id}")
        updated = existing.model_copy(
            update={"status": ReminderStatus.COMPLETED, "updated_at": utc_now()}
        )
        saved = self._repo.update(updated)
        logger.info("Completed reminder %s", saved.id)
        self._emit(ReminderEventType.COMPLETED, saved)
        return saved

    def complete_reminder(self, reminder_id: str) -> Reminder:
        """Backward-compatible alias for :meth:`mark_completed`."""
        return self.mark_completed(reminder_id)

    def snooze_reminder(self, reminder_id: str, minutes: int = 15) -> Reminder:
        """Snooze a reminder forward by ``minutes`` (1 to 1440)."""
        if minutes < 1 or minutes > 1440:
            raise ValueError("Snooze duration must be between 1 and 1440 minutes.")
        existing = self._repo.get(reminder_id)
        if existing is None:
            raise KeyError(f"Reminder not found: {reminder_id}")
        new_due = existing.due_time + timedelta(minutes=minutes)
        updated = existing.model_copy(
            update={
                "status": ReminderStatus.SNOOZED,
                "due_time": new_due,
                "updated_at": utc_now(),
            }
        )
        saved = self._repo.update(updated)
        logger.info("Snoozed reminder %s by %d min -> %s", saved.id, minutes, new_due)
        self._emit(ReminderEventType.SNOOZED, saved)
        return saved

    def delete_reminder(self, reminder_id: str) -> Reminder:
        """Delete a reminder and emit a deletion event."""
        existing = self._repo.get(reminder_id)
        if existing is None:
            raise KeyError(f"Reminder not found: {reminder_id}")
        self._repo.delete(reminder_id)
        logger.info("Deleted reminder %s", reminder_id)
        self._emit(ReminderEventType.DELETED, existing)
        return existing

    def daily_summary(
        self,
        *,
        target_date: date | None = None,
        max_upcoming: int = 5,
    ) -> DailySummary:
        """Return counts and upcoming pending/snoozed reminders (optionally for a given day)."""
        all_items = self._repo.list()
        if target_date is not None:
            all_items = [
                r for r in all_items if r.due_time.astimezone(self._tz).date() == target_date
            ]
        pending = [r for r in all_items if r.status == ReminderStatus.PENDING]
        snoozed = [r for r in all_items if r.status == ReminderStatus.SNOOZED]
        completed = [r for r in all_items if r.status == ReminderStatus.COMPLETED]
        upcoming = sorted(pending + snoozed, key=lambda r: r.due_time)[:max_upcoming]
        return DailySummary(
            language=self._default_language,
            pending_count=len(pending),
            snoozed_count=len(snoozed),
            completed_count=len(completed),
            upcoming=upcoming,
        )

    def get_daily_summary(self, *, max_upcoming: int = 5) -> DailySummary:
        """Backward-compatible alias for :meth:`daily_summary`."""
        return self.daily_summary(max_upcoming=max_upcoming)

    def resolve_local_datetime(self, target_day: date, clock_time: time) -> datetime:
        """Combine a local date and time in the configured timezone."""
        return datetime.combine(target_day, clock_time, tzinfo=self._tz)
