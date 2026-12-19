# Distress Detection — Integration Guide

## 1. Input Audio Contract
- **Format:** Mono waveform normalized to `float32` in `[-1.0, 1.0]` (or 16-bit PCM bytes via `preprocess_pcm_bytes`).
- **Sample Rate:** `16,000 Hz` (other rates are automatically resampled; validated range `8000–48000 Hz`, `1` or `2` channels).
- **Window / Hop:** `15,600` samples (~0.975s) window with `7,800` samples (~0.487s) hop.
- **Streaming API:** Use `StreamingAudioBuffer.push_chunk(samples, sample_rate, channels=...)` for chunk-by-chunk inference.
- **Privacy by Default:** Raw audio is processed in-memory only — never saved to disk or uploaded.

## 2. Structured Event Contract
Every emitted event includes:
- `event_type`: `distress.confirmation_requested` | `distress.escalation_triggered` | `distress.confirmation_cancelled`
- `distress_detected`: `bool`
- `detected_sound`: top matched AudioSet label (e.g., `"Screaming"`, `"Crying, sobbing"`)
- `model_score`: raw YAMNet probability for `detected_sound`
- `timestamp`: UTC ISO-8601 timestamp
- `confidence`: suppressor-adjusted decision score (`0.0–1.0`)
- `window_hits`, `window_size`, `matched_labels`, `suppressed_by`, `reason`

### Example JSON Payload
```json
{
  "event_id": "uuid",
  "event_type": "distress.confirmation_requested",
  "distress_detected": true,
  "detected_sound": "Screaming",
  "model_score": 0.78,
  "timestamp": "2026-12-19T13:35:12+00:00",
  "audio_timestamp_seconds": 2.5,
  "severity": "possible",
  "confidence": 0.78,
  "matched_labels": [
    {"label": "Screaming", "score": 0.78, "category": "primary"}
  ],
  "suppressed_by": [],
  "window_hits": 2,
  "window_size": 4,
  "confirmation_timeout_seconds": 8.0,
  "reason": "Possible vocal distress detected across sliding window; confirm with elder."
}
```

## 3. Separate 8-Second Emergency Confirmation Component
Use `ConfirmationStateMachine(timeout_seconds=8.0)`:
- `trigger_possible_distress(event)` → enters `PENDING_CONFIRMATION` (8s window)
- `respond_fine()` (`"I'm fine"`) → cancels alert (`ConfirmationCancelledEvent`)
- `respond_need_help()` (`"I need help"`) → immediate `EscalationEvent`
- `check_timeout()` → after 8s with no response, emits `EscalationEvent`

The host application displays the prompt UI and owns caregiver notifications / emergency calling.

## 4. Genuine Android Mobile Inference Path
Python code is **not** assumed to run directly inside Android. Recommended integration:
1. Reuse the **exact same `models/yamnet.tflite`** (15.7 MB, Apache 2.0) and `models/yamnet_class_map.csv` inside Android using **Google LiteRT / TensorFlow Lite** (`org.tensorflow:tensorflow-lite` or `com.google.ai.edge.litert:litert`).
2. Feed 16 kHz mono PCM `float32` buffers (15,600 samples) into the TFLite interpreter — the model outputs `(num_patches, 521)` probabilities.
3. Port the lightweight, dependency-free decision logic (`engine/decision.py`, `engine/filters.py`) and 8s confirmation state machine (`escalation/confirmation_state.py`) to Kotlin using our JSON schemas as the contract.
4. Alternative: Run this Python module as an edge/LAN microservice receiving 16 kHz PCM chunks and emitting `DistressEvent` JSON over callbacks or `WebhookEscalationHandler`.

## 5. Model Setup & Licensing
- **Model:** Google YAMNet (`yamnet.tflite`) & AudioSet class map (`yamnet_class_map.csv`) — **Apache 2.0 License**.
- **Download script:** `python scripts/download_yamnet.py`
- **Fallback manual source:** Kaggle Models (`google/yamnet/tfLite/tflite`).
- **Evaluation report & limitations:** See [distress-evaluation-report.md](./distress-evaluation-report.md).
