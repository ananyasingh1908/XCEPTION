# CareLoop Distress Detection Module

Independent, privacy-first Python component for detecting possible elder vocal distress (screaming, shouting, yelling, crying, sobbing, wailing, groaning, whimpering) using the **actual pretrained Google YAMNet TFLite model**.

> **Disclaimer:** Assistive detector only â€” NOT a medically validated emergency diagnosis.

## Verified Status
- **Real pretrained model downloaded & verified:** `models/yamnet.tflite` (15.7 MB, 521 AudioSet classes, `0` missing distress/suppressor labels, CPU inference successfully smoke-tested locally; latency not yet benchmarked).
- **Automated tests:** `17/17 passing` (`pytest`).
- **Real-audio dataset evaluation:** Script ready (`scripts/evaluate_dataset.py`); populate `test-data/` with consented/licensed clips to measure precision, recall, FP, FN, and F1.

## Quickstart

```powershell
cd distress-detection
$env:PYTHONPATH = ".\src"

# 1. Install core + dev dependencies (plus [tf] or [tflite] if not already installed)
pip install -e ".[dev]"

# 2. Download official pretrained YAMNet model + class map (already done if models/ is populated)
python scripts\download_yamnet.py

# 3. Run automated tests
python -m pytest -v

# 4. Run 8-second confirmation host integration example
python examples\host_integration_example.py

# 5. Analyze a real WAV file
python -m careloop_distress.demo.analyze_wav ..\test-data\positive\sample.wav

# 6. Evaluate a labelled WAV dataset (positive/, negative/, silence/)
python scripts\evaluate_dataset.py --data-dir ..\test-data
```

## Documentation
- Integration guide, schemas, Android LiteRT path & privacy notes: `../documentation/distress-detection-integration.md`
- Verification & evaluation report: `../documentation/distress-evaluation-report.md`
