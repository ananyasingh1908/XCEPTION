"""Audio classifier interfaces and YAMNet TFLite implementation."""

from careloop_distress.classifier.base import AudioClassifier
from careloop_distress.classifier.labels import (
    PRIMARY_DISTRESS_LABELS,
    SECONDARY_DISTRESS_LABELS,
    SUPPRESSOR_LABELS,
    load_yamnet_class_map,
)
from careloop_distress.classifier.yamnet_tflite import YamnetTFLiteClassifier

__all__ = [
    "AudioClassifier",
    "PRIMARY_DISTRESS_LABELS",
    "SECONDARY_DISTRESS_LABELS",
    "SUPPRESSOR_LABELS",
    "YamnetTFLiteClassifier",
    "load_yamnet_class_map",
]
