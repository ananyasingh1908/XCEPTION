# CareLoop Module D — Multilingual Voice Assistant

Independent, reusable Python module that helps elderly users manage daily tasks, reminders, and simple conversations in **English (`en-IN`)**, **Hindi (`hi-IN`)**, and **Marathi (`mr-IN`)**.

## Capabilities & Honest Status
- **Verified offline (no API credentials needed):**
  - Persistent SQLite reminder engine (`create_reminder`, `get_reminders`, `update_reminder`, `delete_reminder`, `mark_completed`, `snooze_reminder`, `daily_summary`)
  - Date/time validation and clarification prompts (never claims saved unless persisted)
  - Multilingual intent recognition & follow-up session context (`ConversationEngine`)
  - Wake-word-ready host interface (`CareLoopVoiceAssistantHost`, `WakeWordActivationRequest`)
  - Scripted & interactive **mock mode** CLI demo + integration example
  - Automated `pytest` suite (**11/11 passing**)
- **Wired via adapters (requires live API keys & `[livekit]` extras to execute):**
  - LiveKit Agents voice session (`livekit_demo.py`)
  - Sarvam AI STT & TTS (`en-IN`, `hi-IN`, `mr-IN`)
  - OpenAI-compatible tool-calling LLM

## Quickstart (Mock Mode — No API Keys Required)

```powershell
cd voice-assistant
pip install -r requirements.txt
pip install -e ".[dev]"

# Run automated tests
pytest -v

# Scripted demo in English, Hindi, or Marathi
python -m careloop_voice_assistant.demo.cli_demo --language en-IN
python -m careloop_voice_assistant.demo.cli_demo --language hi-IN
python -m careloop_voice_assistant.demo.cli_demo --language mr-IN

# Interactive mock conversation REPL (persists to SQLite)
python -m careloop_voice_assistant.demo.cli_demo --interactive --language en-IN

# Host wake-word integration example
python examples\host_integration_example.py
```

## Live Voice Mode (LiveKit + Sarvam AI + LLM)

1. Install LiveKit extras:
   ```powershell
   pip install -e ".[livekit]"
   ```
2. Copy `.env.example` to `.env` and populate:
   - `LIVEKIT_URL`, `LIVEKIT_API_KEY`, `LIVEKIT_API_SECRET`
   - `SARVAM_API_KEY`
   - `LLM_API_KEY`, `LLM_BASE_URL`, `LLM_MODEL`
3. Start the LiveKit worker:
   ```powershell
   python -m careloop_voice_assistant.demo.livekit_demo console
   ```

## Public Interface
- `CareLoopVoiceAssistantHost`: Host-app entry point invoked after local wake-word detection.
- `TaskService`: Standalone reminder service (swap `SqliteTaskRepository` with any `TaskRepository`).
- `ConversationEngine`: Intent parsing & multi-turn session state separated from storage.
- `ReminderToolAdapter`: Framework-agnostic JSON tool wrapper for any LLM agent.

Full input/output schemas and Android integration notes are in `../documentation/voice-assistant-integration.md`.
