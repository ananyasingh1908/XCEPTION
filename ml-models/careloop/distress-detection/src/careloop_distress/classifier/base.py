"""Abstract classifier interface so YAMNet can be mocked cleanly in tests."""

from __future__ import annotations

from abc import ABC, abstractmethod

from careloop_distress.contracts.audio import AudioFrame


class AudioClassifier(ABC):
    """Maps a normalized :class:`AudioFrame` to ``{label_name: probability}``."""

    @abstractmethod
    def classify(self, frame: AudioFrame) -> dict[str, float]:
        """Return class probability scores in ``[0.0, 1.0]`` keyed by AudioSet display name."""
