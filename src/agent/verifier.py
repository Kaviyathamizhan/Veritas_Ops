"""Claim Verifier validating atomic generated claims against cited source text."""

import re
from typing import Dict, List, Tuple
from src.generation.schemas import Claim
from src.retrieval.models import RetrievalResult
from src.utils.logging import get_logger

logger = get_logger("agent.verifier")

WORD_REGEX = re.compile(r"\w+")


class ClaimVerifier:
    """Verifies atomic factual claims against cited retrieval passages."""

    @staticmethod
    def verify(
        claims: List[Claim],
        evidence_chunks: List[RetrievalResult],
    ) -> Tuple[List[Claim], bool]:
        """
        Verifies each claim against its cited evidence passages.
        
        Returns:
            Tuple of (verified_claims, all_supported).
        """
        if not claims:
            return [], True

        chunk_lookup: Dict[str, str] = {c.chunk_id: c.text.lower() for c in evidence_chunks}
        verified_claims: List[Claim] = []
        all_supported = True

        for claim in claims:
            # If claim has no evidence chunk IDs, it cannot be supported
            if not claim.evidence_chunk_ids:
                claim.verification_status = "insufficient"
                verified_claims.append(claim)
                all_supported = False
                logger.warning("Claim lacks supporting chunk citations: '%s'", claim.claim_text[:60])
                continue

            # Gather combined cited text
            cited_text = " ".join(chunk_lookup.get(cid, "") for cid in claim.evidence_chunk_ids)
            if not cited_text:
                claim.verification_status = "insufficient"
                verified_claims.append(claim)
                all_supported = False
                continue

            # Check keyword / factual overlap between claim and cited text
            claim_words = set(WORD_REGEX.findall(claim.claim_text.lower()))
            stop_words = {"the", "a", "an", "in", "on", "of", "to", "for", "and", "is", "was", "are", "were", "with", "from", "by"}
            content_words = claim_words - stop_words

            if content_words:
                matched = sum(1 for w in content_words if w in cited_text)
                match_ratio = matched / len(content_words)
                if match_ratio >= 0.40:
                    claim.verification_status = "supported"
                else:
                    claim.verification_status = "insufficient"
                    all_supported = False
                    logger.info("Claim failed verification (match ratio: %.2f): '%s'", match_ratio, claim.claim_text[:60])
            else:
                claim.verification_status = "supported"

            verified_claims.append(claim)

        logger.info("Claim verification complete: %d claims checked (All supported: %s)", len(verified_claims), all_supported)
        return verified_claims, all_supported
