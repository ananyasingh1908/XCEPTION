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


def test_multiturn_update_missing_datetime_time_date_and_both() -> None:
    ref = datetime(2026, 12, 19, 10, 0, tzinfo=timezone(timedelta(hours=5, minutes=30)))
    host = CareLoopVoiceAssistantHost(db_path=":memory:")
    sid = host.activate_session(
        WakeWordActivationRequest(wake_word="hey careloop", preferred_language=LanguageCode.ENGLISH_IN)
    ).session_id

    # Create two reminders so last_reminder_id points to the second one ("evening walk").
    c1 = host.send_utterance(sid, "Remind me to take medicine at 8 AM", reference_dt=ref)
    c2 = host.send_utterance(sid, "Remind me to go for evening walk at 6 PM", reference_dt=ref)
    med_id = c1.referenced_reminder_id
    walk_id = c2.referenced_reminder_id
    assert med_id is not None and walk_id is not None and med_id != walk_id

    # Turn 1: ask to update the FIRST reminder without a new date/time.
    u1 = host.send_utterance(sid, "Change my medicine reminder", reference_dt=ref)
    assert u1.intent == "update_reminder"
    assert u1.needs_clarification is True
    assert u1.referenced_reminder_id == med_id

    # Turn 2: supply only time -> updates medicine (NOT evening walk).
    u2 = host.send_utterance(sid, "9 PM", reference_dt=ref)
    assert u2.intent == "update_reminder"
    assert u2.needs_clarification is False
    assert u2.referenced_reminder_id == med_id
    assert "09:00 PM" in u2.reply_text

    # Turn 1/2: supply only date -> keeps time (09:00 PM) and moves date to tomorrow (20 Dec).
    u3 = host.send_utterance(sid, "Reschedule my medicine reminder", reference_dt=ref)
    assert u3.needs_clarification is True
    u4 = host.send_utterance(sid, "tomorrow", reference_dt=ref)
    assert u4.intent == "update_reminder"
    assert u4.needs_clarification is False
    assert u4.referenced_reminder_id == med_id
    assert "20 Dec, 09:00 PM" in u4.reply_text

    # Turn 1/2: supply both date and time.
    u5 = host.send_utterance(sid, "Update my evening walk reminder", reference_dt=ref)
    assert u5.needs_clarification is True
    assert u5.referenced_reminder_id == walk_id
    u6 = host.send_utterance(sid, "tomorrow at 7:30 AM", reference_dt=ref)
    assert u6.intent == "update_reminder"
    assert u6.needs_clarification is False
    assert u6.referenced_reminder_id == walk_id
    assert "20 Dec, 07:30 AM" in u6.reply_text

    host.end_session(sid)


def test_multiturn_update_missing_target_and_three_turn_flow() -> None:
    ref = datetime(2026, 12, 19, 10, 0, tzinfo=timezone(timedelta(hours=5, minutes=30)))
    host = CareLoopVoiceAssistantHost(db_path=":memory:")

    # Seed a reminder in an earlier session so the fresh session has no last_reminder_id.
    seed_sid = host.activate_session(
        WakeWordActivationRequest(wake_word="hey careloop", preferred_language=LanguageCode.ENGLISH_IN)
    ).session_id
    seeded = host.send_utterance(seed_sid, "Remind me to take medicine at 6 PM", reference_dt=ref)
    created_id = seeded.referenced_reminder_id
    assert created_id is not None
    host.end_session(seed_sid)

    sid = host.activate_session(
        WakeWordActivationRequest(wake_word="hey careloop", preferred_language=LanguageCode.ENGLISH_IN)
    ).session_id

    # 2-turn: time provided, target missing.
    r1 = host.send_utterance(sid, "Change my reminder to 9 PM", reference_dt=ref)
    assert r1.intent == "update_reminder"
    assert r1.needs_clarification is True

    r2 = host.send_utterance(sid, "medicine", reference_dt=ref)
    assert r2.intent == "update_reminder"
    assert r2.needs_clarification is False
    assert r2.referenced_reminder_id == created_id
    assert "09:00 PM" in r2.reply_text

    # 3-turn: fresh session, neither target nor time provided.
    sid2 = host.activate_session(
        WakeWordActivationRequest(wake_word="hey careloop", preferred_language=LanguageCode.ENGLISH_IN)
    ).session_id
    t1 = host.send_utterance(sid2, "Update reminder", reference_dt=ref)
    assert t1.intent == "update_reminder"
    assert t1.needs_clarification is True

    t2 = host.send_utterance(sid2, "medicine", reference_dt=ref)
    assert t2.intent == "update_reminder"
    assert t2.needs_clarification is True
    assert t2.referenced_reminder_id == created_id

    t3 = host.send_utterance(sid2, "8:30 PM", reference_dt=ref)
    assert t3.intent == "update_reminder"
    assert t3.needs_clarification is False
    assert t3.referenced_reminder_id == created_id
    assert "08:30 PM" in t3.reply_text

    host.end_session(sid)
    host.end_session(sid2)


def test_multiturn_update_cleared_by_new_explicit_intent() -> None:
    ref = datetime(2026, 12, 19, 10, 0, tzinfo=timezone(timedelta(hours=5, minutes=30)))
    host = CareLoopVoiceAssistantHost(db_path=":memory:")
    sid = host.activate_session(
        WakeWordActivationRequest(wake_word="hey careloop", preferred_language=LanguageCode.ENGLISH_IN)
    ).session_id

    host.send_utterance(sid, "Remind me to take medicine at 8 AM", reference_dt=ref)
    u1 = host.send_utterance(sid, "Change my medicine reminder", reference_dt=ref)
    assert u1.needs_clarification is True

    # User switches topic to a new explicit intent.
    s1 = host.send_utterance(sid, "Show daily summary", reference_dt=ref)
    assert s1.intent == "daily_summary"

    # A bare time afterward should NOT silently mutate the old reminder.
    after = host.send_utterance(sid, "9 PM", reference_dt=ref)
    assert after.intent == "unknown"
    assert after.needs_clarification is True

    host.end_session(sid)


def test_multiturn_update_deleted_pending_reminder_does_not_fallback() -> None:
    ref = datetime(2026, 12, 19, 10, 0, tzinfo=timezone(timedelta(hours=5, minutes=30)))
    host = CareLoopVoiceAssistantHost(db_path=":memory:")
    sid = host.activate_session(
        WakeWordActivationRequest(wake_word="hey careloop", preferred_language=LanguageCode.ENGLISH_IN)
    ).session_id

    c1 = host.send_utterance(sid, "Remind me to take medicine at 8 AM", reference_dt=ref)
    c2 = host.send_utterance(sid, "Remind me to go for evening walk at 6 PM", reference_dt=ref)
    med_id = c1.referenced_reminder_id
    walk_id = c2.referenced_reminder_id
    assert med_id is not None and walk_id is not None

    # Ask to update medicine (missing time), leaving pending_reminder_id = med_id.
    u1 = host.send_utterance(sid, "Change my medicine reminder", reference_dt=ref)
    assert u1.needs_clarification is True
    assert u1.referenced_reminder_id == med_id

    # Delete medicine externally without going through the session engine.
    host.task_service.delete_reminder(med_id)

    # Follow-up must report unavailable, clear pending state, and NOT update evening walk.
    u2 = host.send_utterance(sid, "9 PM", reference_dt=ref)
    assert u2.intent == "update_reminder"
    assert u2.needs_clarification is False
    assert "no longer available" in u2.reply_text.lower()

    walk = host.task_service.get_reminders()[0]
    assert walk.id == walk_id
    assert walk.due_time.astimezone(ref.tzinfo).strftime("%I:%M %p") == "06:00 PM"

    # Pending state is cleared: a subsequent bare time must not mutate anything.
    after = host.send_utterance(sid, "10 PM", reference_dt=ref)
    assert after.intent == "unknown"
    assert after.needs_clarification is True

    host.end_session(sid)


@pytest.mark.parametrize(
    "cancel_phrase",
    ["cancel", "never mind", "stop", "no", "रद्द", "नको", "नहीं", "छोड़ो"],
)
def test_multiturn_update_cancellation_phrases(cancel_phrase: str) -> None:
    ref = datetime(2026, 12, 19, 10, 0, tzinfo=timezone(timedelta(hours=5, minutes=30)))
    host = CareLoopVoiceAssistantHost(db_path=":memory:")

    seed_sid = host.activate_session(
        WakeWordActivationRequest(wake_word="hey careloop", preferred_language=LanguageCode.ENGLISH_IN)
    ).session_id
    created = host.send_utterance(seed_sid, "Remind me to take medicine at 8 AM", reference_dt=ref)
    med_id = created.referenced_reminder_id
    assert med_id is not None
    host.end_session(seed_sid)

    # Case A: cancel while waiting for reminder target.
    sid_target = host.activate_session(
        WakeWordActivationRequest(wake_word="hey careloop", preferred_language=LanguageCode.ENGLISH_IN)
    ).session_id
    p1 = host.send_utterance(sid_target, "Update reminder", reference_dt=ref)
    assert p1.needs_clarification is True
    c_resp = host.send_utterance(sid_target, cancel_phrase, reference_dt=ref)
    assert c_resp.intent == "update_reminder"
    assert c_resp.needs_clarification is False
    # All existing reminders remain intact and unchanged.
    remaining = host.task_service.get_reminders()
    assert len(remaining) == 1
    assert remaining[0].id == med_id
    assert remaining[0].due_time.astimezone(ref.tzinfo).strftime("%I:%M %p") == "08:00 AM"
    # Pending state is cleared.
    after_target = host.send_utterance(sid_target, "9 PM", reference_dt=ref)
    assert after_target.intent == "unknown"
    host.end_session(sid_target)

    # Case B: cancel while waiting for new date/time.
    sid_time = host.activate_session(
        WakeWordActivationRequest(wake_word="hey careloop", preferred_language=LanguageCode.ENGLISH_IN)
    ).session_id
    p2 = host.send_utterance(sid_time, "Change my medicine reminder", reference_dt=ref)
    assert p2.needs_clarification is True
    assert p2.referenced_reminder_id == med_id
    c_resp2 = host.send_utterance(sid_time, cancel_phrase, reference_dt=ref)
    assert c_resp2.intent == "update_reminder"
    assert c_resp2.needs_clarification is False
    remaining2 = host.task_service.get_reminders()
    assert len(remaining2) == 1
    assert remaining2[0].id == med_id
    assert remaining2[0].due_time.astimezone(ref.tzinfo).strftime("%I:%M %p") == "08:00 AM"
    # Pending state is cleared.
    after_time = host.send_utterance(sid_time, "9 PM", reference_dt=ref)
    assert after_time.intent == "unknown"
    host.end_session(sid_time)


def test_non_pending_delete_still_works() -> None:
    ref = datetime(2026, 12, 19, 10, 0, tzinfo=timezone(timedelta(hours=5, minutes=30)))
    host = CareLoopVoiceAssistantHost(db_path=":memory:")
    sid = host.activate_session(
        WakeWordActivationRequest(wake_word="hey careloop", preferred_language=LanguageCode.ENGLISH_IN)
    ).session_id
    host.send_utterance(sid, "Remind me to take medicine at 8 AM", reference_dt=ref)
    d = host.send_utterance(sid, "Cancel my medicine reminder", reference_dt=ref)
    assert d.intent == "delete_reminder"
    assert host.task_service.get_reminders() == []
    host.end_session(sid)


def test_update_nonexistent_and_ambiguous_reminder_selection() -> None:
    ref = datetime(2026, 12, 19, 10, 0, tzinfo=timezone(timedelta(hours=5, minutes=30)))
    host = CareLoopVoiceAssistantHost(db_path=":memory:")
    sid = host.activate_session(
        WakeWordActivationRequest(wake_word="hey careloop", preferred_language=LanguageCode.ENGLISH_IN)
    ).session_id

    c1 = host.send_utterance(sid, "Remind me to take morning medicine at 8 AM", reference_dt=ref)
    c2 = host.send_utterance(sid, "Remind me to take evening medicine at 8 PM", reference_dt=ref)
    morning_id = c1.referenced_reminder_id
    evening_id = c2.referenced_reminder_id
    assert morning_id is not None and evening_id is not None

    # Nonexistent reminder must NOT silently fall back to last_reminder_id (evening medicine).
    miss = host.send_utterance(sid, "Change my dentist reminder to 5 PM", reference_dt=ref)
    assert miss.intent == "update_reminder"
    assert miss.needs_clarification is True
    assert "could not find" in miss.reply_text.lower()
    reminders = {r.id: r for r in host.task_service.get_reminders()}
    assert reminders[evening_id].due_time.astimezone(ref.tzinfo).strftime("%I:%M %p") == "08:00 PM"

    # Ambiguous match must ask for clarification instead of picking matches[0].
    amb = host.send_utterance(sid, "Change my medicine reminder to 9 PM", reference_dt=ref)
    assert amb.intent == "update_reminder"
    assert amb.needs_clarification is True
    assert "multiple reminders match" in amb.reply_text.lower()
    assert "morning medicine" in amb.reply_text.lower()
    assert "evening medicine" in amb.reply_text.lower()

    # Follow-up disambiguates and carries over the pending 9 PM time.
    resolved = host.send_utterance(sid, "morning medicine", reference_dt=ref)
    assert resolved.intent == "update_reminder"
    assert resolved.needs_clarification is False
    assert resolved.referenced_reminder_id == morning_id
    assert "09:00 PM" in resolved.reply_text

    host.end_session(sid)


def test_multiturn_update_target_and_datetime_in_one_followup() -> None:
    ref = datetime(2026, 12, 19, 10, 0, tzinfo=timezone(timedelta(hours=5, minutes=30)))
    host = CareLoopVoiceAssistantHost(db_path=":memory:")

    seed_sid = host.activate_session(
        WakeWordActivationRequest(wake_word="hey careloop", preferred_language=LanguageCode.ENGLISH_IN)
    ).session_id
    med = host.send_utterance(seed_sid, "Remind me to take medicine at 8 AM", reference_dt=ref)
    dentist = host.send_utterance(seed_sid, "Remind me to visit dentist at 6 PM", reference_dt=ref)
    med_id = med.referenced_reminder_id
    dentist_id = dentist.referenced_reminder_id
    assert med_id is not None and dentist_id is not None
    host.end_session(seed_sid)

    for followup, expected_id, expected_when in (
        ("medicine at 9 PM", med_id, "20 Dec, 09:00 PM"),
        ("dentist tomorrow at 7 PM", dentist_id, "20 Dec, 07:00 PM"),
        ("take medicine कल सुबह 9 बजे", med_id, "20 Dec, 09:00 AM"),
    ):
        sid = host.activate_session(
            WakeWordActivationRequest(wake_word="hey careloop", preferred_language=LanguageCode.ENGLISH_IN)
        ).session_id
        ask = host.send_utterance(sid, "Update reminder", reference_dt=ref)
        assert ask.needs_clarification is True
        done = host.send_utterance(sid, followup, reference_dt=ref)
        assert done.intent == "update_reminder"
        assert done.needs_clarification is False
        assert done.referenced_reminder_id == expected_id
        assert expected_when in done.reply_text
        host.end_session(sid)


def test_multiturn_update_hindi_marathi_and_romanized_kal() -> None:
    ref = datetime(2026, 12, 19, 10, 0, tzinfo=timezone(timedelta(hours=5, minutes=30)))
    host = CareLoopVoiceAssistantHost(db_path=":memory:")

    # Hindi multi-turn update (missing time -> Hindi date+time follow-up).
    hi_sid = host.activate_session(
        WakeWordActivationRequest(wake_word="hey careloop", preferred_language=LanguageCode.HINDI_IN)
    ).session_id
    hi_created = host.send_utterance(hi_sid, "मुझे सुबह 8 बजे दवाई याद दिलाओ", reference_dt=ref)
    hi_id = hi_created.referenced_reminder_id
    assert hi_id is not None
    hi_u1 = host.send_utterance(hi_sid, "दवाई रिमाइंडर बदलो", reference_dt=ref)
    assert hi_u1.intent == "update_reminder"
    assert hi_u1.needs_clarification is True
    assert hi_u1.referenced_reminder_id == hi_id
    hi_u2 = host.send_utterance(hi_sid, "कल शाम 7 बजे", reference_dt=ref)
    assert hi_u2.intent == "update_reminder"
    assert hi_u2.needs_clarification is False
    assert hi_u2.referenced_reminder_id == hi_id
    assert "20 Dec, 07:00 PM" in hi_u2.reply_text
    host.end_session(hi_sid)

    # Marathi multi-turn update (missing time -> Marathi date+time follow-up).
    mr_sid = host.activate_session(
        WakeWordActivationRequest(wake_word="hey careloop", preferred_language=LanguageCode.MARATHI_IN)
    ).session_id
    mr_created = host.send_utterance(mr_sid, "मला सकाळी 8 वाजता गोळी आठवण करून दे", reference_dt=ref)
    mr_id = mr_created.referenced_reminder_id
    assert mr_id is not None
    mr_u1 = host.send_utterance(mr_sid, "गोळी स्मरणपत्र बदला", reference_dt=ref)
    assert mr_u1.intent == "update_reminder"
    assert mr_u1.needs_clarification is True
    assert mr_u1.referenced_reminder_id == mr_id
    mr_u2 = host.send_utterance(mr_sid, "उद्या संध्याकाळी 6 वाजता", reference_dt=ref)
    assert mr_u2.intent == "update_reminder"
    assert mr_u2.needs_clarification is False
    assert mr_u2.referenced_reminder_id == mr_id
    assert "20 Dec, 06:00 PM" in mr_u2.reply_text
    host.end_session(mr_sid)

    # Standalone Romanized "kal" as date follow-up preserves existing clock time.
    en_sid = host.activate_session(
        WakeWordActivationRequest(wake_word="hey careloop", preferred_language=LanguageCode.ENGLISH_IN)
    ).session_id
    en_created = host.send_utterance(en_sid, "Remind me to call doctor at 9 AM", reference_dt=ref)
    doc_id = en_created.referenced_reminder_id
    assert doc_id is not None
    u1 = host.send_utterance(en_sid, "Reschedule my doctor reminder", reference_dt=ref)
    assert u1.needs_clarification is True
    u2 = host.send_utterance(en_sid, "kal", reference_dt=ref)
    assert u2.intent == "update_reminder"
    assert u2.needs_clarification is False
    assert u2.referenced_reminder_id == doc_id
    assert "20 Dec, 09:00 AM" in u2.reply_text
    host.end_session(en_sid)
