# CareLoop AI Modules — Overview

This repository contains **two completely independent Python AI modules** delivered for integration into the larger CareLoop elder-care Android application:

| Module | Directory | Package Name | Responsibility |
| --- | --- | --- | --- |
| **Module D — Multilingual Voice Assistant** | `voice-assistant/` | `careloop-voice-assistant` | Conversational reminders and daily tasks in English (`en-IN`), Hindi (`hi-IN`), and Marathi (`mr-IN`) using LiveKit Agents, Sarvam AI (STT/TTS), and a tool-calling LLM. |
| **Distress Detection Module** | `distress-detection/` | `careloop-distress-detection` | Audio-based detection of possible vocal distress (screaming, shouting, crying, sobbing, etc.) using pretrained YAMNet (`.tflite`) and a configurable decision engine with separate confirmation/escalation events. |

## Strict Independence & Scope
- Zero cross-imports between `voice-assistant/` and `distress-detection/`.
- Separate `pyproject.toml`, `.env.example`, `tests/`, and local demos.
- No caregiver dashboard, authentication system, or main application code is included.
- All integration contracts are framework-agnostic JSON schemas generated from Pydantic v2 models.

## Documentation Index
- [voice-assistant-integration.md](./voice-assistant-integration.md) — Module D API, tool & event contracts, and Android integration guide.
- [distress-detection-integration.md](./distress-detection-integration.md) — Audio input specs, YAMNet model setup, event schemas, and Android LiteRT notes.
- [handover-checklist.md](./handover-checklist.md) — Packaging, verification, and team handover checklist.
