import urllib.request
import json
import os

def check_counts(repo):
    token = os.environ.get("GITHUB_TOKEN")
    headers = {"User-Agent": "VeritasOps-Audit", "Accept": "application/vnd.github.v3+json"}
    if token:
        headers["Authorization"] = f"token {token}"
    
    # Check releases count
    req = urllib.request.Request(f"https://api.github.com/repos/{repo}/releases?per_page=100", headers=headers)
    with urllib.request.urlopen(req) as resp:
        rels = json.loads(resp.read().decode())
    
    # Check commit / tag
    req = urllib.request.Request(f"https://api.github.com/repos/{repo}/tags?per_page=10", headers=headers)
    with urllib.request.urlopen(req) as resp:
        tags = json.loads(resp.read().decode())

    print(f"Repo: {repo}")
    print(f"  Releases (page 1 up to 100): {len(rels)}")
    print(f"  Recent tags: {[t['name'] for t in tags[:5]]}")

if __name__ == "__main__":
    check_counts("langchain-ai/langgraph")
    check_counts("fastapi/fastapi")
