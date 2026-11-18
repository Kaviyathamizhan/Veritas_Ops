from typing import Any, Dict, List
from src.ingestion.github_client import GitHubClient
from src.utils.logging import get_logger

logger = get_logger("ingestion.commits")


def collect_commits(
    client: GitHubClient,
    repository: str,
    max_commits: int = 100,
) -> List[Dict[str, Any]]:
    """Collect recent commit metadata from repository."""
    endpoint = f"repos/{repository}/commits"
    logger.info("Collecting commits from %s (max=%d)", repository, max_commits)

    commits = client.get_paginated(
        endpoint=endpoint,
        max_items=max_commits,
        per_page=min(max_commits, 50),
    )
    logger.info("Successfully collected %d commits from %s", len(commits), repository)
    return commits
