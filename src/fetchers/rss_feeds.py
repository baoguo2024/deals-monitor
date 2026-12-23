"""Monitor RSS 2.0 and Atom feeds (e.g., App Store Discounts, AI announcements)."""

from __future__ import annotations

import hashlib
import html
import re
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from typing import Any

from src.http_utils import fetch_text

TAG_RE = re.compile(r"<[^>]+>")
WS_RE = re.compile(r"\s+")


def _strip_html(raw: str) -> str:
    text = TAG_RE.sub(" ", raw or "")
    text = html.unescape(text)
    return WS_RE.sub(" ", text).strip()


def _normalize_date(raw: str) -> str:
    value = (raw or "").strip()
    if not value:
        return ""
    if "T" in value and (value.endswith("Z") or "+" in value[10:]):
        return value
    try:
        dt = parsedate_to_datetime(value)
        return dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    except Exception:
        return value


def _local_tag(tag: str) -> str:
    if "}" in tag:
        return tag.split("}", 1)[1]
    return tag


def parse_feed(xml_text: str) -> list[dict[str, str]]:
    """Parse Atom or RSS 2.0 XML into normalized entry dicts."""
    root = ET.fromstring(xml_text.strip().encode("utf-8"))
    root_name = _local_tag(root.tag).lower()
    entries: list[dict[str, str]] = []

    if root_name == "feed":
        for child in root:
            if _local_tag(child.tag) != "entry":
                continue
            entry_id = ""
            title = ""
            link = ""
            summary = ""
            published = ""
            for elem in child:
                name = _local_tag(elem.tag)
                if name == "id":
                    entry_id = (elem.text or "").strip()
                elif name == "title":
                    title = _strip_html(elem.text or "")
                elif name == "link":
                    href = elem.attrib.get("href", "").strip()
                    rel = elem.attrib.get("rel", "alternate")
                    if href and (not link or rel == "alternate"):
                        link = href
                elif name in ("summary", "content") and not summary:
                    summary = _strip_html(elem.text or "")
                elif name in ("updated", "published") and not published:
                    published = _normalize_date(elem.text or "")
            if not entry_id:
                entry_id = link or hashlib.sha256(f"{title}|{published}".encode("utf-8")).hexdigest()[:16]
            entries.append(
                {
                    "entry_id": entry_id,
                    "title": title or "(无标题)",
                    "url": link,
                    "summary": summary[:220],
                    "published_at": published,
                }
            )
    else:
        channel = None
        for child in root:
            if _local_tag(child.tag) == "channel":
                channel = child
                break
        container = channel if channel is not None else root
        for child in container:
            if _local_tag(child.tag) != "item":
                continue
            entry_id = ""
            title = ""
            link = ""
            summary = ""
            published = ""
            for elem in child:
                name = _local_tag(elem.tag)
                if name == "guid":
                    entry_id = (elem.text or "").strip()
                elif name == "title":
                    title = _strip_html(elem.text or "")
                elif name == "link":
                    link = (elem.text or "").strip()
                elif name in ("description", "encoded") and not summary:
                    summary = _strip_html(elem.text or "")
                elif name in ("pubDate", "date") and not published:
                    published = _normalize_date(elem.text or "")
            if not entry_id:
                entry_id = link or hashlib.sha256(f"{title}|{published}".encode("utf-8")).hexdigest()[:16]
            entries.append(
                {
                    "entry_id": entry_id,
                    "title": title or "(无标题)",
                    "url": link,
                    "summary": summary[:220],
                    "published_at": published,
                }
            )

    return entries


def _matches_keywords(
    title: str,
    summary: str,
    include_keywords: list[str],
    exclude_keywords: list[str],
) -> bool:
    haystack = f"{title} {summary}".lower()
    if include_keywords and not any(kw.lower() in haystack for kw in include_keywords):
        return False
    if exclude_keywords and any(kw.lower() in haystack for kw in exclude_keywords):
        return False
    return True


def check_rss_feed(
    source: dict[str, Any],
    prev_state: dict[str, Any] | None,
    timeout: int = 20,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    """Return (notify_items, history_items, new_state) for an RSS/Atom feed."""
    xml_text = fetch_text(source["url"], timeout=timeout)
    raw_entries = parse_feed(xml_text)

    max_entries = int(source.get("max_entries", 10))
    include_keywords = source.get("include_keywords") or []
    exclude_keywords = source.get("exclude_keywords") or []

    seen_ids = list((prev_state or {}).get("seen_ids", []))
    seen_set = set(seen_ids)
    is_baseline = len(seen_ids) == 0

    matched_items: list[dict[str, Any]] = []
    new_seen_ids: list[str] = []

    for entry in raw_entries[:max_entries]:
        eid = entry["entry_id"]
        new_seen_ids.append(eid)
        if eid in seen_set:
            continue
        if not _matches_keywords(
            entry["title"], entry["summary"], include_keywords, exclude_keywords
        ):
            continue
        matched_items.append(
            {
                "id": f"{source['id']}:{hashlib.sha256(eid.encode('utf-8')).hexdigest()[:16]}",
                "source_id": source["id"],
                "source_name": source["name"],
                "category": source.get("category", "RSS Feed"),
                "origin": source.get("origin", "first-party"),
                "title": entry["title"][:180],
                "url": entry["url"] or source["url"],
                "summary": entry["summary"] or f"From {source['name']}",
                "published_at": entry["published_at"],
            }
        )

    merged_seen = list(dict.fromkeys(new_seen_ids + seen_ids))[:200]
    new_state = {"seen_ids": merged_seen}

    if is_baseline:
        return [], matched_items[:3], new_state
    return matched_items, matched_items, new_state
