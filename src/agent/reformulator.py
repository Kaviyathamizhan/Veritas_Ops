"""Query Reformulator generating targeted retrieval queries for missing facets."""

import re
from typing import List
from src.utils.logging import get_logger

logger = get_logger("agent.reformulator")

PR_REGEX = re.compile(r"#?(\d{4,5})")


class QueryReformulator:
    """Reformulates queries to retrieve targeted evidence for missing facets."""

    @staticmethod
    def reformulate(
        original_query: str,
        current_query: str,
        missing_facets: List[str],
        attempt: int,
    ) -> str:
        """
        Produce targeted reformulation based on missing facets and previous attempts.
        """
        logger.info("Reformulating query (attempt %d). Missing facets: %s", attempt, missing_facets)

        # 1. If missing release association for a PR/issue
        if "release_association" in missing_facets:
            prs = PR_REGEX.findall(original_query)
            if prs:
                reformulated = f"release tag changes #{prs[0]} {prs[0]}"
                logger.info("Targeted release reformulation: '%s'", reformulated)
                return reformulated

        # 2. If missing a specific PR/Issue
        for facet in missing_facets:
            if facet.startswith("pr_issue_"):
                num = facet.split("_")[-1]
                reformulated = f"Pull Request #{num} Issue #{num}"
                logger.info("Targeted PR/Issue reformulation: '%s'", reformulated)
                return reformulated

        # 3. Fallback: extract technical keywords and expand
        words = re.findall(r"[a-zA-Z0-9_#]+", original_query)
        stop_words = {"what", "which", "who", "when", "where", "how", "why", "did", "the", "in", "and", "is", "was", "for", "of", "to", "official", "according", "documentation"}
        core_terms = [w for w in words if w.lower() not in stop_words and len(w) > 2]

        if attempt == 1:
            reformulated = " ".join(core_terms)
        elif attempt == 2:
            reformulated = " ".join(core_terms[:4]) + " fix optimization"
        else:
            reformulated = " ".join(core_terms)

        logger.info("Keyword expansion reformulation: '%s'", reformulated)
        return reformulated
