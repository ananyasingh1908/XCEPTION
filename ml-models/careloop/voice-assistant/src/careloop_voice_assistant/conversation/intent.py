"""Lightweight multilingual intent recognition and date/time extraction.

Used for:
1. Mock/offline mode (no paid LLM credentials required).
2. Deterministic unit testing of English, Hindi, Marathi, and mixed-language inputs.
3. Optional pre-validation alongside the live tool-calling LLM.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from enum import Enum

from careloop_voice_assistant.contracts.models import LanguageCode


class IntentType(str, Enum):
    """Canonical intents understood by the CareLoop Module D conversation engine."""

    CREATE_REMINDER = "create_reminder"
    GET_REMINDERS = "get_reminders"
    UPDATE_REMINDER = "update_reminder"
    DELETE_REMINDER = "delete_reminder"
    MARK_COMPLETED = "mark_completed"
    DAILY_SUMMARY = "daily_summary"
    GREETING = "greeting"
    HELP = "help"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class ParsedIntent:
    """Structured interpretation of a user utterance."""

    intent: IntentType
    language: LanguageCode
    title: str | None = None
    due_date: date | None = None
    due_time: time | None = None
    date_label: str | None = None  # "today" | "tomorrow" | None
    recurrence: str = "none"
    confidence: float = 0.0
    raw_text: str = ""
    slots: dict[str, str] = field(default_factory=dict)


_DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
_MARATHI_MARKERS = (
    "मला",
    "माझ्या",
    "माझी",
    "माझे",
    "उद्या",
    "आजच्या",
    "स्मरण",
    "आठवण",
    "करा",
    "आहेत",
    "पूर्ण",
    "बदला",
    "काढा",
    "नमस्कार",
)
_HINDI_MARKERS = (
    "मुझे",
    "मेरा",
    "मेरी",
    "मेरे",
    "कल",
    "आज",
    "याद",
    "दिलाना",
    "दिलाओ",
    "रिमाइंडर",
    "बताओ",
    "क्या",
    "हैं",
    "हो गया",
    "पूरा",
    "बदल",
    "हटा",
    "नमस्ते",
)

_TIME_RE = re.compile(
    r"(?<!\d)(\d{1,2})(?::(\d{2}))?\s*(am|pm|a\.m\.|p\.m\.|बजे|वाजता|morning|evening|night|सुबह|शाम|रात|सकाळी|संध्याकाळी)?(?=\s|$|[.,!?])",
    re.IGNORECASE,
)


def detect_language(text: str, fallback: LanguageCode = LanguageCode.ENGLISH_IN) -> LanguageCode:
    """Detect English, Hindi, or Marathi from Unicode script and marker words."""
    lower = text.lower()
    if _DEVANAGARI_RE.search(text):
        mr_score = sum(1 for marker in _MARATHI_MARKERS if marker in text)
        hi_score = sum(1 for marker in _HINDI_MARKERS if marker in text)
        if mr_score > hi_score:
            return LanguageCode.MARATHI_IN
        return LanguageCode.HINDI_IN

    # Romanized Hindi/Marathi keywords (mixed-language speech)
    if any(w in lower for w in ("yaad dila", "dawai", "kal kya", "aaj ke", "mujhe")):
        return LanguageCode.HINDI_IN
    if any(w in lower for w in ("aathvan", "mala ", "udya ", "aajche", "goli")):
        return LanguageCode.MARATHI_IN
    return fallback


def extract_date(text: str, reference_date: date) -> tuple[date | None, str | None]:
    """Extract today/tomorrow/explicit YYYY-MM-DD date from multilingual text."""
    lower = text.lower()
    iso_match = re.search(r"\b(\d{4}-\d{2}-\d{2})\b", text)
    if iso_match:
        return date.fromisoformat(iso_match.group(1)), iso_match.group(1)
    if any(k in lower for k in ("tomorrow", "उद्या", "कल", "udya", "kal ")):
        return reference_date + timedelta(days=1), "tomorrow"
    if any(k in lower for k in ("today", "आज", "aaj")):
        return reference_date, "today"
    return None, None


def extract_time(text: str) -> time | None:
    """Extract clock time (e.g. '8 PM', '17:30', '5 pm', 'शाम 5 बजे') from text."""
    lower = text.lower()
    has_pm_hint = any(k in lower for k in ("pm", "p.m.", "evening", "night", "afternoon", "शाम", "रात", "संध्याकाळी", "दोपहर", "दुपारी"))
    has_am_hint = any(k in lower for k in ("am", "a.m.", "morning", "सुबह", "सकाळी"))

    for match in _TIME_RE.finditer(text):
        hour = int(match.group(1))
        minute = int(match.group(2)) if match.group(2) else 0
        marker = (match.group(3) or "").lower()

        # Skip bare numbers with no time marker (avoid matching dates/counts)
        if not marker and match.group(2) is None:
            continue
        if hour > 23 or minute > 59:
            continue

        is_pm = any(m in marker for m in ("pm", "p.m.", "evening", "night", "शाम", "रात", "संध्याकाळी"))
        is_am = any(m in marker for m in ("am", "a.m.", "morning", "सुबह", "सकाळी"))

        if not is_pm and not is_am:
            if has_pm_hint and hour < 12:
                is_pm = True
            elif has_am_hint and hour == 12:
                is_am = True

        if is_pm and hour < 12:
            hour += 12
        elif is_am and hour == 12:
            hour = 0
        return time(hour=hour, minute=minute)
    return None


def _clean_title(text: str, patterns: tuple[str, ...]) -> str | None:
    cleaned = text
    for pat in patterns:
        cleaned = re.sub(pat, " ", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(
        r"\b(at|by|on|for|to|today|tomorrow|daily|every day|am|pm|\d{1,2}(?::\d{2})?)\b",
        " ",
        cleaned,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" .,!?-:")
    return cleaned or None


def parse_intent(
    text: str,
    *,
    default_language: LanguageCode = LanguageCode.ENGLISH_IN,
    reference_dt: datetime | None = None,
) -> ParsedIntent:
    """Parse a natural English, Hindi, Marathi, or mixed-language request into a :class:`ParsedIntent`."""
    raw = (text or "").strip()
    if not raw:
        return ParsedIntent(intent=IntentType.UNKNOWN, language=default_language, raw_text=raw)

    now_date = (reference_dt or datetime.now()).date()
    lang = detect_language(raw, fallback=default_language)
    lower = raw.lower()
    due_date, date_label = extract_date(raw, now_date)
    due_time = extract_time(raw)
    recurrence = "daily" if any(k in lower for k in ("daily", "every day", "रोज़", "रोज", "दररोज")) else "none"

    # Greeting
    if any(k in lower for k in ("hello", "hi ", "hey", "namaste", "नमस्ते", "नमस्कार")) and len(raw.split()) <= 4:
        return ParsedIntent(intent=IntentType.GREETING, language=lang, confidence=0.9, raw_text=raw)

    # Help
    if any(k in lower for k in ("what can you do", "help me", "मदद")):
        return ParsedIntent(intent=IntentType.HELP, language=lang, confidence=0.85, raw_text=raw)

    # Delete
    if any(k in lower for k in ("delete ", "remove ", "cancel ", "हटा", "मिटा", "काढ", "रद्द")):
        title = _clean_title(
            raw,
            (r"\b(please|delete|remove|cancel|my|the|reminder|task)\b", r"हटाओ|हटाएं|मिटाओ|काढा|रद्द करा|रिमाइंडर"),
        )
        return ParsedIntent(
            intent=IntentType.DELETE_REMINDER,
            language=lang,
            title=title,
            confidence=0.85,
            raw_text=raw,
        )

    # Mark completed
    if any(k in lower for k in ("mark ", "complete", "completed", "done", "finished", "हो गया", "पूरा", "पूर्ण", "झालं", "झाला")):
        title = _clean_title(
            raw,
            (r"\b(please|mark|my|the|reminder|task|as|completed|complete|done|finished)\b", r"पूरा|पूर्ण|हो गया|झालं|झाला|रिमाइंडर"),
        )
        return ParsedIntent(
            intent=IntentType.MARK_COMPLETED,
            language=lang,
            title=title,
            confidence=0.88,
            raw_text=raw,
        )

    # Update / reschedule
    if any(k in lower for k in ("change ", "update ", "move ", "reschedule ", "बदल", "बदला", "खिसका")):
        title = _clean_title(
            raw,
            (r"\b(please|change|update|move|reschedule|my|the|reminder|task)\b", r"बदलो|बदला|रिमाइंडर|वेळ|बजे|वाजता"),
        )
        return ParsedIntent(
            intent=IntentType.UPDATE_REMINDER,
            language=lang,
            title=title,
            due_date=due_date,
            due_time=due_time,
            date_label=date_label,
            confidence=0.85,
            raw_text=raw,
        )

    # Daily summary
    if any(k in lower for k in ("summary", "overview", "सारांश")):
        return ParsedIntent(
            intent=IntentType.DAILY_SUMMARY,
            language=lang,
            due_date=due_date,
            date_label=date_label,
            confidence=0.9,
            raw_text=raw,
        )

    # Get reminders / tasks
    if any(
        k in lower
        for k in (
            "what are my",
            "what reminders",
            "list reminders",
            "show reminders",
            "my tasks",
            "my reminders",
            "आज के",
            "कल के",
            "क्या रिमाइंडर",
            "कोणते",
            "आजचे",
            "उद्याचे",
            "aaj ke",
            "kal kya",
        )
    ):
        return ParsedIntent(
            intent=IntentType.GET_REMINDERS,
            language=lang,
            due_date=due_date,
            date_label=date_label,
            confidence=0.88,
            raw_text=raw,
        )

    # Create reminder
    if any(k in lower for k in ("remind me", "add reminder", "create reminder", "याद दिला", "रिमाइंडर", "आठवण", "yaad dila", "aathvan")):
        title = _clean_title(
            raw,
            (
                r"\b(please|remind me to|remind me|add reminder|create reminder|set reminder|to)\b",
                r"मुझे|मला|याद दिलाओ|याद दिलाना|रिमाइंडर|आठवण करून दे|आठवण करा|बजे|वाजता|शाम|सुबह|रात|सकाळी|संध्याकाळी|आज|कल|उद्या",
            ),
        )
        return ParsedIntent(
            intent=IntentType.CREATE_REMINDER,
            language=lang,
            title=title,
            due_date=due_date,
            due_time=due_time,
            date_label=date_label,
            recurrence=recurrence,
            confidence=0.9,
            raw_text=raw,
        )

    return ParsedIntent(
        intent=IntentType.UNKNOWN,
        language=lang,
        due_date=due_date,
        due_time=due_time,
        date_label=date_label,
        confidence=0.2,
        raw_text=raw,
    )
