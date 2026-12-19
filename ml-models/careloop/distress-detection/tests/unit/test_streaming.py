"""Unit tests for streaming audio validation and chunk-by-chunk framing."""

import numpy as np
import pytest

from careloop_distress.audio.streaming import (
    InvalidAudioError,
    StreamingAudioBuffer,
    validate_audio_chunk,
)


def test_validate_audio_chunk_rejects_bad_inputs() -> None:
    with pytest.raises(InvalidAudioError, match="sample_rate"):
        validate_audio_chunk(np.zeros(100, dtype=np.float32), sample_rate=4000)

    with pytest.raises(InvalidAudioError, match="channels"):
        validate_audio_chunk(np.zeros((100, 3), dtype=np.float32), sample_rate=16000, channels=3)

    with pytest.raises(InvalidAudioError, match="empty"):
        validate_audio_chunk(np.zeros(0, dtype=np.float32), sample_rate=16000)

    with pytest.raises(InvalidAudioError, match="NaN"):
        bad = np.zeros(100, dtype=np.float32)
        bad[5] = np.nan
        validate_audio_chunk(bad, sample_rate=16000)


def test_streaming_buffer_emits_overlapping_frames() -> None:
    buf = StreamingAudioBuffer(target_sample_rate=16000, window_samples=15600, hop_samples=7800)

    # First 8000 samples: not yet a full frame
    assert buf.push_chunk(np.ones(8000, dtype=np.float32) * 0.1, sample_rate=16000) == []

    # Second 8000 samples (total 16000): emits 1 frame
    frames = buf.push_chunk(np.ones(8000, dtype=np.float32) * 0.1, sample_rate=16000)
    assert len(frames) == 1
    assert frames[0].samples.shape == (15600,)
    assert frames[0].frame_index == 0

    # Third 8000 samples: emits 1 more overlapping frame
    frames2 = buf.push_chunk(np.ones(8000, dtype=np.float32) * 0.1, sample_rate=16000)
    assert len(frames2) == 1
    assert frames2[0].frame_index == 1
