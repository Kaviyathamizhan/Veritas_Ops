"""Citation validation, resolution, and claim parsing for VeritasOps."""

import re
from typing import Dict, List, Optional, Set, Tuple

from src.generation.schemas import Citation, Claim
from src.retrieval.models import RetrievalResult
from src.utils.logging import get_logger

logger = get_logger("generation.citations")

CITATION_REGEX = re.compile(r"\[(\d+)\]")
ABSTENTION_PHRASES = [
    "i do not possess sufficient evidence",
    "insufficient evidence in the repository",
    "cannot be answered from the provided",
    "not enough evidence",
    "does not contain sufficient information",
]


class CitationValidator:
    """Validates citations in generated answers and maps them to canonical URLs."""

    @staticmethod
    def is_abstention(text: str) -> bool:
        """Check if generated text expresses an explicit abstention."""
        lower = text.lower()
        return any(phrase in lower for phrase in ABSTENTION_PHRASES)

    @staticmethod
    def extract_citation_indices(text: str) -> List[int]:
        """Extract all unique citation indices [1], [2] from text in appearance order."""
        matches = CITATION_REGEX.findall(text)
        indices = []
        for m in matches:
            idx = int(m)
            if idx not in indices:
                indices.append(idx)
        return indices

    @staticmethod
    def resolve_citations(
        citation_indices: List[int],
        evidence_chunks: List[RetrievalResult],
    ) -> Tuple[List[Citation], List[int]]:
        """
        Resolves numeric citation indices to Citation objects.
        Returns:
            Tuple of (valid_citations, hallucinated_indices).
        """
        valid_citations: List[Citation] = []
        hallucinated_indices: List[int] = []
        num_evidence = len(evidence_chunks)

        for idx in citation_indices:
            if 1 <= idx <= num_evidence:
                chunk = evidence_chunks[idx - 1]
                valid_citations.append(
                    Citation(
                        index=idx,
                        chunk_id=chunk.chunk_id,
                        canonical_url=chunk.url,
                        title=chunk.section or chunk.source_type,
                        source_type=chunk.source_type,
                    )
                )
            else:
                hallucinated_indices.append(idx)
                logger.warning("Detected hallucinated citation index [%d] (Available: 1..%d)", idx, num_evidence)

        return valid_citations, hallucinated_indices

    @staticmethod
    def parse_response_sections(
        raw_text: str,
        evidence_chunks: List[RetrievalResult],
    ) -> Tuple[str, List[Claim]]:
        """
        Parses raw LLM text into the Answer section and atomic Claims.
        """
        answer_text = raw_text.strip()
        claims: List[Claim] = []

        # Split on ### Key Claims if present
        if "### Key Claims" in raw_text:
            parts = raw_text.split("### Key Claims")
            answer_part = parts[0]
            if "### Answer" in answer_part:
                answer_text = answer_part.split("### Answer")[-1].strip()
            else:
                answer_text = answer_part.strip()

            claims_part = parts[1].strip()
            # Parse bulleted claims
            for line in claims_part.splitlines():
                clean_line = line.strip().lstrip("-*•").strip()
                if clean_line:
                    c_indices = CitationValidator.extract_citation_indices(clean_line)
                    claim_chunks = [
                        evidence_chunks[i - 1].chunk_id
                        for i in c_indices
                        if 1 <= i <= len(evidence_chunks)
                    ]
                    claims.append(
                        Claim(
                            claim_text=clean_line,
                            citation_indices=c_indices,
                            verification_status="unverified",
                            evidence_chunk_ids=claim_chunks,
                        )
                    )
        else:
            if "### Answer" in raw_text:
                answer_text = raw_text.split("### Answer")[-1].strip()

            # If no Key Claims section was generated, extract sentences with citations as claims
            sentences = re.split(r"(?<=[.!?])\s+", answer_text)
            for s in sentences:
                indices = CitationValidator.extract_citation_indices(s)
                if indices:
                    claim_chunks = [
                        evidence_chunks[i - 1].chunk_id
                        for i in indices
                        if 1 <= i <= len(evidence_chunks)
                    ]
                    claims.append(
                        Claim(
                            claim_text=s.strip(),
                            citation_indices=indices,
                            verification_status="unverified",
                            evidence_chunk_ids=claim_chunks,
                        )
                    )

        return answer_text, claims
