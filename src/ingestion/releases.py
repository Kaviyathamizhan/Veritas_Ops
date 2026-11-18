from typing import Any, Dict, List
from src.ingestion.github_client import GitHubClient
from src.utils.logging import get_logger

logger = get_logger("ingestion.releases")


def collect_releases(
    client: GitHubClient,
    repository: str,
    max_releases: int = 20,
) -> List[Dict[str, Any]]:
    """Collect recent releases from repository."""
    endpoint = f"repos/{repository}/releases"
    logger.info("Collecting releases from %s (max=%d)", repository, max_releases)

    releases = client.get_paginated(
        endpoint=endpoint,
        max_items=max_releases,
        per_page=min(max_releases, 50),
    )
    logger.info("Successfully collected %d releases from %s", len(releases), repository)
    return releases
