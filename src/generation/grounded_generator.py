"""Evidence-Grounded Generator coordinating prompt construction, LLM inference, and citation resolution."""

import time
from typing import List, Optional

from config.settings import get_settings
from src.generation.base import LLMProvider
from src.generation.citations import CitationValidator
from src.generation.prompts import SYSTEM_PROMPT, build_user_prompt
from src.generation.schemas import GenerationResponse
from src.retrieval.models import RetrievalResult
from src.utils.logging import get_logger

logger = get_logger("generation.grounded")


class GroundedGenerator:
    """Coordinates evidence-grounded generation, citation validation, and explicit abstention."""

    def __init__(self, llm_provider: LLMProvider):
        self.llm_provider = llm_provider

    def generate(
        self,
        query: str,
        evidence_chunks: List[RetrievalResult],
        system_prompt: Optional[str] = None,
        temperature: float = 0.0,
    ) -> GenerationResponse:
        """
        Generate grounded answer with validated citations from retrieved evidence.
        
        Args:
            query: User technical question.
            evidence_chunks: Ranked passages from retrieval/reranking.
            system_prompt: Optional override for system prompt instructions.
            temperature: LLM sampling temperature (default 0.0 for deterministic factual grounding).
        """
        start_time = time.perf_counter()

        # Build prompt with numbered passages
        user_prompt = build_user_prompt(question=query, chunks=evidence_chunks)

        # Generate response from provider (mock, cloud, or cached)
        llm_out = self.llm_provider.generate(
            prompt=user_prompt,
            system_prompt=system_prompt or SYSTEM_PROMPT,
            temperature=temperature,
        )

        raw_content = llm_out.get("content", "")
        prompt_tokens = llm_out.get("prompt_tokens", 0)
        completion_tokens = llm_out.get("completion_tokens", 0)
        from_cache = llm_out.get("from_cache", False)
        provider_name = llm_out.get("provider", self.llm_provider.provider_name)
        model_name = llm_out.get("model", self.llm_provider.model_name)

        # Check for explicit abstention
        is_abstain = CitationValidator.is_abstention(raw_content) or not evidence_chunks
        abstention_reason = None
        if is_abstain:
            abstention_reason = "Insufficient evidence in retrieved repository passages."

        # Parse answer text and atomic claims
        answer_text, claims = CitationValidator.parse_response_sections(raw_content, evidence_chunks)

        # Extract all citation indices from the answer text and resolve them
        raw_indices = CitationValidator.extract_citation_indices(answer_text)
        valid_citations, hallucinated = CitationValidator.resolve_citations(raw_indices, evidence_chunks)

        if hallucinated:
            logger.warning("Generation for query '%s' contained hallucinated citations: %s", query[:50], hallucinated)

        duration = round(time.perf_counter() - start_time, 3)

        return GenerationResponse(
            query=query,
            answer=answer_text,
            claims=claims,
            citations=valid_citations,
            is_abstention=is_abstain,
            abstention_reason=abstention_reason,
            model_used=model_name,
            provider_used=provider_name,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            from_cache=from_cache,
            execution_time_sec=duration,
        )
