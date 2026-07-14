"""Shared Groq LLM client factory for all HackFlow v2 modules.

Uses the existing GROQ_API_KEY environment variable and model definitions
from src.settings.Settings.
"""

from __future__ import annotations

import logging
from functools import lru_cache
from typing import Any, Optional

from src.settings import Settings

logger = logging.getLogger(__name__)


@lru_cache(maxsize=4)
def _build_groq_client(model: str, temperature: float, api_key: str) -> Any:
    """Build and cache a ChatGroq instance.

    Cached by (model, temperature, api_key) tuple to avoid creating
    duplicate clients for the same configuration.
    """
    from langchain_groq import ChatGroq

    return ChatGroq(
        model=model,
        temperature=temperature,
        api_key=api_key,
    )


def get_groq_client(
    model: Optional[str] = None,
    temperature: float = 0.1,
) -> Any:
    """Get a configured Groq ChatModel instance.

    Args:
        model: Model name. Defaults to Settings.MODEL_HEAVYWEIGHT ("qwen/qwen3-32b").
        temperature: Sampling temperature. Use 0.0-0.1 for deterministic outputs,
                     0.3 for conversational copilot.

    Returns:
        A ChatGroq instance ready for .invoke() calls.

    Raises:
        ValueError: If GROQ_API_KEY is not configured.
    """
    settings = Settings()

    if not settings.GROQ_API_KEY:
        raise ValueError(
            "GROQ_API_KEY is not set. Configure it in .env or environment variables."
        )

    model = model or settings.MODEL_HEAVYWEIGHT
    return _build_groq_client(model, temperature, settings.GROQ_API_KEY)


def get_lightweight_client(temperature: float = 0.0) -> Any:
    """Convenience wrapper to get the lightweight (fast) model."""
    settings = Settings()
    return get_groq_client(model=settings.MODEL_LIGHTWEIGHT, temperature=temperature)


def invoke_llm_json(
    model: str,
    system_prompt: str,
    user_message: str,
    temperature: float = 0.1,
    max_tokens: int = 4096,
) -> str:
    """Invoke a Groq model and return the raw response content string.

    This is the lowest-level call used by all modules. Callers are responsible
    for parsing and validating the JSON output.

    Args:
        model: Groq model name.
        system_prompt: System message content.
        user_message: User message content.
        temperature: Sampling temperature.
        max_tokens: Maximum tokens in response.

    Returns:
        The raw string content of the LLM response.

    Raises:
        Exception: Propagates any Groq API errors to callers for module-specific handling.
    """
    client = get_groq_client(model=model, temperature=temperature)
    try:
        client = client.bind(response_format={"type": "json_object"})
    except Exception as e:
        logger.warning("Could not bind response_format to Groq client: %s", e)

    from langchain_core.messages import SystemMessage, HumanMessage

    messages = [
        SystemMessage(content=system_prompt),
        HumanMessage(content=user_message),
    ]

    response = client.invoke(messages)
    content = getattr(response, "content", str(response))

    if not content or not content.strip():
        raise ValueError("LLM returned empty response")

    return content.strip()


__all__ = [
    "get_groq_client",
    "get_lightweight_client",
    "invoke_llm_json",
]
