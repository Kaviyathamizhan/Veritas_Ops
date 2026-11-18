import datetime
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from config.settings import get_settings
from src.ingestion.commits import collect_commits
from src.ingestion.documentation import collect_documentation
from src.ingestion.github_client import GitHubClient
from src.ingestion.issues import collect_issues
from src.ingestion.pull_requests import collect_pull_requests
from src.ingestion.releases import collect_releases
from src.utils.logging import get_logger, setup_logging

logger = get_logger("ingestion.pipeline")


def write_jsonl(file_path: Path, records: List[Dict[str, Any]]) -> int:
    """Save records to a JSONL file."""
    file_path.parent.mkdir(parents=True, exist_ok=True)
    with open(file_path, "w", encoding="utf-8") as f:
        for record in records:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
    return len(records)


def _safe_relpath(path: Path, base_dir: Path) -> str:
    try:
        return str(path.relative_to(base_dir))
    except ValueError:
        return str(path)


def run_ingestion(
    repository: Optional[str] = None,
    output_dir: Optional[Path] = None,
    max_releases: int = 20,
    max_prs: int = 150,
    max_issues: int = 150,
    max_commits: int = 100,
    max_docs: int = 30,
    skip_existing: bool = True,
) -> Dict[str, Any]:
    """Execute complete ingestion pipeline for a repository and save raw JSONL artifacts."""
    settings = get_settings()
    repo = repository or settings.REPOSITORY
    raw_dir = output_dir or settings.RAW_DATA_DIR
    raw_dir.mkdir(parents=True, exist_ok=True)

    logger.info("Starting raw GitHub ingestion for %s into %s", repo, raw_dir)
    start_time = datetime.datetime.now(datetime.timezone.utc)

    # Load existing manifest if present to preserve previous successful counts
    manifest_path = raw_dir / "manifest.json"
    existing_manifest = {}
    if manifest_path.exists():
        try:
            with open(manifest_path, "r", encoding="utf-8") as f:
                existing_manifest = json.load(f)
        except Exception:
            existing_manifest = {}

    manifest: Dict[str, Any] = {
        "repository": repo,
        "started_at": start_time.isoformat(),
        "status": "in_progress",
        "counts": dict(existing_manifest.get("counts", {})),
        "files": dict(existing_manifest.get("files", {})),
        "errors": [],
    }

    with GitHubClient() as client:
        # 1. Releases
        rel_path = raw_dir / "releases.jsonl"
        if skip_existing and rel_path.exists() and rel_path.stat().st_size > 0:
            logger.info("Releases file already exists (%d bytes). Skipping.", rel_path.stat().st_size)
        else:
            try:
                releases = collect_releases(client, repo, max_releases=max_releases)
                write_jsonl(rel_path, releases)
                manifest["counts"]["releases"] = len(releases)
                manifest["files"]["releases"] = _safe_relpath(rel_path, settings.BASE_DIR)
            except Exception as e:
                logger.error("Failed to ingest releases: %s", str(e))
                manifest["errors"].append({"source": "releases", "error": str(e)})

        # 2. Pull Requests
        prs_path = raw_dir / "pull_requests.jsonl"
        if skip_existing and prs_path.exists() and prs_path.stat().st_size > 0:
            logger.info("Pull requests file already exists (%d bytes). Skipping.", prs_path.stat().st_size)
        else:
            try:
                prs = collect_pull_requests(client, repo, max_prs=max_prs)
                write_jsonl(prs_path, prs)
                manifest["counts"]["pull_requests"] = len(prs)
                manifest["files"]["pull_requests"] = _safe_relpath(prs_path, settings.BASE_DIR)
            except Exception as e:
                logger.error("Failed to ingest pull requests: %s", str(e))
                manifest["errors"].append({"source": "pull_requests", "error": str(e)})

        # 3. Issues
        issues_path = raw_dir / "issues.jsonl"
        if skip_existing and issues_path.exists() and issues_path.stat().st_size > 0:
            logger.info("Issues file already exists (%d bytes). Skipping.", issues_path.stat().st_size)
        else:
            try:
                issues = collect_issues(client, repo, max_issues=max_issues)
                write_jsonl(issues_path, issues)
                manifest["counts"]["issues"] = len(issues)
                manifest["files"]["issues"] = _safe_relpath(issues_path, settings.BASE_DIR)
            except Exception as e:
                logger.error("Failed to ingest issues: %s", str(e))
                manifest["errors"].append({"source": "issues", "error": str(e)})

        # 4. Commits
        commits_path = raw_dir / "commits.jsonl"
        if skip_existing and commits_path.exists() and commits_path.stat().st_size > 0:
            logger.info("Commits file already exists (%d bytes). Skipping.", commits_path.stat().st_size)
        else:
            try:
                commits = collect_commits(client, repo, max_commits=max_commits)
                write_jsonl(commits_path, commits)
                manifest["counts"]["commits"] = len(commits)
                manifest["files"]["commits"] = _safe_relpath(commits_path, settings.BASE_DIR)
            except Exception as e:
                logger.error("Failed to ingest commits: %s", str(e))
                manifest["errors"].append({"source": "commits", "error": str(e)})

        # 5. Documentation
        docs_path = raw_dir / "documentation.jsonl"
        if skip_existing and docs_path.exists() and docs_path.stat().st_size > 0:
            logger.info("Documentation file already exists (%d bytes). Skipping.", docs_path.stat().st_size)
        else:
            try:
                docs = collect_documentation(client, repo, max_docs=max_docs)
                write_jsonl(docs_path, docs)
                manifest["counts"]["documentation"] = len(docs)
                manifest["files"]["documentation"] = _safe_relpath(docs_path, settings.BASE_DIR)
            except Exception as e:
                logger.error("Failed to ingest documentation: %s", str(e))
                manifest["errors"].append({"source": "documentation", "error": str(e)})

        manifest["rate_limit_remaining"] = client.rate_limit_remaining

    end_time = datetime.datetime.now(datetime.timezone.utc)
    manifest["completed_at"] = end_time.isoformat()
    manifest["duration_seconds"] = (end_time - start_time).total_seconds()
    manifest["status"] = "completed" if not manifest["errors"] else "partial_failure"

    # Save manifest
    manifest_path = raw_dir / "manifest.json"
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)

    logger.info("Ingestion completed with status '%s'. Manifest written to %s", manifest["status"], manifest_path)
    return manifest


if __name__ == "__main__":
    setup_logging()
    run_ingestion()
