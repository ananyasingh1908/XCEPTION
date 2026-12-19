"""Tests for reminder persistence, update, deletion, and date/time validation."""

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from careloop_voice_assistant.contracts.events import ReminderEvent, ReminderEventType
from careloop_voice_assistant.contracts.models import LanguageCode, ReminderStatus
from careloop_voice_assistant.languages import build_system_instructions, resolve_language
from careloop_voice_assistant.tasks.service import ClarificationRequiredError, TaskService
from careloop_voice_assistant.tasks.sqlite_repo import SqliteTaskRepository


def _make_service(db_path: str | Path = ":memory:") -> tuple[TaskService, list[ReminderEvent], SqliteTaskRepository]:
    events: list[ReminderEvent] = []
    repo = SqliteTaskRepository(db_path)
    service = TaskService(repo, event_listener=events.append)
    return service, events, repo


def test_language_resolution_aliases() -> None:
    assert resolve_language("en") == LanguageCode.ENGLISH_IN
    assert resolve_language("Hindi") == LanguageCode.HINDI_IN
    assert resolve_language("mr-IN") == LanguageCode.MARATHI_IN
    with pytest.raises(ValueError, match="Unsupported language"):
        resolve_language("fr-FR")


def test_system_instructions_mention_multilingual_safety() -> None:
    text = build_system_instructions(LanguageCode.HINDI_IN)
    assert "hi-IN" in text
    assert "English, Hindi, or Marathi" in text


def test_file_sqlite_persistence_across_reopen(tmp_path: Path) -> None:
    db_file = tmp_path / "reminders.db"
    svc1, _, repo1 = _make_service(db_file)
    due = (datetime.now(timezone.utc) + timedelta(hours=3)).isoformat()
    saved = svc1.create_reminder(title="Evening tablet", due_time_iso=due, recurrence="daily")
    repo1.close()

    svc2, _, repo2 = _make_service(db_file)
    fetched = svc2.get_reminders()
    assert len(fetched) == 1
    assert fetched[0].id == saved.id
    assert fetched[0].title == "Evening tablet"
    repo2.close()


def test_reminder_lifecycle_update_and_events() -> None:
    service, events, repo = _make_service()
    due = (datetime.now(timezone.utc) + timedelta(hours=2)).isoformat()
    new_due = (datetime.now(timezone.utc) + timedelta(hours=5)).isoformat()

    created = service.create_reminder(
        title="सुबह की दवाई",
        due_time_iso=due,
        recurrence="daily",
        language="hi-IN",
        notes="With water",
    )
    assert created.status == ReminderStatus.PENDING

    updated = service.update_reminder(created.id, title="ब्लड प्रेशर की दवाई", due_time_iso=new_due)
    assert updated.title == "ब्लड प्रेशर की दवाई"

    snoozed = service.snooze_reminder(created.id, minutes=20)
    assert snoozed.status == ReminderStatus.SNOOZED

    completed = service.mark_completed(created.id)
    assert completed.status == ReminderStatus.COMPLETED

    summary = service.daily_summary()
    assert summary.completed_count == 1
    assert summary.pending_count == 0

    deleted = service.delete_reminder(created.id)
    assert deleted.id == created.id
    assert service.get_reminders() == []

    assert [e.event_type for e in events] == [
        ReminderEventType.CREATED,
        ReminderEventType.UPDATED,
        ReminderEventType.SNOOZED,
        ReminderEventType.COMPLETED,
        ReminderEventType.DELETED,
    ]
    repo.close()


def test_date_time_and_clarification_validation() -> None:
    service, events, repo = _make_service()
    future = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
    past = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()

    with pytest.raises(ClarificationRequiredError) as exc_title:
        service.create_reminder(title="   ", due_time_iso=future)
    assert exc_title.value.field == "title"

    with pytest.raises(ClarificationRequiredError) as exc_time:
        service.create_reminder(title="Walk", due_time_iso="not-a-date")
    assert exc_time.value.field == "due_time"

    with pytest.raises(ValueError, match="in the past"):
        service.create_reminder(title="Old task", due_time_iso=past)

    with pytest.raises(ValueError, match="Invalid date_filter"):
        service.get_reminders(date_filter="20-12-2026")

    with pytest.raises(KeyError):
        service.mark_completed("does-not-exist")

    assert events == []  # Never emit event when save fails
    repo.close()
