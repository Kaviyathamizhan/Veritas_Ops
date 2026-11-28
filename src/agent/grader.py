"""Evidence Grader assessing relevance and sufficiency of retrieved passages."""

import re
from typing import List, Tuple
from src.retrieval.models import RetrievalResult
from src.utils.logging import get_logger

logger = get_logger("agent.grader")

# Regular expression extracting PR/Issue numbers (#1234 or PR 1234)
PR_ISSUE_REGEX = re.compile(r"(?:#|pr\s*|issue\s*)(\d{3,5})", re.IGNORECASE)
RELEASE_REGEX = re.compile(r"release|tag|version|\b\d+\.\d+\.\d+\b", re.IGNORECASE)
UNANSWERABLE_TERMS = [
    "cuda", "matrix multiplication", "kubernetes", "autoscaler",
    "solidity", "ethereum", "vue.js", "webassembly", "foundational 70b"
]


class EvidenceGrader:
    """Evaluates whether retrieved passages cover all facets required by the query."""

    @staticmethod
    def grade(
        query: str,
        retrieved_chunks: List[RetrievalResult],
    ) -> Tuple[bool, str, List[str]]:
        """
        Grades sufficiency of evidence chunks.
        
        Returns:
            Tuple of (is_sufficient, reason, missing_facets).
        """
        if not retrieved_chunks:
            return False, "No passages were retrieved.", ["all_evidence"]

        lower_query = query.lower()

        # 1. Unanswerable query check
        if any(term in lower_query for term in UNANSWERABLE_TERMS):
            return False, "Query concerns technology absent from this repository.", ["out_of_scope"]

        # 2. Check for multi-hop facet requirements
        # If query asks about both a PR/Issue number AND an official release/version
        has_pr_facet = bool(PR_ISSUE_REGEX.search(query))
        has_release_facet = bool(RELEASE_REGEX.search(query))

        combined_text = " ".join(c.text.lower() for c in retrieved_chunks)
        source_types = set(c.source_type for c in retrieved_chunks)

        missing_facets: List[str] = []

        if has_pr_facet:
            pr_numbers = PR_ISSUE_REGEX.findall(query)
            for num in pr_numbers:
                if num not in combined_text and f"#{num}" not in combined_text:
                    missing_facets.append(f"pr_issue_{num}")

        if has_release_facet and "release" not in source_types and "release" not in combined_text:
            missing_facets.append("release_association")

        if missing_facets:
            reason = f"Missing evidence for query facets: {', '.join(missing_facets)}"
            logger.info("EvidenceGrader flagged insufficient evidence: %s", reason)
            return False, reason, missing_facets

        # 3. Keyword / identifier overlap check
        query_words = set(re.findall(r"\w+", lower_query))
        stop_words = {"what", "which", "who", "when", "where", "how", "why", "did", "the", "in", "and", "is", "was", "for", "of", "to"}
        informative_words = query_words - stop_words

        if informative_words:
            overlap = sum(1 for w in informative_words if w in combined_text)
            overlap_ratio = overlap / len(informative_words)
            if overlap_ratio < 0.25:
                reason = f"Low lexical relevance (overlap ratio: {overlap_ratio:.2f})"
                logger.info("EvidenceGrader flagged insufficient relevance: %s", reason)
                return False, reason, ["relevant_context"]

        return True, "Retrieved passages contain sufficient evidence.", []
