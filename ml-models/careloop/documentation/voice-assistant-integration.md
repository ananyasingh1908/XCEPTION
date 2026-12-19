# Module D — Voice Assistant Integration Guide

## 1. Architecture Summary
Module D separates three concerns cleanly so the Android team can integrate only what they need:
1. **Reminder Engine (`tasks/`):** `TaskService` + `TaskRepository` (default: `SqliteTaskRepository`)
2. **Conversation Layer (`conversation/`):** `ConversationEngine` + `SessionContext` + `parse_intent` (English, Hindi, Marathi, mixed-language phrases)
3. **Speech & Transport Layer (`speech/`, `llm/`, `agent/`):** LiveKit Agents + Sarvam AI STT/TTS + OpenAI-compatible tool-calling LLM

## 2. Wake-Word Readiness (Android-First)
A Python desktop wake-word listener is **not** assumed. Instead:
1. The Android host app performs low-power on-device wake-word detection.
2. Once triggered, Android calls your backend/worker or invokes `CareLoopVoiceAssistantHost.activate_session(WakeWordActivationRequest(...))`.
3. Subsequent utterances flow through `send_utterance(session_id, text)` (mock/text mode) or a LiveKit room (live voice mode).
4. Call `end_session(session_id)` when returning to idle wake-word listening.

### `WakeWordActivationRequest` (Input)
```json
{
  "session_id": "uuid",
  "wake_word": "hey careloop",
  "detected_at": "2026-12-19T13:40:00+05:30",
  "preferred_language": "en-IN",
  "room_name": "elder-room-1",
  "initial_utterance": null
}
```

### `HostSessionResponse` (Output)
```json
{
  "session_id": "uuid",
  "state": "speaking",
  "language": "en-IN",
  "reply_text": "Saved reminder: 'take medicine' for 19 Dec, 08:00 PM.",
  "needs_clarification": false,
  "intent": "create_reminder",
  "referenced_reminder_id": "uuid",
  "data": { "reminder": { ... } }
}
```

## 3. Reminder Management API (`TaskService` & `ReminderToolAdapter`)
- `create_reminder(title, due_time_iso, recurrence, language, notes)`
- `get_reminders(status, date_filter, query)`
- `update_reminder(reminder_id, title, due_time_iso, recurrence, notes)`
- `delete_reminder(reminder_id)`
- `mark_completed(reminder_id)`
- `snooze_reminder(reminder_id, minutes)`
- `daily_summary(target_date, max_upcoming)`

## 4. Event Output Contract (`ReminderEvent`)
Emitted on LiveKit data channel topic **`careloop.reminders`** and to any injected `event_listener`:
- `reminder.created`
- `reminder.updated`
- `reminder.completed`
- `reminder.snoozed`
- `reminder.deleted`

```json
{
  "event_id": "uuid",
  "event_type": "reminder.updated",
  "timestamp": "2026-12-19T08:11:48.901356Z",
  "language": "en-IN",
  "reminder": {
    "id": "uuid",
    "title": "take medicine",
    "due_time": "2026-12-19T21:00:00+05:30",
    "recurrence": "none",
    "status": "pending",
    "language": "en-IN",
    "notes": null,
    "created_at": "2026-12-19T08:11:48.899785Z",
    "updated_at": "2026-12-19T08:11:48.900829Z"
  },
  "metadata": {}
}
```

### Generate JSON Schema for Android/Kotlin Codegen
```powershell
python -c "import json; from careloop_voice_assistant import ReminderEvent; print(json.dumps(ReminderEvent.model_json_schema(), indent=2))"
```

## 5. Environment Variables
See `voice-assistant/.env.example`:
- `LIVEKIT_URL`, `LIVEKIT_API_KEY`, `LIVEKIT_API_SECRET`
- `SARVAM_API_KEY`, `CARELOOP_VA_SARVAM_STT_MODEL`, `CARELOOP_VA_SARVAM_TTS_MODEL`, `CARELOOP_VA_SARVAM_TTS_SPEAKER`
- `LLM_API_KEY`, `LLM_BASE_URL`, `LLM_MODEL`, `LLM_TEMPERATURE`
- `CARELOOP_VA_DEFAULT_LANGUAGE` (`en-IN` | `hi-IN` | `mr-IN`), `CARELOOP_VA_TIMEZONE`, `CARELOOP_VA_DB_PATH`
