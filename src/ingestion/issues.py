from typing import Any, Dict, List
from src.ingestion.github_client import GitHubClient
from src.utils.logging import get_logger

logger = get_logger("ingestion.issues")


def collect_issues(
    client: GitHubClient,
    repository: str,
    max_issues: int = 150,
) -> List[Dict[str, Any]]:
    """Collect closed GitHub issues, strictly filtering out pull requests."""
    endpoint = f"repos/{repository}/issues"
    logger.info("Collecting closed issues from %s (target=%d)", repository, max_issues)

    params = {
        "state": "closed",
        "sort": "updated",
        "direction": "desc",
        "per_page": 50,
    }
    
    issues: List[Dict[str, Any]] = []
    page = 1
    
    while len(issues) < max_issues:
        params["page"] = page
        data = client.get(endpoint, params=params)
        if not isinstance(data, list) or not data:
            break
            
        for item in data:
            # GitHub's issues endpoint returns PRs with a 'pull_request' key.
            # Filter them out to avoid duplicate ingestion and retain only genuine issues.
            if "pull_request" not in item:
                issues.append(item)
                if len(issues) >= max_issues:
                    break

        if len(data) < params["per_page"]:
            break
            
        page += 1

    logger.info("Successfully collected %d genuine issues from %s (examined %d pages)", len(issues), repository, page)
    return issues
