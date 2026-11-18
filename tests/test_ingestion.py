import json
from pathlib import Path
from unittest.mock import MagicMock, patch
import httpx
import pytest

from src.ingestion.commits import collect_commits
from src.ingestion.documentation import collect_documentation
from src.ingestion.github_client import GitHubAPIError, GitHubClient, RateLimitExceededError
from src.ingestion.issues import collect_issues
from src.ingestion.pipeline import run_ingestion, write_jsonl
from src.ingestion.pull_requests import collect_pull_requests
from src.ingestion.releases import collect_releases


def test_github_client_headers():
    client_no_token = GitHubClient(token=None)
    assert "Authorization" not in client_no_token._client.headers

    client_with_token = GitHubClient(token="ghp_test123")
    assert client_with_token._client.headers["Authorization"] == "Bearer ghp_test123"


def test_rate_limit_tracking():
    client = GitHubClient()
    mock_resp = httpx.Response(
        status_code=200,
        headers={"x-ratelimit-remaining": "42", "x-ratelimit-reset": "1700000000"},
        json={"ok": True},
        request=httpx.Request("GET", "https://api.github.com/test"),
    )
    client._update_rate_limit(mock_resp)
    assert client.rate_limit_remaining == 42
    assert client.rate_limit_reset == 1700000000


def test_collect_issues_filters_pull_requests():
    mock_client = MagicMock(spec=GitHubClient)
    # Return 1 genuine issue and 1 PR (which GitHub's issue endpoint returns)
    mock_client.get.return_value = [
        {"id": 1, "number": 101, "title": "Real issue"},
        {"id": 2, "number": 102, "title": "PR disguised as issue", "pull_request": {}},
    ]

    issues = collect_issues(mock_client, "owner/repo", max_issues=10)
    assert len(issues) == 1
    assert issues[0]["number"] == 101
    assert "pull_request" not in issues[0]


def test_collect_releases():
    mock_client = MagicMock(spec=GitHubClient)
    mock_client.get_paginated.return_value = [
        {"id": 1, "tag_name": "v1.0.0", "name": "Release 1.0"}
    ]
    releases = collect_releases(mock_client, "owner/repo", max_releases=5)
    assert len(releases) == 1
    assert releases[0]["tag_name"] == "v1.0.0"


def test_collect_pull_requests():
    mock_client = MagicMock(spec=GitHubClient)
    mock_client.get_paginated.return_value = [
        {"id": 10, "number": 55, "title": "Fix bug", "state": "closed"}
    ]
    prs = collect_pull_requests(mock_client, "owner/repo", max_prs=5)
    assert len(prs) == 1
    assert prs[0]["number"] == 55


def test_collect_commits():
    mock_client = MagicMock(spec=GitHubClient)
    mock_client.get_paginated.return_value = [
        {"sha": "abcdef123456", "commit": {"message": "Initial commit"}}
    ]
    commits = collect_commits(mock_client, "owner/repo", max_commits=5)
    assert len(commits) == 1
    assert commits[0]["sha"] == "abcdef123456"


def test_write_jsonl(tmp_path: Path):
    target_file = tmp_path / "test.jsonl"
    data = [{"id": 1, "name": "Item 1"}, {"id": 2, "name": "Item 2"}]
    count = write_jsonl(target_file, data)
    assert count == 2

    lines = target_file.read_text(encoding="utf-8").strip().split("\n")
    assert len(lines) == 2
    assert json.loads(lines[0])["name"] == "Item 1"
    assert json.loads(lines[1])["name"] == "Item 2"


@patch("src.ingestion.pipeline.GitHubClient")
def test_run_ingestion_pipeline(mock_client_cls, tmp_path: Path):
    mock_client = MagicMock()
    mock_client_cls.return_value.__enter__.return_value = mock_client
    mock_client.rate_limit_remaining = 5000

    mock_client.get_paginated.side_effect = [
        [{"id": 1, "tag_name": "v1.0"}],             # releases
        [{"id": 2, "number": 20, "state": "closed"}], # PRs
        [{"sha": "c0ffee", "commit": {"message": "test"}}], # commits
    ]
    # For issues
    mock_client.get.side_effect = [
        [{"id": 3, "number": 30, "title": "Issue 30"}], # issues
        {"content": "I2Rlc3Q=", "path": "README.md", "sha": "123"}, # readme (base64 of '#dest')
        {"default_branch": "main"}, # repo info
        {"tree": []}, # git tree
    ]

    manifest = run_ingestion(
        repository="test-org/test-repo",
        output_dir=tmp_path,
        max_releases=1,
        max_prs=1,
        max_issues=1,
        max_commits=1,
        max_docs=1,
    )

    assert manifest["status"] == "completed"
    assert manifest["repository"] == "test-org/test-repo"
    assert manifest["counts"]["releases"] == 1
    assert manifest["counts"]["pull_requests"] == 1
    assert manifest["counts"]["issues"] == 1
    assert (tmp_path / "manifest.json").exists()
