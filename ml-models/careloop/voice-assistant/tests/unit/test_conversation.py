"""Tests for multilingual intent recognition, follow-up context, and API failure handling."""

from datetime import datetime, timedelta, timezone

import pytest

from careloop_voice_assistant.config import Settings
from careloop_voice_assistant.contracts.models import LanguageCode
from careloop_voice_assistant.conversation.intent import IntentType, parse_intent
from careloop_voice_assistant.integration.host_interface import (
    CareLoopVoiceAssistantHost,
    WakeWordActivationRequest,
)
from careloop_voice_assistant.speech.sarvam_provider import (
    create_sarvam_stt,
    create_sarvam_tts,
    get_fallback_reply,
)


def test_intent_recognition_english_hindi_marathi() -> None:
    ref = datetime(2026, 12, 19, 10, 0, tzinfo=timezone(timedelta(hours=5, minutes=30)))

    p1 = parse_intent("Remind me to take medicine at 8 PM", reference_dt=ref)
    assert p1.intent == IntentType.CREATE_REMINDER
    assert p1.language == LanguageCode.ENGLISH_IN
    assert p1.due_time is not None and p1.due_time.hour == 20

    p2 = parse_intent("What reminders do I have tomorrow?", reference_dt=ref)
    assert p2.intent == IntentType.GET_REMINDERS
    assert p2.date_label == "tomorrow"

    p3 = parse_intent("Mark my morning walk as completed", reference_dt=ref)
    assert p3.intent == IntentType.MARK_COMPLETED

    p4 = parse_intent("Change my appointment reminder to 5 PM", reference_dt=ref)
    assert p4.intent == IntentType.UPDATE_REMINDER
    assert p4.due_time is not None and p4.due_time.hour == 17

    p5 = parse_intent("मुझे शाम 8 बजे दवाई याद दिलाओ", reference_dt=ref)
    assert p5.intent == IntentType.CREATE_REMINDER
    assert p5.language == LanguageCode.HINDI_IN

    p6 = parse_intent("उद्याचे स्मरणपत्रे कोणती आहेत?", reference_dt=ref)
    assert p6.intent == IntentType.GET_REMINDERS
    assert p6.language == LanguageCode.MARATHI_IN
    assert p6.date_label == "tomorrow"


def test_host_session_followup_and_daily_tasks() -> None:
    ref = datetime(2026, 12, 19, 10, 0, tzinfo=timezone(timedelta(hours=5, minutes=30)))
    host = CareLoopVoiceAssistantHost(db_path=":memory:")
    activation = host.activate_session(
        WakeWordActivationRequest(wake_word="hey careloop", preferred_language=LanguageCode.ENGLISH_IN)
    )
    sid = activation.session_id

    # Missing time -> asks clarification
    r1 = host.send_utterance(sid, "Remind me to take medicine", reference_dt=ref)
    assert r1.needs_clarification is True

    # Follow-up supplies only time -> creates reminder!
    r2 = host.send_utterance(sid, "8 PM", reference_dt=ref)
    assert r2.needs_clarification is False
    assert r2.referenced_reminder_id is not None

    # Reschedule using natural phrase
    r3 = host.send_utterance(sid, "Change my medicine reminder to 9 PM", reference_dt=ref)
    assert r3.intent == "update_reminder"
    assert "09:00 PM" in r3.reply_text

    # Complete task
    r4 = host.send_utterance(sid, "Mark my medicine as completed", reference_dt=ref)
    assert r4.intent == "mark_completed"

    # Daily summary
    r5 = host.send_utterance(sid, "Show daily summary", reference_dt=ref)
    assert "1 completed" in r5.reply_text

    events = host.drain_events()
    assert len(events) == 3  # created, updated, completed
    host.end_session(sid)


def test_speech_api_failure_handling_and_fallbacks() -> None:
    cfg = Settings(_env_file=None)  # no SARVAM_API_KEY
    with pytest.raises(ValueError, match="SARVAM_API_KEY"):
        create_sarvam_stt(cfg)
    with pytest.raises(ValueError, match="SARVAM_API_KEY"):
        create_sarvam_tts(cfg)

    assert "try again" in get_fallback_reply("en-IN").lower()
    assert "कोशिश" in get_fallback_reply("hi-IN")
    assert "प्रयत्न" in get_fallback_reply("mr-IN")
