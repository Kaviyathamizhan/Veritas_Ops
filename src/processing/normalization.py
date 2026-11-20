import json
from pathlib import Path
from typing import Any, Dict, Iterator, Optional, Set

from src.processing.schemas import SourceDocument, SourceType
from src.utils.logging import get_logger

logger = get_logger("processing.normalization")


def iter_jsonl_records(file_path: Path) -> Iterator[Dict[str, Any]]:
    """Stream raw JSON records line-by-line without buffering entire files in memory."""
    if not file_path.exists():
        logger.warning("File does not exist for streaming: %s", file_path)
        return
    with open(file_path, "r", encoding="utf-8") as f:
        for line_num, line in enumerate(f, start=1):
            line_str = line.strip()
            if not line_str:
                continue
            try:
                yield json.loads(line_str)
            except Exception as e:
                logger.error("Failed to parse JSON on line %d of %s: %s", line_num, file_path, str(e))


def normalize_release(raw: Dict[str, Any], repository: str) -> Optional[SourceDocument]:
    """Normalize a GitHub release payload into a SourceDocument."""
    tag = raw.get("tag_name") or raw.get("name")
    if not tag:
        return None
    
    title = raw.get("name") or tag
    body = raw.get("body") or ""
    url = raw.get("html_url") or f"https://github.com/{repository}/releases/tag/{tag}"
    author = raw.get("author", {}).get("login") if isinstance(raw.get("author"), dict) else None
    published_at = raw.get("published_at") or raw.get("created_at")

    doc_text = f"# Release {title}\n\nTag: {tag}\n\n{body}".strip()
    doc_id = f"{repository}:release:{tag}"

    return SourceDocument(
        document_id=doc_id,
        repository=repository,
        source_type=SourceType.RELEASE.value,
        source_id=tag,
        title=title,
        text=doc_text,
        url=url,
        author=author,
        created_at=published_at,
        metadata={
            "tag_name": tag,
            "prerelease": raw.get("prerelease", False),
            "draft": raw.get("draft", False),
        }
    )


def normalize_pull_request(raw: Dict[str, Any], repository: str) -> Optional[SourceDocument]:
    """Normalize a GitHub pull request payload into a SourceDocument."""
    number = raw.get("number")
    if not number:
        return None
    
    pr_num_str = str(number)
    title = raw.get("title") or f"PR #{pr_num_str}"
    body = raw.get("body") or ""
    url = raw.get("html_url") or f"https://github.com/{repository}/pull/{pr_num_str}"
    author = raw.get("user", {}).get("login") if isinstance(raw.get("user"), dict) else None
    state = raw.get("state", "closed")
    merged_at = raw.get("merged_at")
    created_at = raw.get("created_at")
    updated_at = raw.get("updated_at")

    doc_text = f"# Pull Request #{pr_num_str}: {title}\n\nState: {state}\nAuthor: {author or 'unknown'}\n\n{body}".strip()
    doc_id = f"{repository}:pull_request:{pr_num_str}"

    return SourceDocument(
        document_id=doc_id,
        repository=repository,
        source_type=SourceType.PULL_REQUEST.value,
        source_id=pr_num_str,
        title=title,
        text=doc_text,
        url=url,
        author=author,
        created_at=created_at,
        updated_at=updated_at,
        metadata={
            "number": number,
            "state": state,
            "merged": bool(merged_at),
            "merged_at": merged_at,
        }
    )


def normalize_issue(raw: Dict[str, Any], repository: str) -> Optional[SourceDocument]:
    """Normalize a genuine GitHub issue payload into a SourceDocument."""
    # Strict validation: PRs returned via issues endpoint must be rejected
    if "pull_request" in raw:
        return None
    
    number = raw.get("number")
    if not number:
        return None
    
    issue_num_str = str(number)
    title = raw.get("title") or f"Issue #{issue_num_str}"
    body = raw.get("body") or ""
    url = raw.get("html_url") or f"https://github.com/{repository}/issues/{issue_num_str}"
    author = raw.get("user", {}).get("login") if isinstance(raw.get("user"), dict) else None
    state = raw.get("state", "closed")
    created_at = raw.get("created_at")
    updated_at = raw.get("updated_at")
    labels = [l.get("name") for l in raw.get("labels", []) if isinstance(l, dict) and l.get("name")]

    labels_str = f"Labels: {', '.join(labels)}\n" if labels else ""
    doc_text = f"# Issue #{issue_num_str}: {title}\n\nState: {state}\n{labels_str}\n{body}".strip()
    doc_id = f"{repository}:issue:{issue_num_str}"

    return SourceDocument(
        document_id=doc_id,
        repository=repository,
        source_type=SourceType.ISSUE.value,
        source_id=issue_num_str,
        title=title,
        text=doc_text,
        url=url,
        author=author,
        created_at=created_at,
        updated_at=updated_at,
        metadata={
            "number": number,
            "state": state,
            "labels": labels,
        }
    )


def normalize_commit(raw: Dict[str, Any], repository: str) -> Optional[SourceDocument]:
    """Normalize a GitHub commit payload into a SourceDocument."""
    sha = raw.get("sha")
    if not sha:
        return None
    
    short_sha = sha[:12]
    commit_data = raw.get("commit", {})
    message = commit_data.get("message", "")
    headline = message.split("\n")[0] if message else f"Commit {short_sha}"
    
    author_data = commit_data.get("author", {})
    author = author_data.get("name") or author_data.get("email")
    created_at = author_data.get("date")
    url = raw.get("html_url") or f"https://github.com/{repository}/commit/{sha}"

    doc_text = f"# Commit {short_sha}: {headline}\n\nAuthor: {author or 'unknown'}\nDate: {created_at or 'unknown'}\n\n{message}".strip()
    doc_id = f"{repository}:commit:{short_sha}"

    return SourceDocument(
        document_id=doc_id,
        repository=repository,
        source_type=SourceType.COMMIT.value,
        source_id=short_sha,
        title=headline,
        text=doc_text,
        url=url,
        author=author,
        created_at=created_at,
        metadata={
            "full_sha": sha,
            "short_sha": short_sha,
        }
    )


def normalize_documentation(raw: Dict[str, Any], repository: str) -> Optional[SourceDocument]:
    """Normalize a documentation Markdown file into a SourceDocument."""
    path = raw.get("path")
    if not path:
        return None
    
    content = raw.get("content", "")
    url = raw.get("html_url") or f"https://github.com/{repository}/blob/main/{path}"
    
    # Extract title from first markdown heading 1 if available
    title = path
    for line in content.split("\n"):
        stripped = line.strip()
        if stripped.startswith("# "):
            title = stripped[2:].strip()
            break

    doc_id = f"{repository}:documentation:{path}"

    return SourceDocument(
        document_id=doc_id,
        repository=repository,
        source_type=SourceType.DOCUMENTATION.value,
        source_id=path,
        title=title,
        text=content,
        url=url,
        author=None,
        created_at=None,
        metadata={
            "path": path,
            "sha": raw.get("sha"),
        }
    )


def stream_normalize_source(
    file_path: Path,
    source_type: SourceType,
    repository: str,
    seen_ids: Set[str],
) -> Iterator[SourceDocument]:
    """Stream and normalize a raw source JSONL file, deduplicating on stable document IDs."""
    normalizers = {
        SourceType.RELEASE: normalize_release,
        SourceType.PULL_REQUEST: normalize_pull_request,
        SourceType.ISSUE: normalize_issue,
        SourceType.COMMIT: normalize_commit,
        SourceType.DOCUMENTATION: normalize_documentation,
    }
    normalizer = normalizers.get(source_type)
    if not normalizer:
        logger.error("No normalizer registered for source type %s", source_type)
        return

    logger.debug("Streaming normalization for %s (%s)", source_type.value, file_path)
    for raw_record in iter_jsonl_records(file_path):
        doc = normalizer(raw_record, repository)
        if doc and doc.document_id not in seen_ids:
            seen_ids.add(doc.document_id)
            yield doc
