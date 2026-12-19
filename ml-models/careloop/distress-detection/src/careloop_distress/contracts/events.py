"""JSON-serializable event contracts emitted by the Distress Detection module."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from uuid import uuid4

from pydantic import BaseModel, Field


def utc_now() -> datetime:
    """Return current timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


class DistressEventType(str, Enum):
    """Lifecycle event names for distress confirmation and escalation."""

    CONFIRMATION_REQUESTED = "distress.confirmation_requested"
    ESCALATION_TRIGGERED = "distress.escalation_triggered"
    CONFIRMATION_CANCELLED = "distress.confirmation_cancelled"


class DistressSeverity(str, Enum):
    """Severity classification attached to emitted events."""

    POSSIBLE = "possible"
    HIGH = "high"


class MatchedLabel(BaseModel):
    """Single AudioSet label score contributing to or suppressing a detection."""

    label: str
    score: float = Field(..., ge=0.0, le=1.0)
    category: str = "primary"


class DetectionScore(BaseModel):
    """Per-frame scored output produced by the decision engine."""

    timestamp_seconds: float
    rms: float
    raw_score: float = Field(..., ge=0.0, le=1.0)
    adjusted_score: float = Field(..., ge=0.0, le=1.0)
    is_silent: bool = False
    is_hit: bool = False
    matched_labels: list[MatchedLabel] = Field(default_factory=list)
    suppressed_by: list[MatchedLabel] = Field(default_factory=list)


class DistressEvent(BaseModel):
    """Base event schema emitted to host applications (Android / backend)."""

    event_id: str = Field(default_factory=lambda: str(uuid4()))
    event_type: DistressEventType
    distress_detected: bool = True
    detected_sound: str | None = None
    model_score: float = Field(default=0.0, ge=0.0, le=1.0)
    timestamp: datetime = Field(default_factory=utc_now)
    audio_timestamp_seconds: float = Field(..., ge=0.0)
    severity: DistressSeverity
    confidence: float = Field(..., ge=0.0, le=1.0)
    matched_labels: list[MatchedLabel] = Field(default_factory=list)
    suppressed_by: list[MatchedLabel] = Field(default_factory=list)
    window_hits: int = Field(..., ge=0)
    window_size: int = Field(..., ge=1)
    confirmation_timeout_seconds: float | None = Field(default=None, ge=1.0)
    reason: str = ""

    def to_json_payload(self) -> str:
        """Serialize as JSON string for callbacks, data channels, or webhooks."""
        return self.model_dump_json()


class ConfirmationRequest(DistressEvent):
    """Stage-1 event asking the host app to verify whether the elder is okay."""

    event_type: DistressEventType = DistressEventType.CONFIRMATION_REQUESTED
    severity: DistressSeverity = DistressSeverity.POSSIBLE
    distress_detected: bool = True


class EscalationEvent(DistressEvent):
    """Stage-2 event indicating escalation after confirmation, timeout, or high confidence."""

    event_type: DistressEventType = DistressEventType.ESCALATION_TRIGGERED
    severity: DistressSeverity = DistressSeverity.HIGH
    distress_detected: bool = True


class ConfirmationCancelledEvent(DistressEvent):
    """Event emitted when the elder responds 'I'm fine' within the confirmation window."""

    event_type: DistressEventType = DistressEventType.CONFIRMATION_CANCELLED
    severity: DistressSeverity = DistressSeverity.POSSIBLE
    distress_detected: bool = False
