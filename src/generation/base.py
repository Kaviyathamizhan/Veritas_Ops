"""Protocol and base definitions for LLM providers."""

from typing import Any, Dict, Optional, Protocol


class LLMProvider(Protocol):
    """Protocol for LLM inference providers."""

    @property
    def provider_name(self) -> str:
        """Provider identifier (e.g. 'groq', 'gemini', 'mock')."""
        ...

    @property
    def model_name(self) -> str:
        """Model identifier (e.g. 'llama-3.3-70b-versatile')."""
        ...

    def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.0,
    ) -> Dict[str, Any]:
        """
        Generate text completion from prompt.
        
        Returns:
            Dict containing:
                - 'content': str
                - 'prompt_tokens': int
                - 'completion_tokens': int
                - 'model': str
        """
        ...
