"""Example showing how a host app handles distress events and the 8s confirmation prompt."""

from __future__ import annotations

import json

from careloop_distress.contracts.events import (
    ConfirmationRequest,
    DistressSeverity,
    MatchedLabel,
)
from careloop_distress.escalation.confirmation_state import ConfirmationStateMachine


def main() -> None:
    confirm_sm = ConfirmationStateMachine(timeout_seconds=8.0)

    # Simulated stage-1 event from DistressDetectionPipeline
    possible = ConfirmationRequest(
        audio_timestamp_seconds=2.5,
        detected_sound="Screaming",
        model_score=0.78,
        severity=DistressSeverity.POSSIBLE,
        confidence=0.78,
        matched_labels=[MatchedLabel(label="Screaming", score=0.78, category="primary")],
        window_hits=2,
        window_size=4,
        confirmation_timeout_seconds=8.0,
        reason="Possible vocal distress detected across sliding window; confirm with elder.",
    )

    # Scenario 1: Elder says "I'm fine" -> alert cancelled
    confirm_sm.trigger_possible_distress(possible, now=100.0)
    print("Prompt shown to elder: 'Are you okay?' (state:", confirm_sm.state.value, ")")
    cancelled = confirm_sm.respond_fine()
    print("Scenario 1 (I'm fine):", json.dumps(cancelled.model_dump(mode="json"), indent=2))

    # Scenario 2: Elder says "I need help" -> immediate escalation
    confirm_sm.reset()
    confirm_sm.trigger_possible_distress(possible, now=200.0)
    help_esc = confirm_sm.respond_need_help()
    print("\nScenario 2 (I need help):", help_esc.event_type.value, "| reason:", help_esc.reason)

    # Scenario 3: No response within 8 seconds -> automatic escalation
    confirm_sm.reset()
    confirm_sm.trigger_possible_distress(possible, now=300.0)
    assert confirm_sm.check_timeout(now=307.0) is None
    timeout_esc = confirm_sm.check_timeout(now=308.1)
    assert timeout_esc is not None
    print("Scenario 3 (8s timeout):", timeout_esc.event_type.value, "| reason:", timeout_esc.reason)


if __name__ == "__main__":
    main()
