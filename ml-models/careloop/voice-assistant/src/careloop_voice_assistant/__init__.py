"""CareLoop Module D — Multilingual Voice Assistant."""

from careloop_voice_assistant.config import Settings, get_settings
from careloop_voice_assistant.contracts.events import ReminderEvent, ReminderEventType
from careloop_voice_assistant.contracts.models import (
    AssistantState,
    DailySummary,
    LanguageCode,
    RecurrenceRule,
    Reminder,
    ReminderStatus,
)
from careloop_voice_assistant.integration.host_interface import (
    CareLoopVoiceAssistantHost,
    HostSessionResponse,
    WakeWordActivationRequest,
)

__all__ = [
    "AssistantState",
    "CareLoopVoiceAssistantHost",
    "DailySummary",
    "HostSessionResponse",
    "LanguageCode",
    "RecurrenceRule",
    "Reminder",
    "ReminderEvent",
    "ReminderEventType",
    "ReminderStatus",
    "Settings",
    "WakeWordActivationRequest",
    "get_settings",
]
__version__ = "0.1.0"
