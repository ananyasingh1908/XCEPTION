"""Evaluate CareLoop Distress Detection on labelled WAV clips in test-data/.

Directory layout expected:
    test-data/
    ├── positive/   # Real screaming, shouting, crying, sobbing, pain vocalisations
    ├── negative/   # Speech, TV, music, laughter, background noise
    └── silence/    # Optional quiet ambient recordings (counted as negatives)

Reports true positives, false positives, true negatives, false negatives,
precision, recall, F1, and per-frame inference latency.
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from careloop_distress.audio.sources import iter_wav_frames
from careloop_distress.classifier.yamnet_tflite import YamnetTFLiteClassifier
from careloop_distress.config import get_settings
from careloop_distress.engine.decision import DistressDecisionEngine


def _collect_audio(folder: Path) -> list[Path]:
    if not folder.exists():
        return []
    exts = {".wav", ".flac", ".ogg"}
    return sorted(p for p in folder.rglob("*") if p.suffix.lower() in exts)


def main() -> int:
    settings = get_settings()
    parser = argparse.ArgumentParser(description="Evaluate Distress Detection on WAV dataset.")
    parser.add_argument("--data-dir", type=Path, default=Path("../test-data"))
    parser.add_argument("--model-path", type=Path, default=settings.model_path)
    parser.add_argument("--class-map-path", type=Path, default=settings.class_map_path)
    parser.add_argument("--score-threshold", type=float, default=settings.score_threshold)
    args = parser.parse_args()

    positives = _collect_audio(args.data_dir / "positive")
    negatives = _collect_audio(args.data_dir / "negative") + _collect_audio(args.data_dir / "silence")

    if not positives and not negatives:
        print(
            f"No WAV/FLAC/OGG files found under {args.data_dir.resolve()}.\n"
            "Add consented or licensed test recordings into positive/, negative/, and silence/."
        )
        return 0

    settings = settings.model_copy(update={"score_threshold": args.score_threshold})
    classifier = YamnetTFLiteClassifier(args.model_path, args.class_map_path)
    engine = DistressDecisionEngine(settings)

    tp = fp = tn = fn = 0
    latencies_ms: list[float] = []
    details: list[dict[str, object]] = []

    for label, paths in ((True, positives), (False, negatives)):
        for clip in paths:
            engine.reset()
            detected = False
            max_score = 0.0
            top_sound: str | None = None
            first_event_time: float | None = None

            for frame in iter_wav_frames(
                clip,
                target_sample_rate=settings.sample_rate,
                window_samples=settings.window_samples,
                hop_samples=settings.hop_samples,
            ):
                if frame.rms < engine.rms_threshold:
                    engine.evaluate(frame, {})
                    continue
                t0 = time.perf_counter()
                scores = classifier.classify(frame)
                latencies_ms.append((time.perf_counter() - t0) * 1000.0)
                det, event = engine.evaluate(frame, scores)
                if det.adjusted_score > max_score:
                    max_score = det.adjusted_score
                    top_sound = det.matched_labels[0].label if det.matched_labels else None
                if event is not None and not detected:
                    detected = True
                    first_event_time = event.audio_timestamp_seconds

            if label and detected:
                tp += 1
            elif label and not detected:
                fn += 1
            elif not label and detected:
                fp += 1
            else:
                tn += 1

            details.append(
                {
                    "clip": str(clip),
                    "expected_distress": label,
                    "detected": detected,
                    "max_adjusted_score": round(max_score, 4),
                    "top_sound": top_sound,
                    "first_event_at_seconds": first_event_time,
                }
            )

    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0

    report = {
        "counts": {"positive": len(positives), "negative": len(negatives)},
        "confusion_matrix": {"tp": tp, "fp": fp, "tn": tn, "fn": fn},
        "metrics": {
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "f1": round(f1, 4),
            "mean_inference_ms": round(sum(latencies_ms) / len(latencies_ms), 2) if latencies_ms else 0.0,
            "max_inference_ms": round(max(latencies_ms), 2) if latencies_ms else 0.0,
        },
        "clips": details,
    }
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
