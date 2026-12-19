# Distress Detection — Verification & Evaluation Report

> [!IMPORTANT]
> **Medical Disclaimer:** This module is an **assistive audio detector**, NOT a medically validated emergency diagnosis or guaranteed emergency-dispatch system. Actual caregiver notification and emergency communication belong to the host application.

## 1. Pretrained Model Verification (Executed)
- **Model:** Google YAMNet TFLite (`models/yamnet.tflite`, `15,719.4 KB` / ~15.3 MB)
- **Class Map:** Official AudioSet `yamnet_class_map.csv` (`13.8 KB`, **521 classes**)
- **License:** Apache 2.0 (Google TensorFlow Models / TF Hub YAMNet)
- **Runtime Verified:** `tensorflow 2.19.0` (`tf.lite.Interpreter` with XNNPACK CPU delegate)
- **Label Coverage Check:** `0` missing labels across all configured `PRIMARY_DISTRESS_LABELS`, `SECONDARY_DISTRESS_LABELS`, and `SUPPRESSOR_LABELS`.
- **Measured Inference Latency (single 0.975s frame on CPU):** **`8.3 ms`**
- **Sanity Check (zeros/silence frame):** Top-1 prediction `Silence (1.0000)`

## 2. Automated Test Suite (Executed)
- Command: `python -m pytest distress-detection/tests -v`
- Result: **`17 passed in 2.21s`**
- Coverage:
  - Audio chunk validation (sample rate, channels, empty, NaN/Inf)
  - Streaming overlapping frame buffer
  - Int16 PCM normalization, mono conversion, polyphase resampling, zero-padding
  - Official CSV class map loading & missing-model actionable error
  - Silence gate skipping model inference
  - Sliding window persistence & cooldown deduplication
  - Suppressor penalty reducing false-positive scores on `Music`/`Television`
  - Immediate escalation on high confidence
  - End-to-end `DistressDetectionPipeline` with deterministic stub classifier
  - Separate 8-second `ConfirmationStateMachine` (`"I'm fine"`, `"I need help"`, 8s timeout)

## 3. Real-Audio Evaluation Status (Pending Licensed Dataset)
No real consented/licensed WAV recordings are currently present under `test-data/positive/`, `test-data/negative/`, or `test-data/silence/`. Therefore, **false positives, false negatives, precision, recall, and F1 on real acoustic recordings are NOT fabricated or reported here.**

### How to Run Real-Audio Evaluation
Place real WAV/FLAC/OGG clips into:
- `test-data/positive/` (screaming, shouting, yelling, crying, sobbing, pain vocalisations)
- `test-data/negative/` (normal speech, TV, music, laughter, background noise)
- `test-data/silence/` (quiet ambient room recordings)

Then run:
```powershell
cd distress-detection
$env:PYTHONPATH = ".\src"
python scripts\evaluate_dataset.py --data-dir ..\test-data
```

## 4. Known Model Limitations
- YAMNet was trained on general AudioSet clips (mostly YouTube audio), not specifically on older-adult vocal acoustics.
- Loud TV dramas, movies, singing, or children playing can trigger primary distress labels; the decision engine mitigates these via `SUPPRESSOR_LABELS`, rolling windows, and the 8-second elder confirmation prompt.
- Quiet groaning, muffled crying behind closed doors, or distance/reverberation can reduce recall — threshold calibration in the target home environment is recommended before deployment.
- Real-world performance may vary by phone microphone placement and background noise.
