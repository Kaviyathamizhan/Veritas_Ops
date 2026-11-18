from typing import Any, Dict, List
from src.ingestion.github_client import GitHubClient
from src.utils.logging import get_logger

logger = get_logger("ingestion.pull_requests")


def collect_pull_requests(
    client: GitHubClient,
    repository: str,
    max_prs: int = 150,
) -> List[Dict[str, Any]]:
    """Collect recent closed/merged pull requests."""
    endpoint = f"repos/{repository}/pulls"
    logger.info("Collecting closed pull requests from %s (max=%d)", repository, max_prs)

    params = {
        "state": "closed",
        "sort": "updated",
        "direction": "desc",
    }
    prs = client.get_paginated(
        endpoint=endpoint,
        params=params,
        max_items=max_prs,
        per_page=min(max_prs, 50),
    )
    logger.info("Successfully collected %d pull requests from %s", len(prs), repository)
    return prs
