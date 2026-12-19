"""Audio frame contracts passed between sources, preprocessors, and classifiers."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray


@dataclass(frozen=True)
class AudioFrame:
    """Normalized mono float32 audio frame ready for YAMNet classification."""

    samples: NDArray[np.float32]
    sample_rate: int
    timestamp_seconds: float
    rms: float
    frame_index: int = 0
