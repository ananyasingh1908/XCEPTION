"""Streaming chunk-by-chunk audio validation and framing buffer (privacy-first: in-memory only)."""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from careloop_distress.audio.preprocessing import (
    compute_rms,
    normalize_waveform,
    resample_audio,
    to_mono,
)
from careloop_distress.contracts.audio import AudioFrame


class InvalidAudioError(ValueError):
    """Raised when an incoming audio chunk fails format, rate, or channel validation."""


def validate_audio_chunk(
    samples: NDArray[np.generic],
    sample_rate: int,
    *,
    channels: int = 1,
) -> NDArray[np.float32]:
    """Validate sample rate, channels, and waveform values; return normalized 1D float32."""
    if not isinstance(sample_rate, int) or sample_rate < 8000 or sample_rate > 48000:
        raise InvalidAudioError(
            f"Unsupported sample_rate={sample_rate}. Expected integer between 8000 and 48000 Hz."
        )
    if channels not in (1, 2):
        raise InvalidAudioError(f"Unsupported channels={channels}. Expected 1 (mono) or 2 (stereo).")

    arr = np.asarray(samples)
    if arr.size == 0:
        raise InvalidAudioError("Audio chunk is empty.")
    if arr.ndim not in (1, 2):
        raise InvalidAudioError(f"Expected 1D or 2D audio array, got {arr.ndim}D shape {arr.shape}.")
    if arr.ndim == 2 and arr.shape[1] != channels:
        raise InvalidAudioError(
            f"Channel mismatch: declared channels={channels}, got array shape {arr.shape}."
        )
    if not np.isfinite(arr.astype(np.float64)).all():
        raise InvalidAudioError("Audio chunk contains NaN or Inf values.")

    return to_mono(normalize_waveform(arr))


class StreamingAudioBuffer:
    """In-memory sliding buffer turning arbitrary incoming chunks into YAMNet-sized frames.

    Does NOT store or upload raw audio recordings.
    """

    def __init__(
        self,
        *,
        target_sample_rate: int = 16000,
        window_samples: int = 15600,
        hop_samples: int = 7800,
    ) -> None:
        self.target_sample_rate = target_sample_rate
        self.window_samples = window_samples
        self.hop_samples = hop_samples
        self._buffer = np.zeros(0, dtype=np.float32)
        self._total_samples_consumed = 0
        self._next_frame_index = 0

    def push_chunk(
        self,
        samples: NDArray[np.generic],
        sample_rate: int,
        *,
        channels: int = 1,
    ) -> list[AudioFrame]:
        """Validate, resample, append a chunk, and emit any complete overlapping frames."""
        mono = validate_audio_chunk(samples, sample_rate, channels=channels)
        resampled = resample_audio(mono, sample_rate, self.target_sample_rate)
        self._buffer = np.concatenate([self._buffer, resampled])

        frames: list[AudioFrame] = []
        while self._buffer.size >= self.window_samples:
            window = self._buffer[: self.window_samples].copy()
            ts = self._total_samples_consumed / float(self.target_sample_rate)
            frames.append(
                AudioFrame(
                    samples=window,
                    sample_rate=self.target_sample_rate,
                    timestamp_seconds=round(ts, 4),
                    rms=compute_rms(window),
                    frame_index=self._next_frame_index,
                )
            )
            self._next_frame_index += 1
            self._buffer = self._buffer[self.hop_samples :]
            self._total_samples_consumed += self.hop_samples
        return frames

    def reset(self) -> None:
        """Clear buffered audio samples from memory."""
        self._buffer = np.zeros(0, dtype=np.float32)
        self._total_samples_consumed = 0
        self._next_frame_index = 0
