"""Zero-auth fetcher for public Telegram channels via t.me/s/<channel>."""

from __future__ import annotations

import html
import re
from typing import Any

from src.http_utils import fetch_text

POST_BLOCK_RE = re.compile(
    r'data-post="(?P<post_id>[^"]+)"(?P<body>.*?)(?=data-post="|$)',
    flags=re.DOTALL,
)
TEXT_RE = re.compile(
    r'<div class="tgme_widget_message_text[^"]*"[^>]*>(?P<text>.*?)</div>',
    flags=re.DOTALL,
)
TIME_RE = re.compile(r'<time[^>]+datetime="(?P<dt>[^"]+)"')
TAG_RE = re.compile(r"<[^>]+>")
WS_RE = re.compile(r"\s+")


def _clean_html(raw: str) -> str:
    text = re.sub(r"<br\s*/?>", "\n", raw or "", flags=re.IGNORECASE)
    text = TAG_RE.sub(" ", text)
    text = html.unescape(text)
    return WS_RE.sub(" ", text).strip()


def parse_telegram_channel_html(page_html: str) -> list[dict[str, str]]:
    """Extract posts from a public Telegram channel web preview page."""
    posts: list[dict[str, str]] = []
    for match in POST_BLOCK_RE.finditer(page_html):
        post_id = match.group("post_id").strip()
        body = match.group("body")
        text_match = TEXT_RE.search(body)
        if not text_match:
            continue
        cleaned = _clean_html(text_match.group("text"))
        if not cleaned:
            continue
        time_match = TIME_RE.search(body)
        published_at = (time_match.group("dt").strip() if time_match else "")
        posts.append(
            {
                "post_id": post_id,
                "title": cleaned[:110],
                "summary": cleaned[:240],
                "url": f"https://t.me/{post_id}",
                "published_at": published_at,
            }
        )
    posts.reverse()  # Newest first
    return posts


def check_telegram_channel(
    source: dict[str, Any],
    prev_state: dict[str, Any] | None,
    timeout: int = 20,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    """Return (notify_items, history_items, new_state) for a public Telegram channel."""
    channel = str(source["channel"]).lstrip("@").strip()
    url = f"https://t.me/s/{channel}"
    page_html = fetch_text(url, timeout=timeout)
    posts = parse_telegram_channel_html(page_html)

    max_entries = int(source.get("max_entries", 10))
    include_keywords = [k.lower() for k in (source.get("include_keywords") or [])]
    exclude_keywords = [k.lower() for k in (source.get("exclude_keywords") or [])]

    seen_ids = list((prev_state or {}).get("seen_ids", []))
    seen_set = set(seen_ids)
    is_baseline = len(seen_ids) == 0

    matched: list[dict[str, Any]] = []
    new_seen: list[str] = []

    for post in posts[:max_entries]:
        pid = post["post_id"]
        new_seen.append(pid)
        if pid in seen_set:
            continue
        hay = post["summary"].lower()
        if include_keywords and not any(kw in hay for kw in include_keywords):
            continue
        if exclude_keywords and any(kw in hay for kw in exclude_keywords):
            continue
        matched.append(
            {
                "id": f"{source['id']}:{pid}",
                "source_id": source["id"],
                "source_name": source["name"],
                "category": source.get("category", "Official Channels"),
                "origin": source.get("origin", "first-party"),
                "title": post["title"],
                "url": post["url"],
                "summary": post["summary"],
                "published_at": post["published_at"],
            }
        )

    merged_seen = list(dict.fromkeys(new_seen + seen_ids))[:200]
    new_state = {"seen_ids": merged_seen}

    if is_baseline:
        return [], matched[:2], new_state
    return matched, matched, new_state
