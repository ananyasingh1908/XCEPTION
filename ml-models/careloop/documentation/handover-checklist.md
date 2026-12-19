# CareLoop Modules — Handover Checklist

## Packaging Commands
Each module builds and installs independently:

```powershell
# Module D — Voice Assistant
cd voice-assistant
python -m build   # produces dist/careloop_voice_assistant-0.1.0-py3-none-any.whl

# Distress Detection
cd ..\distress-detection
python -m build   # produces dist/careloop_distress_detection-0.1.0-py3-none-any.whl
```

## Pre-Handover Verification Checklist
- [ ] Unit and integration tests pass in `voice-assistant/` (`pytest`)
- [ ] Unit and integration tests pass in `distress-detection/` (`pytest`)
- [ ] No real `.env` files, API keys, or private test recordings are committed
- [ ] `.env.example` documents every required variable for both modules
- [ ] Real `yamnet.tflite` and `yamnet_class_map.csv` download steps verified on target machine
- [ ] Live voice smoke test run with real `LIVEKIT_*`, `SARVAM_API_KEY`, and `LLM_API_KEY`
- [ ] Android team receives JSON schemas via `ReminderEvent.model_json_schema()` and `DistressEvent.model_json_schema()`
- [ ] Known limitations communicated (no fake weights, no emergency dispatch guarantee, threshold calibration needed in target home acoustics)
