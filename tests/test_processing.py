import json
from pathlib import Path
import pytest

from src.processing.chunking import chunk_document, compute_sha256, estimate_tokens
from src.processing.normalization import (
    normalize_commit,
    normalize_documentation,
    normalize_issue,
    normalize_pull_request,
    normalize_release,
    stream_normalize_source,
)
from src.processing.pipeline import get_current_rss_mb, run_processing_pipeline
from src.processing.relationships import extract_relationships_from_document
from src.processing.schemas import DocumentChunk, SourceDocument, SourceType


def test_normalize_release():
    raw = {
        "tag_name": "v1.2.0",
        "name": "Version 1.2.0",
        "body": "Changelog details: fixes caching bug (#101)",
        "html_url": "https://github.com/org/repo/releases/tag/v1.2.0",
        "published_at": "2026-10-01T12:00:00Z",
    }
    doc = normalize_release(raw, "org/repo")
    assert doc is not None
    assert doc.document_id == "org/repo:release:v1.2.0"
    assert doc.source_type == "release"
    assert doc.source_id == "v1.2.0"
    assert "Version 1.2.0" in doc.text
    assert doc.url == "https://github.com/org/repo/releases/tag/v1.2.0"


def test_normalize_pull_request():
    raw = {
        "number": 9693,
        "title": "fix(prebuilt): use selected tool metadata",
        "body": "Fixes #9689\n\nResolve injected arguments in ToolNode.",
        "html_url": "https://github.com/org/repo/pull/9693",
        "state": "closed",
        "merged_at": "2026-11-13T10:00:00Z",
    }
    doc = normalize_pull_request(raw, "org/repo")
    assert doc is not None
    assert doc.document_id == "org/repo:pull_request:9693"
    assert doc.source_type == "pull_request"
    assert doc.source_id == "9693"
    assert doc.metadata["merged"] is True


def test_normalize_issue_filters_pull_request():
    # If raw item has 'pull_request' key, normalize_issue must return None
    pr_in_issues = {
        "number": 9693,
        "title": "A PR appearing in issues API",
        "pull_request": {"url": "https://api.github.com/pulls/9693"},
    }
    assert normalize_issue(pr_in_issues, "org/repo") is None

    # Genuine issue
    genuine_issue = {
        "number": 9689,
        "title": "Bug in ToolNode argument injection",
        "body": "Encountered TypeError during batch processing.",
        "html_url": "https://github.com/org/repo/issues/9689",
        "state": "closed",
        "labels": [{"name": "bug"}, {"name": "prebuilt"}],
    }
    doc = normalize_issue(genuine_issue, "org/repo")
    assert doc is not None
    assert doc.document_id == "org/repo:issue:9689"
    assert doc.source_type == "issue"
    assert "bug" in doc.metadata["labels"]


def test_normalize_commit():
    raw = {
        "sha": "abcdef1234567890",
        "commit": {
            "message": "fix(core): correct invalidation logic (#9693)\n\nDetailed commit body.",
            "author": {"name": "Developer", "date": "2026-11-12T08:00:00Z"},
        },
        "html_url": "https://github.com/org/repo/commit/abcdef1234567890",
    }
    doc = normalize_commit(raw, "org/repo")
    assert doc is not None
    assert doc.document_id == "org/repo:commit:abcdef123456"
    assert doc.source_id == "abcdef123456"
    assert "Detailed commit body" in doc.text


def test_normalize_documentation():
    raw = {
        "path": "docs/how-tos/subgraphs.md",
        "content": "# Subgraphs in LangGraph\n\nSubgraphs allow nesting agent graphs.",
        "html_url": "https://github.com/org/repo/blob/main/docs/how-tos/subgraphs.md",
        "sha": "blob123",
    }
    doc = normalize_documentation(raw, "org/repo")
    assert doc is not None
    assert doc.document_id == "org/repo:documentation:docs/how-tos/subgraphs.md"
    assert doc.title == "Subgraphs in LangGraph"


def test_extract_relationships():
    pr_doc = SourceDocument(
        document_id="org/repo:pull_request:9693",
        repository="org/repo",
        source_type="pull_request",
        source_id="9693",
        text="Fixes #9689 and also closes #9690",
        url="https://github.com/org/repo/pull/9693",
    )
    rels = extract_relationships_from_document(pr_doc)
    assert len(rels) == 2
    assert rels[0].target_document_id == "org/repo:issue:9689"
    assert rels[0].relationship_type == "fixes"
    assert rels[1].target_document_id == "org/repo:issue:9690"

    rel_doc = SourceDocument(
        document_id="org/repo:release:1.2.21",
        repository="org/repo",
        source_type="release",
        source_id="1.2.21",
        text="* release(langgraph): 1.2.21 (#9683)\n* fix(subgraphs): namespace segments (#9615)",
        url="https://github.com/org/repo/releases/tag/1.2.21",
    )
    rel_rels = extract_relationships_from_document(rel_doc)
    assert len(rel_rels) == 2
    assert rel_rels[0].target_document_id == "org/repo:pull_request:9683"
    assert rel_rels[0].relationship_type == "included_in_release"


def test_chunk_short_document():
    doc = SourceDocument(
        document_id="org/repo:issue:100",
        repository="org/repo",
        source_type="issue",
        source_id="100",
        title="Short issue",
        text="This is a short issue description under target chunk size.",
        url="https://github.com/org/repo/issues/100",
    )
    chunks = chunk_document(doc, target_chunk_size=1000)
    assert len(chunks) == 1
    assert chunks[0].chunk_id == "org/repo:issue:100:chunk:0"
    assert chunks[0].document_id == "org/repo:issue:100"
    assert len(chunks[0].content_sha256) == 64
    assert chunks[0].token_count > 0


def test_chunk_markdown_headings():
    long_text = (
        "# Introduction\n\nIntroductory paragraph with some details.\n\n"
        "## Architecture\n\nArchitecture details describing the components.\n\n"
        "## Configuration\n\nConfiguration parameters and options."
    )
    doc = SourceDocument(
        document_id="org/repo:documentation:docs/guide.md",
        repository="org/repo",
        source_type="documentation",
        source_id="docs/guide.md",
        title="Guide",
        text=long_text,
        url="https://github.com/org/repo/blob/main/docs/guide.md",
    )
    chunks = chunk_document(doc, target_chunk_size=100)
    assert len(chunks) >= 3
    for idx, c in enumerate(chunks):
        assert c.chunk_id == f"org/repo:documentation:docs/guide.md:chunk:{idx}"
        assert c.url == doc.url
        assert c.content_sha256 == compute_sha256(c.text)


def test_run_processing_pipeline_and_memory(tmp_path: Path):
    raw_dir = tmp_path / "raw"
    processed_dir = tmp_path / "processed"
    chunks_dir = tmp_path / "chunks"
    raw_dir.mkdir(parents=True)

    # Write dummy raw release
    release_raw = {"tag_name": "v1.0", "name": "Release 1.0", "body": "Initial release (#1)"}
    with open(raw_dir / "releases.jsonl", "w", encoding="utf-8") as f:
        f.write(json.dumps(release_raw) + "\n")

    # Write dummy PR
    pr_raw = {"number": 1, "title": "Initial PR", "body": "Fixes #10", "state": "closed"}
    with open(raw_dir / "pull_requests.jsonl", "w", encoding="utf-8") as f:
        f.write(json.dumps(pr_raw) + "\n")

    manifest = run_processing_pipeline(
        raw_dir=raw_dir,
        processed_dir=processed_dir,
        chunks_dir=chunks_dir,
        repository="test-org/test-repo",
    )

    assert manifest["status"] == "completed"
    assert manifest["counts"]["total_documents"] == 2
    assert manifest["counts"]["relationships"] >= 2
    assert manifest["counts"]["chunks"] >= 2
    assert manifest["memory_profile"]["peak_rss_mb"] > 0
    assert (processed_dir / "documents.jsonl").exists()
    assert (processed_dir / "relationships.jsonl").exists()
    assert (chunks_dir / "chunks.jsonl").exists()
    assert (processed_dir / "manifest.json").exists()
