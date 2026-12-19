"""Stateful conversational engine separated cleanly from reminder persistence logic."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from careloop_voice_assistant.contracts.models import LanguageCode, Reminder
from careloop_voice_assistant.conversation.intent import (
    IntentType,
    ParsedIntent,
    extract_date,
    extract_time,
    parse_intent,
)
from careloop_voice_assistant.languages import SUPPORTED_LANGUAGES
from careloop_voice_assistant.tasks.service import ClarificationRequiredError, TaskService

logger = logging.getLogger(__name__)


@dataclass
class ConversationResponse:
    """Structured output returned by :class:`ConversationEngine.handle_message`."""

    text: str
    language: LanguageCode
    intent: IntentType
    needs_clarification: bool = False
    referenced_reminder_id: str | None = None
    data: dict[str, object] = field(default_factory=dict)


@dataclass
class SessionContext:
    """Per-session conversation state enabling follow-up questions and clarifications."""

    session_id: str
    preferred_language: LanguageCode = LanguageCode.ENGLISH_IN
    last_reminder_id: str | None = None
    pending_intent: IntentType | None = None
    pending_title: str | None = None
    pending_recurrence: str = "none"
    history: list[tuple[str, str]] = field(default_factory=list)


class ConversationEngine:
    """Coordinates intent parsing, session context, and :class:`TaskService` calls.

    Works fully offline (mock mode) without paid API keys, and serves as a clean,
    testable boundary separated from LiveKit/Sarvam speech transport.
    """

    def __init__(
        self,
        task_service: TaskService,
        *,
        default_language: LanguageCode = LanguageCode.ENGLISH_IN,
    ) -> None:
        self._tasks = task_service
        self._default_language = default_language

    def new_session(
        self,
        session_id: str,
        *,
        language: LanguageCode | None = None,
    ) -> SessionContext:
        """Create a fresh conversation session context."""
        return SessionContext(
            session_id=session_id,
            preferred_language=language or self._default_language,
        )

    @staticmethod
    def _localized(lang: LanguageCode, en: str, hi: str, mr: str) -> str:
        if lang == LanguageCode.HINDI_IN:
            return hi
        if lang == LanguageCode.MARATHI_IN:
            return mr
        return en

    def handle_message(
        self,
        text: str,
        session: SessionContext,
        *,
        reference_dt: datetime | None = None,
    ) -> ConversationResponse:
        """Process a user utterance within ``session`` and return a localized response."""
        now_dt = reference_dt or datetime.now(self._tasks._tz)
        parsed = parse_intent(
            text,
            default_language=session.preferred_language,
            reference_dt=now_dt,
        )
        session.preferred_language = parsed.language
        lang = parsed.language

        # Follow-up completion when we previously asked for a missing time/date
        if session.pending_intent == IntentType.CREATE_REMINDER and session.pending_title:
            follow_date, _ = extract_date(text, now_dt.date())
            follow_time = extract_time(text)
            if follow_time is not None:
                parsed = ParsedIntent(
                    intent=IntentType.CREATE_REMINDER,
                    language=lang,
                    title=session.pending_title,
                    due_date=follow_date,
                    due_time=follow_time,
                    recurrence=session.pending_recurrence,
                    confidence=0.95,
                    raw_text=text,
                )
                session.pending_intent = None
                session.pending_title = None
                session.pending_recurrence = "none"

        response = self._dispatch(parsed, session, now_dt)
        session.history.append(("user", text))
        session.history.append(("assistant", response.text))
        return response

    def _dispatch(
        self,
        parsed: ParsedIntent,
        session: SessionContext,
        now_dt: datetime,
    ) -> ConversationResponse:
        lang = parsed.language

        try:
            if parsed.intent == IntentType.GREETING:
                return ConversationResponse(
                    text=SUPPORTED_LANGUAGES[lang].greeting,
                    language=lang,
                    intent=parsed.intent,
                )

            if parsed.intent == IntentType.HELP:
                msg = self._localized(
                    lang,
                    "I can create, check, update, complete, or delete reminders in English, Hindi, or Marathi.",
                    "मैं अंग्रेज़ी, हिन्दी या मराठी में रिमाइंडर बना, देख, बदल, पूरा या हटा सकता हूँ।",
                    "मी इंग्रजी, हिंदी किंवा मराठीत स्मरणपत्रे तयार, तपासू, बदलू, पूर्ण किंवा काढू शकतो.",
                )
                return ConversationResponse(text=msg, language=lang, intent=parsed.intent)

            if parsed.intent == IntentType.CREATE_REMINDER:
                return self._handle_create(parsed, session, now_dt)

            if parsed.intent == IntentType.GET_REMINDERS:
                return self._handle_get(parsed, now_dt)

            if parsed.intent == IntentType.UPDATE_REMINDER:
                return self._handle_update(parsed, session, now_dt)

            if parsed.intent == IntentType.MARK_COMPLETED:
                return self._handle_complete(parsed, session)

            if parsed.intent == IntentType.DELETE_REMINDER:
                return self._handle_delete(parsed, session)

            if parsed.intent == IntentType.DAILY_SUMMARY:
                return self._handle_summary(parsed, now_dt)

            msg = self._localized(
                lang,
                "Sorry, I did not understand that. You can ask me to set a reminder or check today's tasks.",
                "माफ़ कीजिए, मैं समझ नहीं पाया। आप मुझसे रिमाइंडर लगाने या आज के काम पूछ सकते हैं।",
                "माफ करा, मला ते समजले नाही. तुम्ही मला स्मरणपत्र लावायला किंवा आजची कामे विचारायला सांगू शकता.",
            )
            return ConversationResponse(
                text=msg,
                language=lang,
                intent=IntentType.UNKNOWN,
                needs_clarification=True,
            )
        except ClarificationRequiredError as exc:
            return ConversationResponse(
                text=str(exc),
                language=lang,
                intent=parsed.intent,
                needs_clarification=True,
            )
        except Exception as exc:
            logger.exception("Error while handling intent %s", parsed.intent.value)
            msg = self._localized(
                lang,
                f"Sorry, I could not save that change: {exc}",
                f"माफ़ कीजिए, मैं यह बदलाव पूरा नहीं कर सका: {exc}",
                f"माफ करा, मला हा बदल जतन करता आला नाही: {exc}",
            )
            return ConversationResponse(text=msg, language=lang, intent=parsed.intent)

    def _handle_create(
        self,
        parsed: ParsedIntent,
        session: SessionContext,
        now_dt: datetime,
    ) -> ConversationResponse:
        lang = parsed.language
        if not parsed.title:
            msg = self._localized(
                lang,
                "What would you like me to remind you about?",
                "मैं आपको किस चीज़ की याद दिलाऊँ?",
                "मी तुम्हाला कशाची आठवण करून देऊ?",
            )
            return ConversationResponse(
                text=msg,
                language=lang,
                intent=IntentType.CREATE_REMINDER,
                needs_clarification=True,
            )
        if parsed.due_time is None:
            session.pending_intent = IntentType.CREATE_REMINDER
            session.pending_title = parsed.title
            session.pending_recurrence = parsed.recurrence
            msg = self._localized(
                lang,
                f"What time should I remind you to {parsed.title}?",
                f"'{parsed.title}' का रिमाइंडर किस समय लगाऊँ?",
                f"'{parsed.title}' चे स्मरणपत्र किती वाजता लावू?",
            )
            return ConversationResponse(
                text=msg,
                language=lang,
                intent=IntentType.CREATE_REMINDER,
                needs_clarification=True,
            )

        target_day = parsed.due_date or now_dt.date()
        candidate_dt = self._tasks.resolve_local_datetime(target_day, parsed.due_time)
        if parsed.due_date is None and candidate_dt < now_dt:
            candidate_dt = candidate_dt + timedelta(days=1)

        reminder = self._tasks.create_reminder(
            title=parsed.title,
            due_time_iso=candidate_dt.isoformat(),
            recurrence=parsed.recurrence,
            language=lang.value,
        )
        session.last_reminder_id = reminder.id
        when_str = candidate_dt.strftime("%d %b, %I:%M %p")
        msg = self._localized(
            lang,
            f"Saved reminder: '{reminder.title}' for {when_str}.",
            f"रिमाइंडर सहेजा गया: '{reminder.title}', समय {when_str}।",
            f"स्मरणपत्र जतन केले: '{reminder.title}', वेळ {when_str}.",
        )
        return ConversationResponse(
            text=msg,
            language=lang,
            intent=IntentType.CREATE_REMINDER,
            referenced_reminder_id=reminder.id,
            data={"reminder": reminder.model_dump(mode="json")},
        )

    def _handle_get(self, parsed: ParsedIntent, now_dt: datetime) -> ConversationResponse:
        lang = parsed.language
        target_day: date | None = parsed.due_date
        date_filter = target_day.isoformat() if target_day else None
        items = self._tasks.get_reminders(date_filter=date_filter)
        if not items:
            msg = self._localized(
                lang,
                "You have no reminders scheduled.",
                "आपके कोई रिमाइंडर नहीं हैं।",
                "तुमची कोणतीही स्मरणपत्रे नाहीत.",
            )
            return ConversationResponse(
                text=msg,
                language=lang,
                intent=IntentType.GET_REMINDERS,
                data={"reminders": []},
            )

        lines = [
            f"{item.title} ({item.due_time.astimezone(self._tasks._tz).strftime('%I:%M %p')}, {item.status.value})"
            for item in items
        ]
        joined = "; ".join(lines)
        msg = self._localized(
            lang,
            f"Here are your reminders: {joined}.",
            f"आपके रिमाइंडर ये हैं: {joined}।",
            f"तुमची स्मरणपत्रे ही आहेत: {joined}.",
        )
        return ConversationResponse(
            text=msg,
            language=lang,
            intent=IntentType.GET_REMINDERS,
            data={"reminders": [item.model_dump(mode="json") for item in items]},
        )

    def _resolve_target_reminder(
        self,
        title_query: str | None,
        session: SessionContext,
    ) -> Reminder | None:
        if title_query:
            matches = self._tasks.find_matching_reminders(title_query)
            if matches:
                return matches[0]
        if session.last_reminder_id:
            return self._tasks._repo.get(session.last_reminder_id)
        return None

    def _handle_update(
        self,
        parsed: ParsedIntent,
        session: SessionContext,
        now_dt: datetime,
    ) -> ConversationResponse:
        lang = parsed.language
        target = self._resolve_target_reminder(parsed.title, session)
        if target is None:
            msg = self._localized(
                lang,
                "Which reminder would you like to update?",
                "आप कौन सा रिमाइंडर बदलना चाहते हैं?",
                "तुम्हाला कोणते स्मरणपत्र बदलायचे आहे?",
            )
            return ConversationResponse(
                text=msg,
                language=lang,
                intent=IntentType.UPDATE_REMINDER,
                needs_clarification=True,
            )
        if parsed.due_time is None and parsed.due_date is None:
            msg = self._localized(
                lang,
                f"What new date or time would you like for '{target.title}'?",
                f"'{target.title}' के लिए नया समय क्या रखूँ?",
                f"'{target.title}' साठी नवीन वेळ कोणती ठेवू?",
            )
            return ConversationResponse(
                text=msg,
                language=lang,
                intent=IntentType.UPDATE_REMINDER,
                needs_clarification=True,
                referenced_reminder_id=target.id,
            )

        existing_local = target.due_time.astimezone(self._tasks._tz)
        new_date = parsed.due_date or existing_local.date()
        new_time = parsed.due_time or existing_local.time()
        new_dt = self._tasks.resolve_local_datetime(new_date, new_time)
        updated = self._tasks.update_reminder(
            target.id,
            due_time_iso=new_dt.isoformat(),
            allow_past=True,
        )
        session.last_reminder_id = updated.id
        when_str = new_dt.strftime("%d %b, %I:%M %p")
        msg = self._localized(
            lang,
            f"Updated '{updated.title}' to {when_str}.",
            f"'{updated.title}' का समय बदलकर {when_str} कर दिया गया।",
            f"'{updated.title}' ची वेळ बदलून {when_str} केली आहे.",
        )
        return ConversationResponse(
            text=msg,
            language=lang,
            intent=IntentType.UPDATE_REMINDER,
            referenced_reminder_id=updated.id,
            data={"reminder": updated.model_dump(mode="json")},
        )

    def _handle_complete(
        self,
        parsed: ParsedIntent,
        session: SessionContext,
    ) -> ConversationResponse:
        lang = parsed.language
        target = self._resolve_target_reminder(parsed.title, session)
        if target is None:
            msg = self._localized(
                lang,
                "Which reminder would you like to mark as completed?",
                "मैं कौन सा रिमाइंडर पूरा चिह्नित करूँ?",
                "मी कोणते स्मरणपत्र पूर्ण म्हणून चिन्हांकित करू?",
            )
            return ConversationResponse(
                text=msg,
                language=lang,
                intent=IntentType.MARK_COMPLETED,
                needs_clarification=True,
            )
        completed = self._tasks.mark_completed(target.id)
        session.last_reminder_id = completed.id
        msg = self._localized(
            lang,
            f"Marked '{completed.title}' as completed. Well done!",
            f"'{completed.title}' पूरा चिह्नित कर दिया गया। बहुत अच्छा!",
            f"'{completed.title}' पूर्ण म्हणून नोंदवले आहे. छान!",
        )
        return ConversationResponse(
            text=msg,
            language=lang,
            intent=IntentType.MARK_COMPLETED,
            referenced_reminder_id=completed.id,
            data={"reminder": completed.model_dump(mode="json")},
        )

    def _handle_delete(
        self,
        parsed: ParsedIntent,
        session: SessionContext,
    ) -> ConversationResponse:
        lang = parsed.language
        target = self._resolve_target_reminder(parsed.title, session)
        if target is None:
            msg = self._localized(
                lang,
                "Which reminder would you like to delete?",
                "आप कौन सा रिमाइंडर हटाना चाहते हैं?",
                "तुम्हाला कोणते स्मरणपत्र काढायचे आहे?",
            )
            return ConversationResponse(
                text=msg,
                language=lang,
                intent=IntentType.DELETE_REMINDER,
                needs_clarification=True,
            )
        deleted = self._tasks.delete_reminder(target.id)
        if session.last_reminder_id == deleted.id:
            session.last_reminder_id = None
        msg = self._localized(
            lang,
            f"Deleted reminder '{deleted.title}'.",
            f"रिमाइंडर '{deleted.title}' हटा दिया गया।",
            f"स्मरणपत्र '{deleted.title}' काढून टाकले आहे.",
        )
        return ConversationResponse(
            text=msg,
            language=lang,
            intent=IntentType.DELETE_REMINDER,
            data={"deleted": deleted.model_dump(mode="json")},
        )

    def _handle_summary(
        self,
        parsed: ParsedIntent,
        now_dt: datetime,
    ) -> ConversationResponse:
        lang = parsed.language
        summary = self._tasks.daily_summary(target_date=parsed.due_date)
        msg = self._localized(
            lang,
            f"Summary: {summary.pending_count} pending, {summary.snoozed_count} snoozed, {summary.completed_count} completed.",
            f"सारांश: {summary.pending_count} बाकी, {summary.snoozed_count} टाले गए, {summary.completed_count} पूरे।",
            f"सारांश: {summary.pending_count} बाकी, {summary.snoozed_count} पुढे ढकललेली, {summary.completed_count} पूर्ण.",
        )
        return ConversationResponse(
            text=msg,
            language=lang,
            intent=IntentType.DAILY_SUMMARY,
            data={"summary": summary.model_dump(mode="json")},
        )
