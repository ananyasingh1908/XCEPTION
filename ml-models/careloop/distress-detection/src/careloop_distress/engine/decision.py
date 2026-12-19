"""Lightweight stateful distress decision engine with configurable thresholds."""

from __future__ import annotations

import logging

from careloop_distress.classifier.labels import (
    PRIMARY_DISTRESS_LABELS,
    SECONDARY_DISTRESS_LABELS,
    SUPPRESSOR_LABELS,
)
from careloop_distress.config import Settings
from careloop_distress.contracts.audio import AudioFrame
from careloop_distress.contracts.events import (
    ConfirmationRequest,
    DetectionScore,
    DistressEvent,
    DistressSeverity,
    EscalationEvent,
    MatchedLabel,
)
from careloop_distress.engine.filters import CooldownFilter, SlidingWindowFilter

logger = logging.getLogger(__name__)


class DistressDecisionEngine:
    """Converts per-frame YAMNet label probabilities into confirmation or escalation events."""

    def __init__(self, settings: Settings | None = None) -> None:
        cfg = settings or Settings()
        self.rms_threshold = cfg.rms_threshold
        self.score_threshold = cfg.score_threshold
        self.immediate_escalation_threshold = cfg.immediate_escalation_threshold
        self.confirmation_timeout_seconds = cfg.confirmation_timeout_seconds
        self.suppressor_penalty = cfg.suppressor_penalty
        self._window = SlidingWindowFilter(
            window_size=cfg.window_size,
            required_hits=cfg.required_hits,
        )
        self._cooldown = CooldownFilter(cooldown_seconds=cfg.cooldown_seconds)

    def score_frame(self, frame: AudioFrame, scores: dict[str, float]) -> DetectionScore:
        """Compute raw and suppressor-adjusted distress score for a single audio frame."""
        if frame.rms < self.rms_threshold:
            return DetectionScore(
                timestamp_seconds=frame.timestamp_seconds,
                rms=frame.rms,
                raw_score=0.0,
                adjusted_score=0.0,
                is_silent=True,
                is_hit=False,
            )

        matched: list[MatchedLabel] = []
        primary_peak = 0.0
        secondary_peak = 0.0

        for label, weight in PRIMARY_DISTRESS_LABELS.items():
            score = float(scores.get(label, 0.0))
            weighted = min(1.0, score * weight)
            if score >= 0.15:
                matched.append(MatchedLabel(label=label, score=round(score, 4), category="primary"))
            primary_peak = max(primary_peak, weighted)

        for label, weight in SECONDARY_DISTRESS_LABELS.items():
            score = float(scores.get(label, 0.0))
            weighted = min(1.0, score * weight)
            if score >= 0.2:
                matched.append(MatchedLabel(label=label, score=round(score, 4), category="secondary"))
            secondary_peak = max(secondary_peak, weighted)

        # Secondary cues alone cannot exceed primary threshold unless strongly present;
        # alongside a primary cue they boost confidence mildly.
        raw_score = min(1.0, primary_peak + (0.25 * secondary_peak))
        if primary_peak < 0.15:
            raw_score = min(raw_score, secondary_peak)

        suppressed_by: list[MatchedLabel] = []
        suppressor_strength = 0.0
        for label, weight in SUPPRESSOR_LABELS.items():
            score = float(scores.get(label, 0.0))
            if score >= 0.3:
                suppressed_by.append(
                    MatchedLabel(label=label, score=round(score, 4), category="suppressor")
                )
            suppressor_strength = max(suppressor_strength, score * weight)

        # Only suppress if non-distress cue is strong relative to primary distress cue.
        penalty = suppressor_strength * self.suppressor_penalty if primary_peak < 0.8 else 0.0
        adjusted_score = max(0.0, min(1.0, raw_score - penalty))

        matched.sort(key=lambda m: m.score, reverse=True)
        suppressed_by.sort(key=lambda m: m.score, reverse=True)

        return DetectionScore(
            timestamp_seconds=frame.timestamp_seconds,
            rms=round(frame.rms, 5),
            raw_score=round(raw_score, 4),
            adjusted_score=round(adjusted_score, 4),
            is_silent=False,
            is_hit=adjusted_score >= self.score_threshold,
            matched_labels=matched,
            suppressed_by=suppressed_by,
        )

    def evaluate(
        self,
        frame: AudioFrame,
        scores: dict[str, float],
    ) -> tuple[DetectionScore, DistressEvent | None]:
        """Score a frame and emit a :class:`ConfirmationRequest` or :class:`EscalationEvent` if triggered."""
        detection = self.score_frame(frame, scores)
        triggered, hits = self._window.push(detection.is_hit)

        if not triggered:
            return detection, None

        if not self._cooldown.allow(frame.timestamp_seconds):
            logger.debug(
                "Distress hit suppressed by cooldown at t=%.2fs (hits=%d/%d)",
                frame.timestamp_seconds,
                hits,
                self._window.window_size,
            )
            return detection, None

        self._cooldown.mark_emitted(frame.timestamp_seconds)
        self._window.reset()

        top_sound = detection.matched_labels[0].label if detection.matched_labels else None
        top_model_score = detection.matched_labels[0].score if detection.matched_labels else detection.raw_score

        if detection.adjusted_score >= self.immediate_escalation_threshold:
            event: DistressEvent = EscalationEvent(
                audio_timestamp_seconds=frame.timestamp_seconds,
                detected_sound=top_sound,
                model_score=top_model_score,
                severity=DistressSeverity.HIGH,
                confidence=detection.adjusted_score,
                matched_labels=detection.matched_labels,
                suppressed_by=detection.suppressed_by,
                window_hits=hits,
                window_size=self._window.window_size,
                reason="Immediate escalation: distress confidence exceeded high-severity threshold.",
            )
        else:
            event = ConfirmationRequest(
                audio_timestamp_seconds=frame.timestamp_seconds,
                detected_sound=top_sound,
                model_score=top_model_score,
                severity=DistressSeverity.POSSIBLE,
                confidence=detection.adjusted_score,
                matched_labels=detection.matched_labels,
                suppressed_by=detection.suppressed_by,
                window_hits=hits,
                window_size=self._window.window_size,
                confirmation_timeout_seconds=self.confirmation_timeout_seconds,
                reason="Possible vocal distress detected across sliding window; confirm with elder.",
            )

        logger.info(
            "Emitted %s (confidence=%.2f, t=%.2fs, hits=%d/%d)",
            event.event_type.value,
            event.confidence,
            event.audio_timestamp_seconds,
            hits,
            self._window.window_size,
        )
        return detection, event

    def reset(self) -> None:
        """Reset sliding window and cooldown state."""
        self._window.reset()
        self._cooldown.reset()
