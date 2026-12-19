"""Separate, reusable 8-second emergency confirmation state machine.

Behaviour:
- Possible distress starts an 8-second confirmation window (configurable).
- Host app displays elder confirmation prompt ("Are you okay?").
- "I'm fine" cancels the pending alert and emits ``ConfirmationCancelledEvent``.
- "I need help" triggers immediate escalation (``EscalationEvent``).
- No response within the confirmation window triggers ``EscalationEvent``.
- Host app owns actual caregiver notification and emergency communication.
"""

from __future__ import annotations

import logging
import time
from enum import Enum

from careloop_distress.contracts.events import (
    ConfirmationCancelledEvent,
    ConfirmationRequest,
    DistressEvent,
    DistressSeverity,
    EscalationEvent,
)

logger = logging.getLogger(__name__)


class ConfirmationState(str, Enum):
    """States of the elder confirmation prompt lifecycle."""

    IDLE = "idle"
    PENDING_CONFIRMATION = "pending_confirmation"
    CANCELLED = "cancelled"
    ESCALATED = "escalated"


class ConfirmationStateMachine:
    """UI-independent confirmation window manager (default: 8.0 seconds)."""

    def __init__(self, timeout_seconds: float = 8.0) -> None:
        if timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be > 0.")
        self.timeout_seconds = timeout_seconds
        self.state: ConfirmationState = ConfirmationState.IDLE
        self._pending_event: ConfirmationRequest | None = None
        self._started_at: float | None = None

    @property
    def pending_event(self) -> ConfirmationRequest | None:
        """Return the currently pending :class:`ConfirmationRequest`, if any."""
        return self._pending_event

    def remaining_seconds(self, now: float | None = None) -> float:
        """Return seconds remaining before automatic timeout escalation."""
        if self.state != ConfirmationState.PENDING_CONFIRMATION or self._started_at is None:
            return 0.0
        current = time.monotonic() if now is None else now
        return max(0.0, self.timeout_seconds - (current - self._started_at))

    def trigger_possible_distress(
        self,
        event: ConfirmationRequest,
        *,
        now: float | None = None,
    ) -> ConfirmationRequest:
        """Start the 8-second confirmation window for a possible distress detection."""
        self.state = ConfirmationState.PENDING_CONFIRMATION
        self._pending_event = event
        self._started_at = time.monotonic() if now is None else now
        logger.info(
            "Confirmation window started (%.1fs) for sound='%s' confidence=%.2f",
            self.timeout_seconds,
            event.detected_sound,
            event.confidence,
        )
        return event

    def _build_escalation(self, reason: str) -> EscalationEvent:
        assert self._pending_event is not None
        base = self._pending_event
        return EscalationEvent(
            audio_timestamp_seconds=base.audio_timestamp_seconds,
            detected_sound=base.detected_sound,
            model_score=base.model_score,
            severity=DistressSeverity.HIGH,
            confidence=base.confidence,
            matched_labels=base.matched_labels,
            suppressed_by=base.suppressed_by,
            window_hits=base.window_hits,
            window_size=base.window_size,
            reason=reason,
        )

    def respond_fine(self) -> ConfirmationCancelledEvent:
        """Handle elder response: 'I'm fine' — cancels pending alert."""
        if self.state != ConfirmationState.PENDING_CONFIRMATION or self._pending_event is None:
            raise RuntimeError("No pending confirmation alert to cancel.")
        base = self._pending_event
        cancelled = ConfirmationCancelledEvent(
            audio_timestamp_seconds=base.audio_timestamp_seconds,
            detected_sound=base.detected_sound,
            model_score=base.model_score,
            confidence=base.confidence,
            matched_labels=base.matched_labels,
            suppressed_by=base.suppressed_by,
            window_hits=base.window_hits,
            window_size=base.window_size,
            reason="Elder confirmed 'I'm fine' within confirmation window.",
        )
        self.state = ConfirmationState.CANCELLED
        self._pending_event = None
        self._started_at = None
        logger.info("Pending distress alert cancelled by elder ('I'm fine').")
        return cancelled

    def respond_need_help(self) -> EscalationEvent:
        """Handle elder response: 'I need help' — triggers immediate escalation."""
        if self.state != ConfirmationState.PENDING_CONFIRMATION or self._pending_event is None:
            raise RuntimeError("No pending confirmation alert to escalate.")
        escalation = self._build_escalation(
            "Elder requested immediate help ('I need help')."
        )
        self.state = ConfirmationState.ESCALATED
        self._pending_event = None
        self._started_at = None
        logger.warning("Immediate escalation triggered by elder ('I need help').")
        return escalation

    def check_timeout(self, *, now: float | None = None) -> EscalationEvent | None:
        """Escalate automatically if no response arrived within ``timeout_seconds``."""
        if self.state != ConfirmationState.PENDING_CONFIRMATION or self._pending_event is None:
            return None
        if self.remaining_seconds(now) <= 0.0:
            escalation = self._build_escalation(
                f"No response within {self.timeout_seconds:.1f}s confirmation window."
            )
            self.state = ConfirmationState.ESCALATED
            self._pending_event = None
            self._started_at = None
            logger.warning("Escalation triggered after confirmation timeout.")
            return escalation
        return None

    def reset(self) -> None:
        """Reset back to ``IDLE``."""
        self.state = ConfirmationState.IDLE
        self._pending_event = None
        self._started_at = None

    def handle_response_text(self, response: str) -> DistressEvent | None:
        """Convenience helper mapping simple button/phrase text to state transitions."""
        lower = response.strip().lower()
        if lower in {"i'm fine", "im fine", "i am fine", "fine", "cancel", "ok", "okay"}:
            return self.respond_fine()
        if lower in {"i need help", "need help", "help", "emergency", "sos"}:
            return self.respond_need_help()
        return self.check_timeout()
