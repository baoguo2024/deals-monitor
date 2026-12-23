"""Monitor upstream GitHub repositories for new commits."""

from __future__ import annotations

import os
import re
from typing import Any

from src.http_utils import fetch_json

URL_PATTERN = re.compile(r"https?://[^\s\)\]>\"'`]+")


def _github_headers() -> dict[str, str]:
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token.strip()}"
    return headers


def _extract_commit_added_links(repo: str, sha: str, timeout: int) -> list[str]:
    """Fetch a single commit patch and extract up to 5 newly added external URLs."""
    try:
        detail = fetch_json(
            f"https://api.github.com/repos/{repo}/commits/{sha}",
            headers=_github_headers(),
            timeout=timeout,
            retries=1,
        )
    except Exception:
        return []

    links: list[str] = []
    seen: set[str] = set()
    for file_info in detail.get("files", [])[:5]:
        patch = file_info.get("patch") or ""
        for line in patch.splitlines():
            if not line.startswith("+") or line.startswith("+++"):
                continue
            for match in URL_PATTERN.findall(line):
                cleaned = match.rstrip(".,;:")
                if cleaned not in seen and "github.com/assets" not in cleaned:
                    seen.add(cleaned)
                    links.append(cleaned)
                    if len(links) >= 5:
                        return links
    return links


DEFAULT_IGNORE_COMMIT_PATTERNS = [
    r"\bdependabot\b",
    r"\brenovate\b",
    r"^chore\(deps",
    r"^merge branch ['\"]main['\"] into dependabot",
]


def _is_noisy_commit(first_line: str, extra_patterns: list[str] | None = None) -> bool:
    patterns = DEFAULT_IGNORE_COMMIT_PATTERNS + (extra_patterns or [])
    return any(re.search(pat, first_line, flags=re.IGNORECASE) for pat in patterns)


def check_github_repo(
    source: dict[str, Any],
    prev_state: dict[str, Any] | None,
    timeout: int = 20,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    """Return (notify_items, history_items, new_state) for a GitHub repo source."""
    repo = source["repo"]
    branch = source.get("branch", "main")
    max_commits = int(source.get("max_commits", 3))
    extra_ignore = source.get("ignore_commit_patterns") or []
    url = f"https://api.github.com/repos/{repo}/commits?sha={branch}&per_page={max_commits}"

    commits = fetch_json(url, headers=_github_headers(), timeout=timeout)
    if not isinstance(commits, list) or not commits:
        return [], [], prev_state or {}

    last_sha = (prev_state or {}).get("last_sha")
    seen_shas = set((prev_state or {}).get("seen_shas", []))
    is_baseline = not last_sha

    new_commits: list[dict[str, Any]] = []
    for commit in commits:
        sha = commit.get("sha", "")
        if not sha:
            continue
        if sha == last_sha or sha in seen_shas:
            break
        new_commits.append(commit)

    items: list[dict[str, Any]] = []
    for commit in new_commits:
        sha = commit["sha"]
        commit_obj = commit.get("commit", {})
        message = (commit_obj.get("message") or "").strip()
        first_line = message.splitlines()[0] if message else f"New commit {sha[:7]}"
        if _is_noisy_commit(first_line, extra_ignore):
            continue
        published = (
            (commit_obj.get("committer") or {}).get("date")
            or (commit_obj.get("author") or {}).get("date")
            or ""
        )
        html_url = commit.get("html_url") or f"https://github.com/{repo}/commit/{sha}"

        summary_parts = [f"仓库 `{repo}` 更新 (`{sha[:7]}`)"]
        if not is_baseline:
            added_links = _extract_commit_added_links(repo, sha, timeout=timeout)
            if added_links:
                summary_parts.append("新增链接: " + ", ".join(added_links[:3]))

        items.append(
            {
                "id": f"{source['id']}:{sha}",
                "source_id": source["id"],
                "source_name": source["name"],
                "category": source.get("category", "Open Source"),
                "origin": source.get("origin", "community"),
                "title": first_line[:180],
                "url": html_url,
                "summary": " | ".join(summary_parts),
                "published_at": published,
            }
        )

    latest_sha = commits[0].get("sha", last_sha or "")
    updated_seen = [c.get("sha") for c in commits if c.get("sha")]
    for old_sha in (prev_state or {}).get("seen_shas", []):
        if old_sha not in updated_seen and len(updated_seen) < 30:
            updated_seen.append(old_sha)

    new_state = {
        "last_sha": latest_sha,
        "seen_shas": updated_seen,
    }

    if is_baseline:
        # Seed README/RSS with up to 2 recent commits without spamming webhooks.
        return [], items[:2], new_state
    return items, items, new_state
