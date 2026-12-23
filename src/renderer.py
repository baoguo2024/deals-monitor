"""Render README.md live dashboard section and RSS 2.0 feed.xml."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

START_MARKER = "<!-- DEALS:START -->"
END_MARKER = "<!-- DEALS:END -->"


def _escape_md(text: str) -> str:
    return (text or "").replace("|", "\\|").replace("\n", " ").strip()


def render_markdown_table(items: list[dict[str, Any]], updated_at: str, max_rows: int = 30) -> str:
    lines = [
        f"> 最后自动更新（UTC）：`{updated_at}` · 共记录 `{len(items)}` 条动态",
        "",
        "| 分类 | 来源 | 标题 / 变动摘要 | 时间 |",
        "| :--- | :--- | :--- | :--- |",
    ]
    for item in items[:max_rows]:
        cat = _escape_md(item.get("category", ""))
        src = _escape_md(item.get("source_name", ""))
        title = _escape_md(item.get("title", "新动态"))[:90]
        url = item.get("url", "")
        summary = _escape_md(item.get("summary", ""))[:100]
        published = _escape_md((item.get("published_at") or "")[:16].replace("T", " "))
        link_cell = f"[{title}]({url})" if url else title
        if summary and summary != title:
            link_cell = f"{link_cell}<br><sub>{summary}</sub>"
        lines.append(f"| {cat} | {src} | {link_cell} | {published} |")

    if not items:
        lines.append("| - | - | 暂无记录，等待首次抓取 | - |")

    return "\n".join(lines)


def update_readme(readme_path: Path, items: list[dict[str, Any]], updated_at: str) -> bool:
    """Replace content between START_MARKER and END_MARKER in README.md."""
    if not readme_path.exists():
        return False
    original = readme_path.read_text(encoding="utf-8")
    if START_MARKER not in original or END_MARKER not in original:
        return False

    table_md = render_markdown_table(items, updated_at=updated_at)
    prefix, rest = original.split(START_MARKER, 1)
    _, suffix = rest.split(END_MARKER, 1)
    updated = f"{prefix}{START_MARKER}\n{table_md}\n{END_MARKER}{suffix}"
    if updated == original:
        return False
    readme_path.write_text(updated, encoding="utf-8")
    return True


def write_rss_feed(
    feed_path: Path,
    items: list[dict[str, Any]],
    repo_url: str = "https://github.com/baoguo2024/deals-monitor",
    max_items: int = 50,
) -> None:
    """Generate a valid RSS 2.0 XML file so users can subscribe via any RSS reader."""
    rss = ET.Element("rss", version="2.0")
    channel = ET.SubElement(rss, "channel")
    ET.SubElement(channel, "title").text = "Deals Monitor - AI / 开发资源 / 限免与优惠监控"
    ET.SubElement(channel, "link").text = repo_url
    ET.SubElement(channel, "description").text = (
        "自动追踪免费 AI 模型额度、开发者免费资源、App Store 限免以及自定义优惠网页变动。"
    )
    ET.SubElement(channel, "lastBuildDate").text = datetime.now(timezone.utc).strftime(
        "%a, %d %b %Y %H:%M:%S +0000"
    )

    for item in items[:max_items]:
        node = ET.SubElement(channel, "item")
        cat = item.get("category", "优惠")
        title = item.get("title", "新动态")
        ET.SubElement(node, "title").text = f"[{cat}] {title}"
        ET.SubElement(node, "link").text = item.get("url", repo_url)
        ET.SubElement(node, "guid", isPermaLink="false").text = item.get("id", title)
        ET.SubElement(node, "category").text = cat
        ET.SubElement(node, "description").text = (
            f"{item.get('source_name', '')}: {item.get('summary', '')}"
        )
        if item.get("published_at"):
            ET.SubElement(node, "pubDate").text = item["published_at"]

    ET.indent(rss, space="  ")
    xml_bytes = ET.tostring(rss, encoding="utf-8", xml_declaration=True)
    feed_path.write_bytes(xml_bytes + b"\n")
