"""Audio input source helpers (WAV files, PCM buffers, optional live microphone)."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import numpy as np
import soundfile as sf

from careloop_distress.audio.preprocessing import frame_audio, resample_audio, to_mono
from careloop_distress.contracts.audio import AudioFrame


def iter_wav_frames(
    wav_path: str | Path,
    *,
    target_sample_rate: int = 16000,
    window_samples: int = 15600,
    hop_samples: int = 7800,
) -> Iterator[AudioFrame]:
    """Load a WAV/FLAC/OGG file, resample to 16 kHz mono, and yield :class:`AudioFrame` objects."""
    path = Path(wav_path)
    if not path.exists():
        raise FileNotFoundError(f"Audio file not found: {path}")

    data, orig_sr = sf.read(str(path), dtype="float32", always_2d=False)
    mono = to_mono(np.asarray(data, dtype=np.float32))
    resampled = resample_audio(mono, orig_sr, target_sample_rate)
    yield from frame_audio(
        resampled,
        target_sample_rate,
        window_samples=window_samples,
        hop_samples=hop_samples,
    )
