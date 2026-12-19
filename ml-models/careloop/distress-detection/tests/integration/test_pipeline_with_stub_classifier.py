"""Integration test for DistressDetectionPipeline using a deterministic stub classifier."""

import numpy as np

from careloop_distress.classifier.base import AudioClassifier
from careloop_distress.config import Settings
from careloop_distress.contracts.audio import AudioFrame
from careloop_distress.contracts.events import (
    ConfirmationRequest,
    DistressEvent,
    EscalationEvent,
)
from careloop_distress.engine.decision import DistressDecisionEngine
from careloop_distress.escalation.handlers import CallbackEventHandler
from careloop_distress.pipeline import DistressDetectionPipeline


class StubClassifier(AudioClassifier):
    """Test double returning scripted label probabilities per frame index."""

    def __init__(self, script: list[dict[str, float]]) -> None:
        self._script = script
        self.calls = 0

    def classify(self, frame: AudioFrame) -> dict[str, float]:
        self.calls += 1
        return self._script[frame.frame_index]


def test_pipeline_dispatches_confirmation_and_skips_silent_frames() -> None:
    confirmations: list[ConfirmationRequest] = []
    escalations: list[EscalationEvent] = []

    stub = StubClassifier(
        [
            {"Screaming": 0.99},  # silent frame -> classifier must NOT be called
            {"Speech": 0.85},     # normal speech
            {"Screaming": 0.72},  # hit 1
            {"Crying, sobbing": 0.75},  # hit 2 -> ConfirmationRequest
        ]
    )
    frames = [
        AudioFrame(np.zeros(15600, dtype=np.float32), 16000, 0.0, rms=0.001, frame_index=0),
        AudioFrame(np.full(15600, 0.2, dtype=np.float32), 16000, 0.5, rms=0.2, frame_index=1),
        AudioFrame(np.full(15600, 0.2, dtype=np.float32), 16000, 1.0, rms=0.2, frame_index=2),
        AudioFrame(np.full(15600, 0.2, dtype=np.float32), 16000, 1.5, rms=0.2, frame_index=3),
    ]

    cfg = Settings(
        _env_file=None,
        rms_threshold=0.015,
        score_threshold=0.45,
        immediate_escalation_threshold=0.92,
        window_size=4,
        required_hits=2,
        cooldown_seconds=30.0,
    )
    handler = CallbackEventHandler(
        on_confirmation=confirmations.append,
        on_escalation=escalations.append,
    )
    pipeline = DistressDetectionPipeline(
        stub,
        DistressDecisionEngine(cfg),
        confirmation_handler=handler,
        escalation_handler=handler,
    )

    scores, events = pipeline.process_frames(frames)
    assert len(scores) == 4
    assert stub.calls == 3  # silent frame skipped
    assert len(events) == 1
    assert len(confirmations) == 1
    assert len(escalations) == 0

    schema = DistressEvent.model_json_schema()
    assert "confidence" in schema["properties"]
