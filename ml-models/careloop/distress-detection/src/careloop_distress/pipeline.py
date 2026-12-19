"""End-to-end distress detection pipeline orchestrator."""

from __future__ import annotations

from collections.abc import Iterable

from careloop_distress.classifier.base import AudioClassifier
from careloop_distress.contracts.audio import AudioFrame
from careloop_distress.contracts.events import (
    ConfirmationRequest,
    DetectionScore,
    DistressEvent,
    EscalationEvent,
)
from careloop_distress.engine.decision import DistressDecisionEngine
from careloop_distress.escalation.interface import ConfirmationHandler, EscalationHandler


class DistressDetectionPipeline:
    """Connects an :class:`AudioClassifier`, :class:`DistressDecisionEngine`, and event handlers."""

    def __init__(
        self,
        classifier: AudioClassifier,
        engine: DistressDecisionEngine,
        *,
        confirmation_handler: ConfirmationHandler | None = None,
        escalation_handler: EscalationHandler | None = None,
    ) -> None:
        self.classifier = classifier
        self.engine = engine
        self.confirmation_handler = confirmation_handler
        self.escalation_handler = escalation_handler

    def process_frame(self, frame: AudioFrame) -> tuple[DetectionScore, DistressEvent | None]:
        """Run classification and decision logic for one frame, dispatching events if triggered."""
        # Skip model inference on near-silent frames to save CPU/battery.
        if frame.rms < self.engine.rms_threshold:
            return self.engine.evaluate(frame, {})

        scores = self.classifier.classify(frame)
        detection, event = self.engine.evaluate(frame, scores)

        if isinstance(event, ConfirmationRequest) and self.confirmation_handler is not None:
            self.confirmation_handler.on_confirmation_requested(event)
        elif isinstance(event, EscalationEvent) and self.escalation_handler is not None:
            self.escalation_handler.on_escalation_triggered(event)

        return detection, event

    def process_frames(
        self,
        frames: Iterable[AudioFrame],
    ) -> tuple[list[DetectionScore], list[DistressEvent]]:
        """Process a stream or batch of frames and return all scores and emitted events."""
        all_scores: list[DetectionScore] = []
        all_events: list[DistressEvent] = []
        for frame in frames:
            score, event = self.process_frame(frame)
            all_scores.append(score)
            if event is not None:
                all_events.append(event)
        return all_scores, all_events
