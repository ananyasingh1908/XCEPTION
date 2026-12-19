"""Tool-calling LLM adapter factory (OpenAI-compatible providers)."""

from __future__ import annotations

from typing import Any

from careloop_voice_assistant.config import Settings


def create_llm(settings: Settings) -> Any:
    """Create a LiveKit-compatible OpenAI/OpenAI-compatible tool-calling LLM instance.

    Supports OpenAI, Groq, Gemini OpenAI-compatible endpoints, or local vLLM/Ollama
    servers simply by changing ``LLM_BASE_URL``, ``LLM_MODEL``, and ``LLM_API_KEY``.

    Raises:
        ImportError: If ``livekit-plugins-openai`` is not installed.
        ValueError: If ``LLM_API_KEY`` is missing.
    """
    api_key = settings.require_llm_api_key()
    try:
        from livekit.plugins import openai  # type: ignore[import-not-found]
    except ImportError as exc:
        raise ImportError(
            "OpenAI plugin is not installed. Install with: "
            "pip install -e './voice-assistant[livekit]'"
        ) from exc

    return openai.LLM(
        model=settings.llm_model,
        api_key=api_key,
        base_url=settings.llm_base_url,
        temperature=settings.llm_temperature,
    )
