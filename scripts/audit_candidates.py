import urllib.request
import json
import os
import sys

CANDIDATES = [
    "tiangolo/fastapi",
    "langchain-ai/langgraph",
    "qdrant/qdrant"
]

def get_json(url):
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "VeritasOps-Audit",
            "Accept": "application/vnd.github.v3+json"
        }
    )
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        req.add_header("Authorization", f"token {token}")
    try:
        with urllib.request.urlopen(req) as resp:
            return json.loads(resp.read().decode())
    except Exception as e:
        return {"error": str(e)}

def audit_repo(repo):
    print(f"\n==========================================")
    print(f"AUDITING: {repo}")
    print(f"==========================================")
    
    # 1. Basic repo info
    repo_data = get_json(f"https://api.github.com/repos/{repo}")
    if "error" in repo_data:
        print(f"Failed to fetch repo data: {repo_data['error']}")
        return
    
    print(f"Description: {repo_data.get('description')}")
    print(f"License: {repo_data.get('license', {}).get('spdx_id')}")
    print(f"Open Issues / PRs: {repo_data.get('open_issues_count')}")
    print(f"Default Branch: {repo_data.get('default_branch')}")
    
    # 2. Latest releases
    releases = get_json(f"https://api.github.com/repos/{repo}/releases?per_page=3")
    if isinstance(releases, list) and releases:
        print(f"\n--- Recent Releases ({len(releases)}) ---")
        for rel in releases[:2]:
            tag = rel.get('tag_name')
            name = rel.get('name')
            body = rel.get('body', '')[:300].replace('\n', ' ')
            print(f"Tag: {tag} | Name: {name}")
            print(f"Excerpt: {body}...\n")
    else:
        print("No releases found or error.")

    # 3. Sample closed PR
    prs = get_json(f"https://api.github.com/repos/{repo}/pulls?state=closed&per_page=3")
    if isinstance(prs, list) and prs:
        print(f"--- Sample Closed PR ---")
        pr = prs[0]
        pr_num = pr.get('number')
        pr_title = pr.get('title')
        pr_url = pr.get('html_url')
        pr_body = (pr.get('body') or '')[:300].replace('\n', ' ')
        merged_at = pr.get('merged_at')
        print(f"PR #{pr_num}: {pr_title}")
        print(f"URL: {pr_url}")
        print(f"Merged At: {merged_at}")
        print(f"Excerpt: {pr_body}...\n")

    # 4. Sample closed Issue
    issues = get_json(f"https://api.github.com/repos/{repo}/issues?state=closed&per_page=5")
    if isinstance(issues, list) and issues:
        # filter out PRs from issues endpoint
        actual_issues = [i for i in issues if "pull_request" not in i]
        if actual_issues:
            iss = actual_issues[0]
            print(f"--- Sample Closed Issue ---")
            print(f"Issue #{iss.get('number')}: {iss.get('title')}")
            print(f"URL: {iss.get('html_url')}")
            print(f"Labels: {[l['name'] for l in iss.get('labels', [])]}")
            body = (iss.get('body') or '')[:300].replace('\n', ' ')
            print(f"Excerpt: {body}...\n")

if __name__ == "__main__":
    for repo in CANDIDATES:
        audit_repo(repo)

