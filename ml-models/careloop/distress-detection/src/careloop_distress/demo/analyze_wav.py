"""CLI demo: analyze a WAV audio file using real YAMNet TFLite and print JSON events."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from careloop_distress.audio.sources import iter_wav_frames
from careloop_distress.classifier.yamnet_tflite import YamnetTFLiteClassifier
from careloop_distress.config import get_settings
from careloop_distress.engine.decision import DistressDecisionEngine
from careloop_distress.escalation.handlers import LoggingEventHandler
from careloop_distress.logging_config import configure_logging
from careloop_distress.pipeline import DistressDetectionPipeline


def main() -> None:
    """Analyze a WAV file and print frame summary + emitted distress events."""
    settings = get_settings()
    configure_logging(settings.log_level)

    parser = argparse.ArgumentParser(
        description="Analyze a WAV file with CareLoop Distress Detection (YAMNet TFLite)."
    )
    parser.add_argument("wav_path", type=Path, help="Path to WAV/FLAC/OGG audio file")
    parser.add_argument("--model-path", type=Path, default=settings.model_path)
    parser.add_argument("--class-map-path", type=Path, default=settings.class_map_path)
    parser.add_argument("--score-threshold", type=float, default=settings.score_threshold)
    args = parser.parse_args()

    settings = settings.model_copy(update={"score_threshold": args.score_threshold})
    classifier = YamnetTFLiteClassifier(args.model_path, args.class_map_path)
    engine = DistressDecisionEngine(settings)
    handler = LoggingEventHandler(printer=lambda payload: print(f"[EVENT] {payload}"))
    pipeline = DistressDetectionPipeline(
        classifier,
        engine,
        confirmation_handler=handler,
        escalation_handler=handler,
    )

    frames = iter_wav_frames(
        args.wav_path,
        target_sample_rate=settings.sample_rate,
        window_samples=settings.window_samples,
        hop_samples=settings.hop_samples,
    )
    scores, events = pipeline.process_frames(frames)

    summary = {
        "file": str(args.wav_path),
        "frames_analyzed": len(scores),
        "silent_frames": sum(1 for s in scores if s.is_silent),
        "hit_frames": sum(1 for s in scores if s.is_hit),
        "max_adjusted_score": max((s.adjusted_score for s in scores), default=0.0),
        "events_emitted": len(events),
        "events": [event.model_dump(mode="json") for event in events],
    }
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
