"""Error types for optional LLM operations."""
from __future__ import annotations


class LLMError(ValueError):
    """Base error for LLM adapter operations."""


class LLMUnavailableError(LLMError):
    """Raised when Agno or the selected model is unavailable."""


class LLMValidationError(LLMError):
    """Raised when a structured LLM response fails schema validation."""
