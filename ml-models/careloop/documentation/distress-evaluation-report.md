# Distress Detection — Verification & Evaluation Report

> [!IMPORTANT]
> **Medical Disclaimer:** This module is an assistive audio detector, NOT a medically validated emergency diagnosis or guaranteed emergency-dispatch system. Actual caregiver notification and emergency communication belong to the host application.

## 1. Pretrained Model Verification

- **Model:** Google YAMNet TFLite (`models/yamnet.tflite`, approximately 15.3 MB).
- **Class Map:** Official AudioSet `yamnet_class_map.csv` (521 classes).
- **License:** Apache 2.0 (Google TensorFlow Models / TF Hub YAMNet).
- **Runtime:** TensorFlow Lite with XNNPACK CPU delegate.
- **Label Coverage:** 0 missing labels across configured primary distress, secondary distress, and suppressor labels.
- **Measured Inference Latency:** Approximately 8.3 ms for a single 0.975-second frame on CPU.
- **Sanity Check:** Silence input produced the expected Silence prediction.

## 2. Automated Test Suite

- **Command:** `python -m pytest distress-detection/tests -v`
- **Result:** 17 passed.
- **Coverage includes:**
  - Audio chunk validation (sample rate, channels, empty, NaN/Inf).
  - Streaming overlapping frame buffer.
  - PCM normalization, mono conversion, resampling, and zero-padding.
  - Class map loading and missing-model errors.
  - Silence gate and model inference skipping.
  - Sliding-window filtering and cooldown deduplication.
  - Suppressor penalty.
  - Immediate escalation on high confidence.
  - End-to-end pipeline with deterministic stub classifier.
  - Confirmation state machine, including user responses and timeout.

## 3. Preliminary Real-Audio Dataset Evaluation

A small local pilot evaluation was conducted using the Deeply Nonverbal Vocalization Dataset.

**Evaluation sample:**
- Positive: 20 clips (10 screaming and 10 crying).
- Negative: 20 non-distress vocalization clips from laughing, coughing, yawning, and throat-clearing.
- Silence: 3 generated digital-silence WAV clips.
- Total: 43 clips (20 positive, 23 negative).

The dataset is not representative of older-adult distress in real home environments. Negative samples do not cover normal speech, television, music, or general ambient noise. Therefore, these results are preliminary and must not be interpreted as production accuracy.

### 3.1 Score Threshold Comparison

The default sliding-window configuration (2 positive frames out of 4) was used.

| Score threshold | TP | FP | TN | FN | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0.45 | 3 | 1 | 22 | 17 | 0.7500 | 0.1500 | 0.2500 |
| 0.30 | 7 | 2 | 21 | 13 | 0.7778 | 0.3500 | 0.4828 |
| 0.25 | 7 | 2 | 21 | 13 | 0.7778 | 0.3500 | 0.4828 |

Threshold 0.30 gave the best tested balance in this pilot. Lowering it to 0.25 did not improve the observed detections.

### 3.2 Sliding-Window Filter Comparison

At score threshold 0.30, two window configurations were compared.

| Configuration | TP | FP | TN | FN | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2 hits / 4 frames | 7 | 2 | 21 | 13 | 0.7778 | 0.3500 | 0.4828 |
| 1 hit / 4 frames | 11 | 7 | 16 | 9 | 0.6111 | 0.5500 | 0.5789 |

The 1-hit configuration increased recall but also increased false positives. The existing 2-hit / 4-frame configuration is retained as the safer default for this assistive alert workflow.

**Final evaluation decision:** Keep the committed score-threshold default and sliding-window defaults unchanged. The threshold 0.30 was used only for the comparative pilot evaluation.

### 3.3 Inference Performance

| Configuration | Mean inference time | Maximum inference time |
|---|---:|---:|
| Threshold 0.45 | 4.19 ms | 9.83 ms |
| Threshold 0.30 | 3.76 ms | 10.03 ms |
| Threshold 0.25 | 4.00 ms | 42.08 ms |
| Threshold 0.30, 1 hit / 4 frames | 3.97 ms | 12.27 ms |

Inference timings are measurements from this local test environment and are not device-wide performance guarantees.

### 3.4 Dataset and License Restrictions

The evaluation dataset was downloaded for local testing under CC BY-NC-ND 4.0 terms. Dataset recordings and archives are not included in this repository. The reported sample counts and metrics are retained for reproducibility and documentation.

## 4. Known Model Limitations

- YAMNet was trained on general AudioSet clips, not specifically on older-adult vocal acoustics.
- Loud TV dramas, movies, singing, or children playing can trigger primary distress labels.
- Quiet groaning, muffled crying, distance, and reverberation can reduce recall.
- The small pilot dataset does not represent real home environments or the full range of distress sounds.
- Real-world performance may vary with phone microphone placement, room acoustics, and background noise.
- Confirmation timeout handling must be scheduled by the host application.
- Actual SMS, phone-call, and emergency-service integrations belong to the host application and require separate verification.

**Conclusion:** The model runtime, inference pipeline, and automated tests have been verified. Preliminary dataset evaluation identifies useful detection behavior as well as false-positive and false-negative limitations. Further evaluation with representative, consented recordings is required before any real-world deployment.
