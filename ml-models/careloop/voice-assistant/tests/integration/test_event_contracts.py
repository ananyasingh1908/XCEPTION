"""Tests for ReminderToolAdapter JSON contracts and event serialization."""

import json
from datetime import datetime, timezone

from careloop_voice_assistant.contracts.events import ReminderEvent
from careloop_voice_assistant.tasks.service import TaskService
from careloop_voice_assistant.tasks.sqlite_repo import SqliteTaskRepository
from careloop_voice_assistant.tasks.tools import ReminderToolAdapter


def test_tool_adapter_roundtrip_and_marathi_utf8() -> None:
    repo = SqliteTaskRepository(":memory:")
    captured: list[ReminderEvent] = []
    service = TaskService(repo, event_listener=captured.append)
    adapter = ReminderToolAdapter(service)

    raw = adapter.create_reminder(
        title="सकाळची गोळी",
        due_time_iso=datetime(2026, 12, 20, 8, 30, tzinfo=timezone.utc).isoformat(),
        recurrence="daily",
        language="mr-IN",
    )
    payload = json.loads(raw)
    assert payload["ok"] is True
    reminder_id = payload["reminder"]["id"]
    assert "सकाळची गोळी" in raw

    event_json = captured[0].to_json_payload()
    parsed_event = ReminderEvent.model_validate_json(event_json)
    assert parsed_event.reminder.id == reminder_id

    listed = json.loads(adapter.list_reminders(status="pending"))
    assert listed["count"] == 1

    bad = json.loads(adapter.complete_reminder("missing-id"))
    assert bad["ok"] is False
    assert "not found" in bad["error"].lower()

    schema = ReminderEvent.model_json_schema()
    assert "properties" in schema
    assert "event_type" in schema["properties"]
    repo.close()
