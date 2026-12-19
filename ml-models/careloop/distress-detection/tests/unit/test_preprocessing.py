"""Unit tests for audio preprocessing utilities."""

import numpy as np

from careloop_distress.audio.preprocessing import (
    compute_rms,
    frame_audio,
    normalize_waveform,
    preprocess_pcm_bytes,
    resample_audio,
    to_mono,
)


def test_to_mono_and_normalize_int16() -> None:
    stereo_int16 = np.array([[16384, -16384], [32767, 32767]], dtype=np.int16)
    norm = normalize_waveform(stereo_int16)
    mono = to_mono(norm)
    assert mono.shape == (2,)
    assert np.isclose(mono[0], 0.0, atol=1e-4)
    assert np.isclose(mono[1], 1.0, atol=1e-4)


def test_resample_and_frame_audio() -> None:
    sr = 32000
    tone = 0.2 * np.sin(2 * np.pi * 440 * np.arange(sr) / sr).astype(np.float32)
    resampled = resample_audio(tone, sr, 16000)
    assert abs(resampled.size - 16000) <= 2
    assert compute_rms(resampled) > 0.1

    frames = frame_audio(resampled, 16000, window_samples=15600, hop_samples=7800)
    assert len(frames) == 1
    assert frames[0].samples.shape == (15600,)


def test_short_clip_zero_padded() -> None:
    short = np.ones(4000, dtype=np.float32) * 0.1
    frames = frame_audio(short, 16000, window_samples=15600, hop_samples=7800)
    assert len(frames) == 1
    assert frames[0].samples.shape == (15600,)
    assert np.all(frames[0].samples[4000:] == 0.0)


def test_preprocess_pcm_bytes() -> None:
    samples = (np.ones(1600, dtype=np.int16) * 8000).tobytes()
    out = preprocess_pcm_bytes(samples, orig_sample_rate=16000, channels=1, target_sample_rate=16000)
    assert out.shape == (1600,)
    assert out.dtype == np.float32
    assert 0.2 < float(out[0]) < 0.3
