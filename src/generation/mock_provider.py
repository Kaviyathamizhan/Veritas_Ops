"""Deterministic Mock LLM Provider for offline testing and verification."""

import re
from typing import Any, Dict, Optional

from src.generation.prompts import SYSTEM_PROMPT
from src.utils.logging import get_logger

logger = get_logger("generation.mock")

UNANSWERABLE_PATTERNS = [
    r"cuda",
    r"matrix multiplication",
    r"kubernetes",
    r"autoscaler",
    r"solidity",
    r"ethereum",
    r"vue\.js",
    r"webassembly",
    r"training loss",
    r"foundational 70b",
]


class MockLLMProvider:
    """
    Deterministic offline LLM provider simulating structured responses
    with proper citations or explicit abstention.
    """

    def __init__(
        self,
        model_name: str = "mock-llama-3.3-70b",
        provider_name: str = "mock",
    ):
        self._model_name = model_name
        self._provider_name = provider_name

    @property
    def provider_name(self) -> str:
        return self._provider_name

    @property
    def model_name(self) -> str:
        return self._model_name

    def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.0,
    ) -> Dict[str, Any]:
        lower_prompt = prompt.lower()

        # Check for unanswerable trigger phrases or lack of evidence
        is_unanswerable = any(re.search(pat, lower_prompt) for pat in UNANSWERABLE_PATTERNS)
        has_no_passages = "no evidence passages available" in lower_prompt

        if is_unanswerable or has_no_passages:
            content = (
                "### Answer\n"
                "I do not possess sufficient evidence in the repository to answer this question.\n\n"
                "### Key Claims\n"
                "- The repository does not contain documentation or code relevant to this query.\n"
            )
        else:
            # Extract first passage snippet for deterministic grounding
            passage_match = re.search(r"\[1\].*?\n(.*?)(?=\n\[\d+\]|\n\nPlease|\Z)", prompt, re.DOTALL)
            summary = "Based on repository records, the changes are documented in the tracked files"
            if passage_match:
                first_line = passage_match.group(1).strip().splitlines()[0]
                summary = first_line[:120].strip()

            content = (
                f"### Answer\n"
                f"{summary} [1]. Further details are corroborated by the associated repository entries [1].\n\n"
                f"### Key Claims\n"
                f"- {summary} [1]\n"
                f"- Associated entries provide verification for these details [1]\n"
            )

        prompt_tokens = len(prompt.split())
        completion_tokens = len(content.split())

        return {
            "content": content,
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "model": self._model_name,
        }
