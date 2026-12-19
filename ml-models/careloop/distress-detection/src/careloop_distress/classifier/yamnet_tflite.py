"""Pretrained YAMNet TFLite inference adapter (supports LiteRT, tflite-runtime, or TensorFlow)."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import numpy as np

from careloop_distress.classifier.base import AudioClassifier
from careloop_distress.classifier.labels import load_yamnet_class_map
from careloop_distress.contracts.audio import AudioFrame

logger = logging.getLogger(__name__)


def _load_tflite_interpreter(model_path: Path) -> Any:
    """Load a TFLite Interpreter using the lightest available runtime."""
    errors: list[str] = []

    try:
        from ai_edge_litert.interpreter import Interpreter  # type: ignore[import-not-found]

        logger.info("Using ai-edge-litert runtime for %s", model_path)
        return Interpreter(model_path=str(model_path))
    except ImportError as exc:
        errors.append(f"ai-edge-litert: {exc}")

    try:
        from tflite_runtime.interpreter import Interpreter  # type: ignore[import-not-found]

        logger.info("Using tflite-runtime for %s", model_path)
        return Interpreter(model_path=str(model_path))
    except ImportError as exc:
        errors.append(f"tflite-runtime: {exc}")

    try:
        import tensorflow as tf  # type: ignore[import-not-found]

        logger.info("Using tensorflow.lite runtime for %s", model_path)
        return tf.lite.Interpreter(model_path=str(model_path))
    except ImportError as exc:
        errors.append(f"tensorflow: {exc}")

    raise ImportError(
        "No TFLite runtime is installed. Install one of:\n"
        "  pip install -e './distress-detection[tflite]'  (recommended LiteRT)\n"
        "  pip install -e './distress-detection[tf]'      (TensorFlow fallback)\n"
        f"Import details: {'; '.join(errors)}"
    )


class YamnetTFLiteClassifier(AudioClassifier):
    """Runs real pretrained YAMNet ``.tflite`` inference on 16 kHz mono :class:`AudioFrame`."""

    def __init__(
        self,
        model_path: str | Path,
        class_map_path: str | Path,
    ) -> None:
        self.model_path = Path(model_path)
        self.class_map_path = Path(class_map_path)

        if not self.model_path.exists():
            raise FileNotFoundError(
                f"YAMNet TFLite model not found at {self.model_path}. "
                "Download the real pretrained model using: python scripts/download_yamnet.py"
            )

        self.class_names = load_yamnet_class_map(self.class_map_path)
        self._interpreter = _load_tflite_interpreter(self.model_path)
        self._input_details = self._interpreter.get_input_details()
        self._output_details = self._interpreter.get_output_details()
        self._input_index = self._input_details[0]["index"]
        self._output_index = self._output_details[0]["index"]
        self._interpreter.allocate_tensors()

    def classify(self, frame: AudioFrame) -> dict[str, float]:
        """Classify a single normalized 16 kHz mono waveform frame."""
        waveform = np.asarray(frame.samples, dtype=np.float32)
        expected_shape = tuple(self._input_details[0]["shape"])

        if len(expected_shape) == 1:
            input_tensor = waveform
            if expected_shape[0] > 0 and waveform.size != expected_shape[0]:
                self._interpreter.resize_tensor_input(self._input_index, [waveform.size])
                self._interpreter.allocate_tensors()
        elif len(expected_shape) == 2:
            input_tensor = np.expand_dims(waveform, axis=0)
        else:
            raise ValueError(f"Unsupported YAMNet input tensor shape: {expected_shape}")

        self._interpreter.set_tensor(self._input_index, input_tensor)
        self._interpreter.invoke()
        raw_output = self._interpreter.get_tensor(self._output_index)

        # YAMNet outputs shape (num_patches, 521); take mean across patches.
        scores = np.mean(raw_output, axis=0) if raw_output.ndim == 2 else np.asarray(raw_output)
        if scores.size != len(self.class_names):
            raise ValueError(
                f"Model output size ({scores.size}) does not match class map "
                f"({len(self.class_names)} entries)."
            )

        return {
            label: float(scores[idx])
            for idx, label in enumerate(self.class_names)
        }
