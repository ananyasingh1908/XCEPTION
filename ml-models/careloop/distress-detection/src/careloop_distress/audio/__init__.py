"""Audio preprocessing, validation, streaming, and source exports."""

from careloop_distress.audio.preprocessing import (
    compute_rms,
    frame_audio,
    normalize_waveform,
    preprocess_pcm_bytes,
    resample_audio,
    to_mono,
)
from careloop_distress.audio.sources import iter_wav_frames
from careloop_distress.audio.streaming import (
    InvalidAudioError,
    StreamingAudioBuffer,
    validate_audio_chunk,
)

__all__ = [
    "InvalidAudioError",
    "StreamingAudioBuffer",
    "compute_rms",
    "frame_audio",
    "iter_wav_frames",
    "normalize_waveform",
    "preprocess_pcm_bytes",
    "resample_audio",
    "to_mono",
    "validate_audio_chunk",
]
