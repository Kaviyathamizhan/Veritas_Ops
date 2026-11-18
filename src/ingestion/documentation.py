import base64
from typing import Any, Dict, List
from src.ingestion.github_client import GitHubClient
from src.utils.logging import get_logger

logger = get_logger("ingestion.documentation")


def collect_documentation(
    client: GitHubClient,
    repository: str,
    max_docs: int = 30,
) -> List[Dict[str, Any]]:
    """Collect Markdown documentation files from the repository."""
    docs: List[Dict[str, Any]] = []
    logger.info("Collecting documentation from %s (max=%d)", repository, max_docs)

    # 1. Fetch README
    try:
        readme_data = client.get(f"repos/{repository}/readme")
        if readme_data and "content" in readme_data:
            content = base64.b64decode(readme_data["content"]).decode("utf-8", errors="replace")
            docs.append({
                "path": readme_data.get("path", "README.md"),
                "name": readme_data.get("name", "README.md"),
                "sha": readme_data.get("sha"),
                "html_url": readme_data.get("html_url"),
                "content": content,
                "type": "readme",
            })
            logger.info("Collected README for %s", repository)
    except Exception as e:
        logger.warning("Could not fetch README for %s: %s", repository, str(e))

    # 2. Fetch git tree to discover documentation files
    try:
        repo_info = client.get(f"repos/{repository}")
        default_branch = repo_info.get("default_branch", "main")
        tree_data = client.get(f"repos/{repository}/git/trees/{default_branch}?recursive=1")
        tree = tree_data.get("tree", [])

        # Filter for markdown files in docs/ or top-level
        doc_candidates = [
            item for item in tree
            if item.get("type") == "blob"
            and (item.get("path", "").endswith(".md") or item.get("path", "").endswith(".markdown"))
            and not any(ignored in item.get("path", "") for ignored in [".github/", "node_modules/", "vendor/", "license"])
        ]

        # Prioritize docs/ folder
        doc_candidates.sort(key=lambda x: (not x.get("path", "").startswith("docs/"), x.get("path", "")))

        for item in doc_candidates:
            if len(docs) >= max_docs:
                break
            if item.get("path") == "README.md":
                continue  # already fetched

            path = item.get("path")
            blob_sha = item.get("sha")
            try:
                blob_data = client.get(f"repos/{repository}/git/blobs/{blob_sha}")
                raw_content = blob_data.get("content", "")
                encoding = blob_data.get("encoding", "base64")
                if encoding == "base64":
                    content = base64.b64decode(raw_content).decode("utf-8", errors="replace")
                else:
                    content = raw_content

                docs.append({
                    "path": path,
                    "name": path.split("/")[-1],
                    "sha": blob_sha,
                    "html_url": f"https://github.com/{repository}/blob/{default_branch}/{path}",
                    "content": content,
                    "type": "documentation",
                })
                logger.debug("Collected doc: %s", path)
            except Exception as e:
                logger.warning("Failed to fetch doc content for %s: %s", path, str(e))

    except Exception as e:
        logger.warning("Could not inspect git tree for %s: %s", repository, str(e))

    logger.info("Successfully collected %d documentation files from %s", len(docs), repository)
    return docs
