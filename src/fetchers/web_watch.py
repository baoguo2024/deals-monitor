"""Monitor arbitrary web pages for meaningful text changes (lightweight Changedetection)."""

from __future__ import annotations

import difflib
import hashlib
import html
import re
from datetime import datetime, timezone
from html.parser import HTMLParser
from typing import Any

from src.http_utils import fetch_text

BLOCK_TAGS = {
    "p", "div", "section", "article", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "br", "td", "th"
}
SKIP_TAGS = {"script", "style", "noscript", "svg", "template", "head"}


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._skip_depth = 0
        self._parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        low = tag.lower()
        if low in SKIP_TAGS:
            self._skip_depth += 1
        elif self._skip_depth == 0 and low in BLOCK_TAGS:
            self._parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        low = tag.lower()
        if low in SKIP_TAGS and self._skip_depth > 0:
            self._skip_depth -= 1
        elif self._skip_depth == 0 and low in BLOCK_TAGS:
            self._parts.append("\n")

    def handle_data(self, data: str) -> None:
        if self._skip_depth == 0:
            self._parts.append(data)

    def get_text(self) -> str:
        return "".join(self._parts)


def extract_clean_lines(
    raw_content: str,
    focus_regex: str | None = None,
    ignore_patterns: list[str] | None = None,
) -> list[str]:
    """Convert HTML or plain text into normalized, diff-friendly lines."""
    text = raw_content
    if "<html" in raw_content.lower() or "<body" in raw_content.lower() or "<div" in raw_content.lower():
        parser = _TextExtractor()
        parser.feed(raw_content)
        parser.close()
        text = parser.get_text()
    text = html.unescape(text)

    if focus_regex:
        match = re.search(focus_regex, text, flags=re.IGNORECASE | re.DOTALL)
        if match:
            text = match.group(0)

    for pattern in ignore_patterns or []:
        text = re.sub(pattern, "", text)

    lines: list[str] = []
    for raw_line in text.splitlines():
        cleaned = re.sub(r"\s+", " ", raw_line).strip()
        if len(cleaned) >= 2:
            lines.append(cleaned)
    return lines


def summarize_diff(old_lines: list[str], new_lines: list[str], max_changes: int = 6) -> str:
    """Create a concise human-readable diff summary of added/removed lines."""
    diff = difflib.unified_diff(old_lines, new_lines, lineterm="", n=0)
    added: list[str] = []
    removed: list[str] = []
    for line in diff:
        if line.startswith("+++") or line.startswith("---") or line.startswith("@@"):
            continue
        if line.startswith("+"):
            content = line[1:].strip()
            if content and content not in added:
                added.append(content[:100])
        elif line.startswith("-"):
            content = line[1:].strip()
            if content and content not in removed:
                removed.append(content[:100])

    parts: list[str] = []
    if added:
        parts.append("新增: " + " ; ".join(added[: max_changes // 2 or 3]))
    if removed:
        parts.append("移除: " + " ; ".join(removed[: max_changes // 2 or 2]))
    return " | ".join(parts) or "页面内容发生更新"


def check_web_watch(
    source: dict[str, Any],
    prev_state: dict[str, Any] | None,
    timeout: int = 20,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    """Return (notify_items, history_items, new_state) for a custom web watch."""
    raw = fetch_text(source["url"], timeout=timeout)
    lines = extract_clean_lines(
        raw,
        focus_regex=source.get("focus_regex"),
        ignore_patterns=source.get("ignore_patterns"),
    )
    normalized = "\n".join(lines)
    content_hash = hashlib.sha256(normalized.encode("utf-8")).hexdigest()
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    if prev_state and prev_state.get("hash") == content_hash:
        return [], [], prev_state

    # Store a compact snapshot (up to 400 lines) for future diff summaries.
    snapshot_lines = lines[:400]
    new_state = {
        "hash": content_hash,
        "checked_at": now_iso,
        "lines": snapshot_lines,
    }

    if not prev_state or not prev_state.get("hash"):
        return [], [], new_state

    old_lines = prev_state.get("lines") or []
    diff_summary = summarize_diff(old_lines, snapshot_lines)
    item = {
        "id": f"{source['id']}:{content_hash[:16]}",
        "source_id": source["id"],
        "source_name": source["name"],
        "category": source.get("category", "Pricing & Promo Watch"),
        "origin": source.get("origin", "first-party"),
        "title": f"Page updated: {source['name']}",
        "url": source["url"],
        "summary": diff_summary[:260],
        "published_at": now_iso,
    }
    return [item], [item], new_state
