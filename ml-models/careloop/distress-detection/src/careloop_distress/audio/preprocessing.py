"""Audio preprocessing utilities for YAMNet (mono, 16 kHz, float32 [-1, 1], sliding frames)."""

from __future__ import annotations

from math import gcd

import numpy as np
from numpy.typing import NDArray
from scipy.signal import resample_poly

from careloop_distress.contracts.audio import AudioFrame


def to_mono(samples: NDArray[np.float32]) -> NDArray[np.float32]:
    """Convert 1D or 2D (samples, channels) waveform into mono float32."""
    arr = np.asarray(samples, dtype=np.float32)
    if arr.ndim == 1:
        return arr
    if arr.ndim == 2:
        return np.mean(arr, axis=1, dtype=np.float32)
    raise ValueError(f"Expected 1D or 2D audio array, got shape {arr.shape}.")


def normalize_waveform(samples: NDArray[np.float32]) -> NDArray[np.float32]:
    """Convert arbitrary integer or float waveform into float32 clipped to [-1.0, 1.0]."""
    arr = np.asarray(samples)
    if np.issubdtype(arr.dtype, np.integer):
        info = np.iinfo(arr.dtype)
        scale = float(max(abs(info.min), info.max))
        arr = arr.astype(np.float32) / scale
    else:
        arr = arr.astype(np.float32)
    return np.clip(arr, -1.0, 1.0)


def resample_audio(
    samples: NDArray[np.float32],
    orig_sample_rate: int,
    target_sample_rate: int = 16000,
) -> NDArray[np.float32]:
    """Polyphase-resample mono audio to ``target_sample_rate``."""
    if orig_sample_rate <= 0 or target_sample_rate <= 0:
        raise ValueError("Sample rates must be positive integers.")
    if orig_sample_rate == target_sample_rate:
        return samples.astype(np.float32, copy=False)
    factor = gcd(orig_sample_rate, target_sample_rate)
    up = target_sample_rate // factor
    down = orig_sample_rate // factor
    resampled = resample_poly(samples, up, down)
    return np.asarray(resampled, dtype=np.float32)


def compute_rms(samples: NDArray[np.float32]) -> float:
    """Compute root-mean-square energy of a waveform."""
    if samples.size == 0:
        return 0.0
    return float(np.sqrt(np.mean(np.square(samples, dtype=np.float64))))


def frame_audio(
    samples: NDArray[np.float32],
    sample_rate: int,
    *,
    window_samples: int = 15600,
    hop_samples: int = 7800,
    start_timestamp: float = 0.0,
) -> list[AudioFrame]:
    """Slice mono float32 audio into overlapping fixed-length :class:`AudioFrame` objects.

    Short clips shorter than ``window_samples`` are zero-padded to produce a single frame.
    """
    mono = to_mono(normalize_waveform(samples))
    if mono.size == 0:
        return []

    if mono.size < window_samples:
        padded = np.zeros(window_samples, dtype=np.float32)
        padded[: mono.size] = mono
        return [
            AudioFrame(
                samples=padded,
                sample_rate=sample_rate,
                timestamp_seconds=start_timestamp,
                rms=compute_rms(padded),
                frame_index=0,
            )
        ]

    frames: list[AudioFrame] = []
    idx = 0
    for start in range(0, mono.size - window_samples + 1, hop_samples):
        chunk = mono[start : start + window_samples]
        ts = start_timestamp + (start / float(sample_rate))
        frames.append(
            AudioFrame(
                samples=chunk,
                sample_rate=sample_rate,
                timestamp_seconds=round(ts, 4),
                rms=compute_rms(chunk),
                frame_index=idx,
            )
        )
        idx += 1
    return frames


def preprocess_pcm_bytes(
    pcm_bytes: bytes,
    orig_sample_rate: int = 16000,
    *,
    channels: int = 1,
    target_sample_rate: int = 16000,
) -> NDArray[np.float32]:
    """Convert raw 16-bit little-endian PCM bytes into normalized mono float32 at target rate."""
    if not pcm_bytes:
        return np.zeros(0, dtype=np.float32)
    raw = np.frombuffer(pcm_bytes, dtype=np.int16)
    if channels > 1:
        usable = (raw.size // channels) * channels
        raw = raw[:usable].reshape(-1, channels)
    mono = to_mono(normalize_waveform(raw))
    return resample_audio(mono, orig_sample_rate, target_sample_rate)
