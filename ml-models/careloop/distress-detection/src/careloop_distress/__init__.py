"""CareLoop independent audio-based distress detection module."""

from careloop_distress.config import Settings, get_settings
from careloop_distress.contracts.events import (
    ConfirmationRequest,
    DetectionScore,
    DistressEvent,
    DistressEventType,
    DistressSeverity,
    EscalationEvent,
    MatchedLabel,
)
from careloop_distress.engine.decision import DistressDecisionEngine

__all__ = [
    "ConfirmationRequest",
    "DetectionScore",
    "DistressDecisionEngine",
    "DistressEvent",
    "DistressEventType",
    "DistressSeverity",
    "EscalationEvent",
    "MatchedLabel",
    "Settings",
    "get_settings",
]
__version__ = "0.1.0"
