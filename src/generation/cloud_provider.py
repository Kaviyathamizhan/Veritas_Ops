"""Cloud LLM Providers (Groq, Google Gemini, Hugging Face) using lightweight httpx."""

import time
from typing import Any, Dict, Optional
import httpx

from config.settings import get_settings
from src.generation.prompts import SYSTEM_PROMPT
from src.utils.logging import get_logger

logger = get_logger("generation.cloud")


class LLMProviderError(Exception):
    """Base exception for LLM provider errors."""
    pass


class RateLimitExceededError(LLMProviderError):
    """Raised when an LLM provider returns HTTP 429 or quota exceeded."""
    pass


class GroqProvider:
    """Cloud LLM provider for Groq (e.g. llama-3.3-70b-versatile)."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model_name: Optional[str] = None,
        timeout: float = 30.0,
    ):
        settings = get_settings()
        self.api_key = api_key or settings.LLM_API_KEY
        self._model_name = model_name or settings.LLM_MODEL
        self.timeout = timeout

    @property
    def provider_name(self) -> str:
        return "groq"

    @property
    def model_name(self) -> str:
        return self._model_name

    def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.0,
    ) -> Dict[str, Any]:
        if not self.api_key:
            raise LLMProviderError("Groq API key is missing. Set LLM_API_KEY or configure GROQ_API_KEY.")

        url = "https://api.groq.com/openai/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self._model_name,
            "messages": [
                {"role": "system", "content": system_prompt or SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            "temperature": temperature,
            "max_tokens": 1024,
        }

        with httpx.Client(timeout=self.timeout) as client:
            resp = client.post(url, headers=headers, json=payload)

        if resp.status_code == 200:
            data = resp.json()
            choice = data["choices"][0]["message"]["content"]
            usage = data.get("usage", {})
            return {
                "content": choice,
                "prompt_tokens": usage.get("prompt_tokens", 0),
                "completion_tokens": usage.get("completion_tokens", 0),
                "model": self._model_name,
            }
        elif resp.status_code == 429:
            raise RateLimitExceededError(f"Groq 429 Rate Limit Exceeded: {resp.text}")
        else:
            raise LLMProviderError(f"Groq API error ({resp.status_code}): {resp.text}")


class GeminiProvider:
    """Cloud LLM provider for Google Gemini (e.g. gemini-2.0-flash)."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model_name: Optional[str] = None,
        timeout: float = 30.0,
    ):
        settings = get_settings()
        self.api_key = api_key or settings.SECONDARY_LLM_API_KEY or settings.LLM_API_KEY
        self._model_name = model_name or settings.SECONDARY_LLM_MODEL
        self.timeout = timeout

    @property
    def provider_name(self) -> str:
        return "gemini"

    @property
    def model_name(self) -> str:
        return self._model_name

    def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.0,
    ) -> Dict[str, Any]:
        if not self.api_key:
            raise LLMProviderError("Gemini API key is missing. Set SECONDARY_LLM_API_KEY or GEMINI_API_KEY.")

        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self._model_name}:generateContent?key={self.api_key}"
        headers = {"Content-Type": "application/json"}
        payload = {
            "system_instruction": {"parts": [{"text": system_prompt or SYSTEM_PROMPT}]},
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": temperature, "maxOutputTokens": 1024},
        }

        with httpx.Client(timeout=self.timeout) as client:
            resp = client.post(url, headers=headers, json=payload)

        if resp.status_code == 200:
            data = resp.json()
            candidates = data.get("candidates", [])
            if not candidates:
                raise LLMProviderError("Gemini returned no candidates in response.")
            parts = candidates[0].get("content", {}).get("parts", [])
            content = parts[0].get("text", "") if parts else ""
            usage = data.get("usageMetadata", {})
            return {
                "content": content,
                "prompt_tokens": usage.get("promptTokenCount", 0),
                "completion_tokens": usage.get("candidatesTokenCount", 0),
                "model": self._model_name,
            }
        elif resp.status_code == 429:
            raise RateLimitExceededError(f"Gemini 429 Rate Limit Exceeded: {resp.text}")
        else:
            raise LLMProviderError(f"Gemini API error ({resp.status_code}): {resp.text}")


class HuggingFaceLLMProvider:
    """Cloud LLM provider for Hugging Face Serverless Chat/Inference API."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model_name: Optional[str] = None,
        timeout: float = 40.0,
    ):
        settings = get_settings()
        self.api_key = api_key or settings.LLM_API_KEY
        self._model_name = model_name or "meta-llama/Llama-3.2-3B-Instruct"
        self.timeout = timeout

    @property
    def provider_name(self) -> str:
        return "huggingface"

    @property
    def model_name(self) -> str:
        return self._model_name

    def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.0,
    ) -> Dict[str, Any]:
        if not self.api_key:
            raise LLMProviderError("Hugging Face API key is missing.")

        url = f"https://api-inference.huggingface.co/models/{self._model_name}/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self._model_name,
            "messages": [
                {"role": "system", "content": system_prompt or SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            "temperature": temperature,
            "max_tokens": 1024,
        }

        with httpx.Client(timeout=self.timeout) as client:
            resp = client.post(url, headers=headers, json=payload)

        if resp.status_code == 200:
            data = resp.json()
            choice = data["choices"][0]["message"]["content"]
            usage = data.get("usage", {})
            return {
                "content": choice,
                "prompt_tokens": usage.get("prompt_tokens", 0),
                "completion_tokens": usage.get("completion_tokens", 0),
                "model": self._model_name,
            }
        elif resp.status_code == 429:
            raise RateLimitExceededError(f"HuggingFace 429 Rate Limit Exceeded: {resp.text}")
        else:
            raise LLMProviderError(f"HuggingFace API error ({resp.status_code}): {resp.text}")
