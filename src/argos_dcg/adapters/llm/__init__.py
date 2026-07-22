"""Structured LLM provider adapters."""

from argos_dcg.adapters.llm.anthropic import AnthropicAdapter
from argos_dcg.adapters.llm.gemini import GeminiAdapter
from argos_dcg.adapters.llm.ollama import OllamaAdapter
from argos_dcg.adapters.llm.openai_compatible import (
    OpenAIAdapter,
    OpenRouterAdapter,
    VLLMAdapter,
    XAIAdapter,
)

__all__ = [
    "AnthropicAdapter",
    "GeminiAdapter",
    "OllamaAdapter",
    "OpenAIAdapter",
    "OpenRouterAdapter",
    "VLLMAdapter",
    "XAIAdapter",
]
