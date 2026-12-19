"""Unit tests for YAMNet label map loader and distress decision engine."""

from pathlib import Path

import numpy as np
import pytest

from careloop_distress.classifier.labels import load_yamnet_class_map
from careloop_distress.config import Settings
from careloop_distress.contracts.audio import AudioFrame
from careloop_distress.contracts.events import (
    ConfirmationRequest,
    EscalationEvent,
)
from careloop_distress.engine.decision import DistressDecisionEngine


def _frame(ts: float, rms: float = 0.2) -> AudioFrame:
    return AudioFrame(
        samples=np.full(15600, rms, dtype=np.float32),
        sample_rate=16000,
        timestamp_seconds=ts,
        rms=rms,
    )


def test_load_yamnet_class_map(tmp_path: Path) -> None:
    csv_file = tmp_path / "yamnet_class_map.csv"
    csv_file.write_text("index,mid,display_name\n1,/m/02,Screaming\n0,/m/01,Speech\n", encoding="utf-8")
    names = load_yamnet_class_map(csv_file)
    assert names == ["Speech", "Screaming"]


def test_silence_gate_skips_detection() -> None:
    engine = DistressDecisionEngine(Settings(_env_file=None, rms_threshold=0.05))
    score, event = engine.evaluate(_frame(0.0, rms=0.001), {"Screaming": 0.99})
    assert score.is_silent is True
    assert score.is_hit is False
    assert event is None


def test_sliding_window_emits_confirmation_then_respects_cooldown() -> None:
    cfg = Settings(
        _env_file=None,
        score_threshold=0.45,
        immediate_escalation_threshold=0.90,
        window_size=4,
        required_hits=2,
        cooldown_seconds=30.0,
    )
    engine = DistressDecisionEngine(cfg)

    _, e1 = engine.evaluate(_frame(0.0), {"Screaming": 0.7})
    assert e1 is None

    _, e2 = engine.evaluate(_frame(0.5), {"Screaming": 0.7})
    assert isinstance(e2, ConfirmationRequest)
    assert e2.window_hits == 2

    # Cooldown suppresses immediate repeat
    engine.evaluate(_frame(1.0), {"Screaming": 0.75})
    _, e4 = engine.evaluate(_frame(1.5), {"Screaming": 0.75})
    assert e4 is None

    # After cooldown expires, events fire again (window already had hits from t=1.0, 1.5)
    _, e5 = engine.evaluate(_frame(35.0), {"Crying, sobbing": 0.8})
    assert isinstance(e5, ConfirmationRequest)


def test_immediate_escalation_on_high_confidence() -> None:
    cfg = Settings(
        _env_file=None,
        score_threshold=0.45,
        immediate_escalation_threshold=0.88,
        window_size=2,
        required_hits=1,
    )
    engine = DistressDecisionEngine(cfg)
    _, event = engine.evaluate(_frame(1.0), {"Screaming": 0.95, "Shout": 0.6})
    assert isinstance(event, EscalationEvent)
    assert event.confidence >= 0.88


def test_suppressor_reduces_false_positive_score() -> None:
    cfg = Settings(_env_file=None, suppressor_penalty=0.5, score_threshold=0.45)
    engine = DistressDecisionEngine(cfg)
    score = engine.score_frame(
        _frame(0.0),
        {"Shout": 0.55, "Music": 0.9, "Television": 0.85},
    )
    assert score.adjusted_score < score.raw_score
    assert score.is_hit is False
    assert len(score.suppressed_by) >= 1


def test_missing_class_map_raises_actionable_error(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="download_yamnet.py"):
        load_yamnet_class_map(tmp_path / "missing.csv")
