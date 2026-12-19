# CareLoop AI Modules — Test & Evaluation Report

**Date:** 2026-12-19
**Environment:** Windows, Python `3.11.3`, `numpy 2.1.3`, `scipy 1.16.0`, `tensorflow 2.19.0`, `pytest 9.2.0`

---

## 1. Automated Test Results (Executed)

| Module | Command | Result | Duration |
| --- | --- | --- | --- |
| **Module D — Voice Assistant** | `python -m pytest voice-assistant/tests -v` | **`11 passed`** | `0.37s` |
| **Distress Detection** | `python -m pytest distress-detection/tests -v` | **`17 passed`** | `1.94s` |
| **Total** | | **`28 passed, 0 failed`** | |

---

## 2. Demonstration Verification (Executed)

| Demo | Command | Result |
| --- | --- | --- |
| Module D English scripted mock | `python -m careloop_voice_assistant.demo.cli_demo --language en-IN` | **PASS** — create, list, update, complete, summary, JSON events |
| Module D Hindi scripted mock | `python -m careloop_voice_assistant.demo.cli_demo --language hi-IN` | **PASS** — Devanagari time parsing (`शाम 8 बजे`, `रात 9 बजे`), CRUD, summary |
| Module D Marathi scripted mock | `python -m careloop_voice_assistant.demo.cli_demo --language mr-IN` | **PASS** — Devanagari time parsing (`संध्याकाळी 8 वाजता`), CRUD, summary |
| Module D host wake-word example | `python voice-assistant/examples/host_integration_example.py` | **PASS** — multi-turn follow-up (`"7 AM"` → tomorrow 07:00 AM), 3 events emitted |
| Distress Detection 8s confirmation example | `python distress-detection/examples/host_integration_example.py` | **PASS** — `"I'm fine"` cancel, `"I need help"` immediate escalation, 8s timeout |

---

## 3. Pretrained Model Verification (Executed)
- **Model:** Google YAMNet TFLite (`distress-detection/models/yamnet.tflite`, `15,719.4 KB`, Apache 2.0)
- **Class Map:** `distress-detection/models/yamnet_class_map.csv` (`13.8 KB`, 521 AudioSet classes)
- **Missing labels:** `0` across all configured primary, secondary, and suppressor classes
- **CPU inference latency:** **`8.3 ms`** per 0.975s frame (`tf.lite.Interpreter` + XNNPACK)
- **Silence sanity check:** Top-1 class `Silence` (`1.0000`)

---

## 4. Known Untested Items (Honest Handover Disclosure)
1. **Module D live voice pipeline (`livekit_demo.py`):** Wired to LiveKit Agents + Sarvam AI STT/TTS + OpenAI-compatible LLM, **not executed live** in this environment because `LIVEKIT_*`, `SARVAM_API_KEY`, `LLM_API_KEY`, and `[livekit]` packages are not configured.
2. **Distress Detection real-audio benchmark (`scripts/evaluate_dataset.py`):** Ready to execute, **not run on real recordings** because no consented/licensed WAV clips are present in `test-data/`. No FP/FN/precision/recall metrics have been fabricated.
3. **Android on-device integration:** Kotlin/LiteRT porting is documented; no Android app code is included in this handover scope.
