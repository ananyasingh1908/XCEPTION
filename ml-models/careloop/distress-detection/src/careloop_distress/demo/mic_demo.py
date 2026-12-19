"""Optional live microphone demo using ``sounddevice`` and real YAMNet TFLite."""

from __future__ import annotations

import argparse
import time
from pathlib import Path

import numpy as np

from careloop_distress.audio.preprocessing import compute_rms
from careloop_distress.classifier.yamnet_tflite import YamnetTFLiteClassifier
from careloop_distress.config import get_settings
from careloop_distress.contracts.audio import AudioFrame
from careloop_distress.engine.decision import DistressDecisionEngine
from careloop_distress.escalation.handlers import LoggingEventHandler
from careloop_distress.logging_config import configure_logging
from careloop_distress.pipeline import DistressDetectionPipeline


def main() -> None:
    """Stream audio from the default microphone and evaluate distress events live."""
    settings = get_settings()
    configure_logging(settings.log_level)

    try:
        import sounddevice as sd  # type: ignore[import-not-found]
    except ImportError as exc:
        raise ImportError(
            "sounddevice is not installed. Install with: "
            "pip install -e './distress-detection[mic]'"
        ) from exc

    parser = argparse.ArgumentParser(description="Live microphone demo for Distress Detection.")
    parser.add_argument("--model-path", type=Path, default=settings.model_path)
    parser.add_argument("--class-map-path", type=Path, default=settings.class_map_path)
    args = parser.parse_args()

    classifier = YamnetTFLiteClassifier(args.model_path, args.class_map_path)
    engine = DistressDecisionEngine(settings)
    handler = LoggingEventHandler(printer=lambda payload: print(f"[EVENT] {payload}"))
    pipeline = DistressDetectionPipeline(
        classifier,
        engine,
        confirmation_handler=handler,
        escalation_handler=handler,
    )

    ring = np.zeros(settings.window_samples, dtype=np.float32)
    start_time = time.monotonic()
    frame_idx = 0

    print("Listening on default microphone (Press Ctrl+C to stop)...")
    with sd.InputStream(
        samplerate=settings.sample_rate,
        channels=1,
        dtype="float32",
        blocksize=settings.hop_samples,
    ) as stream:
        try:
            while True:
                data, _ = stream.read(settings.hop_samples)
                chunk = np.asarray(data[:, 0], dtype=np.float32)
                ring = np.roll(ring, -chunk.size)
                ring[-chunk.size :] = chunk
                frame = AudioFrame(
                    samples=ring.copy(),
                    sample_rate=settings.sample_rate,
                    timestamp_seconds=round(time.monotonic() - start_time, 3),
                    rms=compute_rms(ring),
                    frame_index=frame_idx,
                )
                pipeline.process_frame(frame)
                frame_idx += 1
        except KeyboardInterrupt:
            print("\nStopped microphone monitoring.")


if __name__ == "__main__":
    main()
