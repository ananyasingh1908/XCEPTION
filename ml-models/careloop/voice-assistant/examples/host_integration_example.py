"""Example showing how a host mobile app backend invokes Module D after wake-word detection."""

from __future__ import annotations

import json

from careloop_voice_assistant import (
    CareLoopVoiceAssistantHost,
    LanguageCode,
    WakeWordActivationRequest,
)


def main() -> None:
    host = CareLoopVoiceAssistantHost(db_path=":memory:")

    # 1. Android app detects wake word locally and calls activate_session
    activation = WakeWordActivationRequest(
        wake_word="hey careloop",
        preferred_language=LanguageCode.ENGLISH_IN,
    )
    greeting = host.activate_session(activation)
    print("Activation response:", json.dumps(greeting.model_dump(mode="json"), indent=2))

    # 2. Send natural utterances in English, Hindi, and Marathi
    utterances = [
        "Remind me to take medicine at 8 PM",
        "What are my tasks today?",
        "Change my medicine reminder to 9 PM",
        "मुझे सुबह की सैर की याद दिलाओ",
        "7 AM",  # Follow-up completing the clarification above!
        "उद्याचे स्मरणपत्रे कोणती आहेत?",
    ]
    for text in utterances:
        resp = host.send_utterance(activation.session_id, text)
        print(f"\nUser: {text}")
        print(f"Assistant ({resp.language.value} | {resp.intent}): {resp.reply_text}")

    # 3. Drain structured JSON events emitted for Android notification scheduling
    events = host.drain_events()
    print(f"\nTotal ReminderEvents emitted: {len(events)}")
    for event in events:
        print(f"  - {event.event_type.value}: {event.reminder.title}")

    host.end_session(activation.session_id)


if __name__ == "__main__":
    main()
