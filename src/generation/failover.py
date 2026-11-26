"""Secondary LLM Provider Failover wrapper with audit logging."""

from typing import Any, Dict, Optional

from src.generation.base import LLMProvider
from src.generation.cloud_provider import LLMProviderError, RateLimitExceededError
from src.utils.logging import get_logger

logger = get_logger("generation.failover")


class FailoverLLMProvider:
    """
    Executes primary LLM provider with automated fallback to secondary provider
    upon rate limiting (HTTP 429), quota exhaustion, or service outage.
    """

    def __init__(
        self,
        primary: LLMProvider,
        secondary: Optional[LLMProvider] = None,
    ):
        self.primary = primary
        self.secondary = secondary

    @property
    def provider_name(self) -> str:
        return self.primary.provider_name

    @property
    def model_name(self) -> str:
        return self.primary.model_name

    def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.0,
    ) -> Dict[str, Any]:
        try:
            res = self.primary.generate(prompt, system_prompt=system_prompt, temperature=temperature)
            res["provider"] = self.primary.provider_name
            return res
        except (RateLimitExceededError, LLMProviderError, Exception) as e:
            if self.secondary is None:
                logger.error("Primary LLM provider '%s' failed and no secondary provider configured: %s", self.primary.provider_name, str(e))
                raise

            logger.warning(
                "Primary LLM provider '%s' failed (%s: %s). Initiating failover to secondary provider '%s'...",
                self.primary.provider_name,
                type(e).__name__,
                str(e),
                self.secondary.provider_name,
            )

            res = self.secondary.generate(prompt, system_prompt=system_prompt, temperature=temperature)
            res["provider"] = self.secondary.provider_name
            res["failover_occurred"] = True
            res["primary_error"] = str(e)
            return res
