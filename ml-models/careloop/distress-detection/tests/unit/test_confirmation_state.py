"""Unit tests for the separate 8-second emergency confirmation state machine."""

import pytest

from careloop_distress.contracts.events import (
    ConfirmationCancelledEvent,
    ConfirmationRequest,
    EscalationEvent,
    MatchedLabel,
)
from careloop_distress.escalation.confirmation_state import (
    ConfirmationState,
    ConfirmationStateMachine,
)


def _sample_request() -> ConfirmationRequest:
    return ConfirmationRequest(
        audio_timestamp_seconds=1.5,
        detected_sound="Crying, sobbing",
        model_score=0.72,
        confidence=0.72,
        matched_labels=[MatchedLabel(label="Crying, sobbing", score=0.72, category="primary")],
        window_hits=2,
        window_size=4,
        confirmation_timeout_seconds=8.0,
    )


def test_im_fine_cancels_pending_alert() -> None:
    sm = ConfirmationStateMachine(timeout_seconds=8.0)
    assert sm.state == ConfirmationState.IDLE

    sm.trigger_possible_distress(_sample_request(), now=10.0)
    assert sm.state == ConfirmationState.PENDING_CONFIRMATION
    assert sm.remaining_seconds(now=13.0) == pytest.approx(5.0)

    cancelled = sm.respond_fine()
    assert isinstance(cancelled, ConfirmationCancelledEvent)
    assert cancelled.distress_detected is False
    assert sm.state == ConfirmationState.CANCELLED


def test_i_need_help_escalates_immediately() -> None:
    sm = ConfirmationStateMachine(timeout_seconds=8.0)
    sm.trigger_possible_distress(_sample_request(), now=20.0)

    esc = sm.respond_need_help()
    assert isinstance(esc, EscalationEvent)
    assert esc.distress_detected is True
    assert esc.detected_sound == "Crying, sobbing"
    assert sm.state == ConfirmationState.ESCALATED


def test_no_response_after_8_seconds_triggers_escalation() -> None:
    sm = ConfirmationStateMachine(timeout_seconds=8.0)
    sm.trigger_possible_distress(_sample_request(), now=100.0)

    assert sm.check_timeout(now=107.9) is None
    assert sm.state == ConfirmationState.PENDING_CONFIRMATION

    esc = sm.check_timeout(now=108.0)
    assert isinstance(esc, EscalationEvent)
    assert "8.0s" in esc.reason
    assert sm.state == ConfirmationState.ESCALATED


def test_handle_response_text_and_invalid_state() -> None:
    sm = ConfirmationStateMachine(timeout_seconds=8.0)
    with pytest.raises(RuntimeError):
        sm.respond_fine()

    sm.trigger_possible_distress(_sample_request(), now=0.0)
    out = sm.handle_response_text("I'm fine")
    assert isinstance(out, ConfirmationCancelledEvent)
