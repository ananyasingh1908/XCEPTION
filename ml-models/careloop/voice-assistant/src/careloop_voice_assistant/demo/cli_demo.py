"""Local CLI demo for Module D supporting mock conversation mode (no API keys required)."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timedelta, timezone

from careloop_voice_assistant.config import get_settings
from careloop_voice_assistant.contracts.events import ReminderEvent
from careloop_voice_assistant.integration.host_interface import (
    CareLoopVoiceAssistantHost,
    WakeWordActivationRequest,
)
from careloop_voice_assistant.languages import SUPPORTED_LANGUAGES, resolve_language
from careloop_voice_assistant.logging_config import configure_logging
from careloop_voice_assistant.tasks.service import TaskService
from careloop_voice_assistant.tasks.sqlite_repo import SqliteTaskRepository


def _print_event(event: ReminderEvent) -> None:
    print(f"[EVENT] {event.to_json_payload()}")


def run_demo_scenario(language_code: str = "en-IN", db_path: str = ":memory:") -> None:
    """Run a scripted multilingual demonstration covering all core reminder operations."""
    lang = resolve_language(language_code)
    lang_cfg = SUPPORTED_LANGUAGES[lang]

    print("=" * 64)
    print(f"CareLoop Module D — Scripted Mock Demo ({lang_cfg.name} / {lang_cfg.code.value})")
    print("=" * 64)
    print(f"Greeting: {lang_cfg.greeting}")

    host = CareLoopVoiceAssistantHost(
        db_path=db_path,
        default_language=lang,
        event_listener=_print_event,
    )
    activation = WakeWordActivationRequest(preferred_language=lang)
    host.activate_session(activation)

    scripts = {
        "en-IN": [
            "Remind me to take medicine at 8 PM",
            "Remind me to morning walk at 7 AM",
            "What are my tasks today?",
            "Change my medicine reminder to 9 PM",
            "Mark my morning walk as completed",
            "Show daily summary",
        ],
        "hi-IN": [
            "मुझे शाम 8 बजे दवाई लेने की याद दिलाओ",
            "आज के रिमाइंडर बताओ",
            "दवाई का रिमाइंडर रात 9 बजे बदलो",
            "दवाई पूरा हो गया",
            "सारांश दिखाओ",
        ],
        "mr-IN": [
            "मला संध्याकाळी 8 वाजता गोळी घ्यायची आठवण करा",
            "आजचे स्मरणपत्रे कोणती आहेत?",
            "गोळी पूर्ण झालं",
            "सारांश दाखवा",
        ],
    }

    for utterance in scripts[lang.value]:
        print(f"\nUser: {utterance}")
        resp = host.send_utterance(activation.session_id, utterance)
        print(f"Assistant [{resp.intent}]: {resp.reply_text}")

    host.end_session(activation.session_id)


def run_interactive_mock(language_code: str = "en-IN", db_path: str = "./data/careloop_reminders.db") -> None:
    """Interactive REPL testing natural requests and follow-ups with zero API credentials."""
    lang = resolve_language(language_code)
    host = CareLoopVoiceAssistantHost(
        db_path=db_path,
        default_language=lang,
        event_listener=_print_event,
    )
    activation = WakeWordActivationRequest(preferred_language=lang)
    resp = host.activate_session(activation)
    print("=" * 64)
    print("CareLoop Module D — Interactive Mock Mode (type 'exit' to quit)")
    print("=" * 64)
    print(f"Assistant: {resp.reply_text}\n")

    try:
        while True:
            user_input = input("You: ").strip()
            if user_input.lower() in {"exit", "quit", "q"}:
                break
            if not user_input:
                continue
            reply = host.send_utterance(activation.session_id, user_input)
            print(f"Assistant ({reply.language.value}): {reply.reply_text}\n")
    except (EOFError, KeyboardInterrupt):
        pass
    finally:
        host.end_session(activation.session_id)
        print("\nSession ended.")


def main() -> None:
    """CLI entrypoint."""
    settings = get_settings()
    configure_logging(settings.log_level)

    parser = argparse.ArgumentParser(
        description="CareLoop Module D local CLI demo (English, Hindi, Marathi)."
    )
    parser.add_argument(
        "--language",
        default=settings.default_language,
        help="Language code: en-IN, hi-IN, or mr-IN",
    )
    parser.add_argument(
        "--db-path",
        default=":memory:",
        help="SQLite DB path or ':memory:' for ephemeral demo",
    )
    parser.add_argument(
        "--interactive",
        action="store_true",
        help="Start interactive mock conversation REPL",
    )
    args = parser.parse_args()

    if args.interactive:
        run_interactive_mock(language_code=args.language, db_path=args.db_path)
    else:
        run_demo_scenario(language_code=args.language, db_path=args.db_path)


if __name__ == "__main__":
    main()
