"""Public contracts for Distress Detection."""

from careloop_distress.contracts.audio import AudioFrame
from careloop_distress.contracts.events import (
    ConfirmationRequest,
    DetectionScore,
    DistressEvent,
    DistressEventType,
    DistressSeverity,
    EscalationEvent,
    MatchedLabel,
)

__all__ = [
    "AudioFrame",
    "ConfirmationRequest",
    "DetectionScore",
    "DistressEvent",
    "DistressEventType",
    "DistressSeverity",
    "EscalationEvent",
    "MatchedLabel",
]
