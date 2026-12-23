"""Render static GitHub Pages dashboard (index.html), RSS 2.0 feed (feed.xml), and optional README table."""

from __future__ import annotations

import html
import json
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

START_MARKER = "<!-- DEALS:START -->"
END_MARKER = "<!-- DEALS:END -->"
DEFAULT_REPO_URL = "https://github.com/baoguo2024/deals-monitor"
DEFAULT_SITE_URL = "https://baoguo2024.github.io/deals-monitor/"


def _escape_md(text: str) -> str:
    return (text or "").replace("|", "\\|").replace("\n", " ").strip()


def render_markdown_table(items: list[dict[str, Any]], updated_at: str, max_rows: int = 30) -> str:
    lines = [
        f"> Last updated (UTC): `{updated_at}` · `{len(items)}` tracked items",
        "",
        "| Category | Source | Title / Summary | Time (UTC) |",
        "| :--- | :--- | :--- | :--- |",
    ]
    for item in items[:max_rows]:
        cat = _escape_md(item.get("category", ""))
        src = _escape_md(item.get("source_name", ""))
        title = _escape_md(item.get("title", "Update"))[:90]
        url = item.get("url", "")
        summary = _escape_md(item.get("summary", ""))[:100]
        published = _escape_md((item.get("published_at") or "")[:16].replace("T", " "))
        link_cell = f"[{title}]({url})" if url else title
        if summary and summary != title:
            link_cell = f"{link_cell}<br><sub>{summary}</sub>"
        lines.append(f"| {cat} | {src} | {link_cell} | {published} |")

    if not items:
        lines.append("| - | - | Waiting for first run | - |")

    return "\n".join(lines)


def update_readme(readme_path: Path, items: list[dict[str, Any]], updated_at: str) -> bool:
    """Replace content between START_MARKER and END_MARKER in README.md if markers exist."""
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
    site_url: str = DEFAULT_SITE_URL,
    max_items: int = 50,
) -> None:
    """Generate a valid RSS 2.0 XML file for any RSS reader."""
    rss = ET.Element("rss", version="2.0")
    channel = ET.SubElement(rss, "channel")
    ET.SubElement(channel, "title").text = "Deals Monitor — Free AI APIs, Cloud Free Tiers & Deals Radar"
    ET.SubElement(channel, "link").text = site_url
    ET.SubElement(channel, "description").text = (
        "Open-source radar tracking free LLM API tiers, cloud free tiers, App Store discounts, and pricing page diffs."
    )
    ET.SubElement(channel, "lastBuildDate").text = datetime.now(timezone.utc).strftime(
        "%a, %d %b %Y %H:%M:%S +0000"
    )

    for item in items[:max_items]:
        node = ET.SubElement(channel, "item")
        cat = item.get("category", "Deal")
        title = item.get("title", "Update")
        ET.SubElement(node, "title").text = f"[{cat}] {title}"
        ET.SubElement(node, "link").text = item.get("url", site_url)
        ET.SubElement(node, "guid", isPermaLink="false").text = item.get("id", title)
        ET.SubElement(node, "category").text = cat
        ET.SubElement(node, "description").text = (
            f"{item.get('source_name', '')}: {item.get('summary', '')}"
        )
        if item.get("published_at"):
            ET.SubElement(node, "pubDate").text = item["published_at"]

    ET.indent(rss, space="  ")
    xml_bytes = ET.tostring(rss, encoding="utf-8", xml_declaration=True)
    feed_path.parent.mkdir(parents=True, exist_ok=True)
    feed_path.write_bytes(xml_bytes + b"\n")


def write_html_dashboard(
    html_path: Path,
    items: list[dict[str, Any]],
    updated_at: str,
    source_count: int = 0,
    repo_url: str = DEFAULT_REPO_URL,
) -> None:
    """Generate a zero-dependency responsive static dashboard for GitHub Pages."""
    # Prevent closing </script> tags in embedded JSON payload.
    safe_json = json.dumps(items, ensure_ascii=False).replace("</", "<\\/")
    safe_updated = html.escape(updated_at)
    safe_repo = html.escape(repo_url)

    page = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Deals Monitor — Free AI APIs, Cloud Free Tiers &amp; Pricing Radar</title>
  <meta name="description" content="Open-source automated monitor for free LLM API tiers, cloud free resources, App Store discounts, and pricing page changes." />
  <link rel="alternate" type="application/rss+xml" title="Deals Monitor RSS" href="./feed.xml" />
  <style>
    :root {{
      --bg: #0b1020;
      --surface: #121a2f;
      --surface-hover: #192440;
      --border: #243252;
      --text: #e6edf7;
      --muted: #93a4c3;
      --accent: #3b82f6;
      --accent-soft: rgba(59, 130, 246, 0.16);
      --green: #10b981;
      --radius: 12px;
    }}
    [data-theme="light"] {{
      --bg: #f6f8fc;
      --surface: #ffffff;
      --surface-hover: #f1f5fb;
      --border: #dce3f0;
      --text: #0f172a;
      --muted: #55647c;
      --accent: #2563eb;
      --accent-soft: rgba(37, 99, 235, 0.1);
      --green: #059669;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Inter, "Noto Sans SC", sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.55;
    }}
    .wrap {{
      max-width: 1040px;
      margin: 0 auto;
      padding: 28px 18px 64px;
    }}
    header {{
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: flex-start;
      gap: 16px;
      margin-bottom: 24px;
    }}
    h1 {{
      margin: 0 0 6px;
      font-size: 1.75rem;
      letter-spacing: -0.02em;
    }}
    .subtitle {{
      margin: 0;
      color: var(--muted);
      font-size: 0.95rem;
    }}
    .actions {{
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      align-items: center;
    }}
    .btn {{
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 8px 13px;
      border-radius: 9px;
      border: 1px solid var(--border);
      background: var(--surface);
      color: var(--text);
      text-decoration: none;
      font-size: 0.85rem;
      font-weight: 500;
      cursor: pointer;
    }}
    .btn:hover {{ background: var(--surface-hover); }}
    .btn-primary {{
      background: var(--accent);
      border-color: var(--accent);
      color: #fff;
    }}
    .btn-primary:hover {{ opacity: 0.92; background: var(--accent); }}
    .stats {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
      gap: 12px;
      margin-bottom: 20px;
    }}
    .stat-card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 14px 16px;
    }}
    .stat-label {{ color: var(--muted); font-size: 0.8rem; }}
    .stat-value {{ font-size: 1.25rem; font-weight: 700; margin-top: 2px; }}
    .controls {{
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
      align-items: center;
      margin-bottom: 18px;
    }}
    .search {{
      flex: 1 1 240px;
      padding: 10px 14px;
      border-radius: 10px;
      border: 1px solid var(--border);
      background: var(--surface);
      color: var(--text);
      font-size: 0.92rem;
    }}
    .search:focus {{ outline: 2px solid var(--accent); border-color: transparent; }}
    .chips {{
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      margin-bottom: 18px;
    }}
    .chip {{
      padding: 6px 12px;
      border-radius: 999px;
      border: 1px solid var(--border);
      background: var(--surface);
      color: var(--muted);
      font-size: 0.82rem;
      cursor: pointer;
    }}
    .chip.active {{
      background: var(--accent-soft);
      border-color: var(--accent);
      color: var(--accent);
      font-weight: 600;
    }}
    .list {{
      display: grid;
      gap: 12px;
    }}
    .card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 16px 18px;
      transition: border-color 0.15s ease, background 0.15s ease;
    }}
    .card:hover {{
      border-color: var(--accent);
      background: var(--surface-hover);
    }}
    .meta {{
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      align-items: center;
      margin-bottom: 6px;
      font-size: 0.78rem;
      color: var(--muted);
    }}
    .badge {{
      padding: 2px 9px;
      border-radius: 999px;
      background: var(--accent-soft);
      color: var(--accent);
      font-weight: 600;
    }}
    .badge-first-party {{
      padding: 2px 8px;
      border-radius: 999px;
      background: rgba(16, 185, 129, 0.15);
      color: var(--green);
      font-weight: 600;
    }}
    .source {{
      padding: 2px 8px;
      border-radius: 6px;
      border: 1px solid var(--border);
    }}
    .card-title {{
      display: block;
      font-size: 1.02rem;
      font-weight: 600;
      color: var(--text);
      text-decoration: none;
      margin-bottom: 4px;
      word-break: break-word;
    }}
    .card-title:hover {{ color: var(--accent); }}
    .summary {{
      margin: 0;
      font-size: 0.88rem;
      color: var(--muted);
      word-break: break-word;
    }}
    .empty {{
      text-align: center;
      padding: 40px 20px;
      color: var(--muted);
      border: 1px dashed var(--border);
      border-radius: var(--radius);
    }}
    footer {{
      margin-top: 40px;
      text-align: center;
      color: var(--muted);
      font-size: 0.82rem;
    }}
    footer a {{ color: var(--accent); text-decoration: none; }}
  </style>
</head>
<body>
  <div class="wrap">
    <header>
      <div>
        <h1>Deals Monitor</h1>
        <p class="subtitle">Open-source radar for free LLM APIs, cloud free tiers, App Store discounts &amp; pricing diffs.</p>
      </div>
      <div class="actions">
        <a class="btn" href="./feed.xml" target="_blank" rel="noopener">RSS Feed</a>
        <a class="btn" href="./data/latest_deals.json" target="_blank" rel="noopener">JSON API</a>
        <button class="btn" id="themeBtn" type="button">Theme</button>
        <a class="btn btn-primary" href="{safe_repo}" target="_blank" rel="noopener">GitHub</a>
      </div>
    </header>

    <section class="stats">
      <div class="stat-card">
        <div class="stat-label">Tracked Updates</div>
        <div class="stat-value" id="statTotal">{len(items)}</div>
      </div>
      <div class="stat-card">
        <div class="stat-label">Active Sources</div>
        <div class="stat-value">{source_count}</div>
      </div>
      <div class="stat-card">
        <div class="stat-label">Last Sync (UTC)</div>
        <div class="stat-value" style="font-size:0.95rem">{safe_updated}</div>
      </div>
    </section>

    <div class="controls">
      <input class="search" id="searchInput" type="search" placeholder="Search deals, models, apps, or sources..." aria-label="Search deals" />
    </div>
    <div class="chips" id="chips"></div>
    <main class="list" id="list"></main>

    <footer>
      Powered by <a href="{safe_repo}" target="_blank" rel="noopener">baoguo2024/deals-monitor</a> ·
      Zero-dependency Python + GitHub Actions · MIT License
    </footer>
  </div>

  <script>
    const ITEMS = {safe_json};
    let activeCategory = "ALL";
    let query = "";

    const themeBtn = document.getElementById("themeBtn");
    const savedTheme = localStorage.getItem("dm-theme");
    if (savedTheme) document.documentElement.setAttribute("data-theme", savedTheme);
    themeBtn.addEventListener("click", () => {{
      const next = document.documentElement.getAttribute("data-theme") === "light" ? "dark" : "light";
      document.documentElement.setAttribute("data-theme", next);
      localStorage.setItem("dm-theme", next);
    }});

    function escapeHtml(str) {{
      return String(str || "")
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;");
    }}

    function renderChips() {{
      const counts = {{ ALL: ITEMS.length }};
      for (const item of ITEMS) {{
        const c = item.category || "Other";
        counts[c] = (counts[c] || 0) + 1;
      }}
      const container = document.getElementById("chips");
      container.innerHTML = Object.entries(counts)
        .map(([cat, count]) => {{
          const label = cat === "ALL" ? "All" : cat;
          const cls = cat === activeCategory ? "chip active" : "chip";
          return `<button type="button" class="${{cls}}" data-cat="${{escapeHtml(cat)}}">${{escapeHtml(label)}} (${{count}})</button>`;
        }})
        .join("");
      container.querySelectorAll(".chip").forEach(btn => {{
        btn.addEventListener("click", () => {{
          activeCategory = btn.getAttribute("data-cat");
          renderChips();
          renderList();
        }});
      }});
    }}

    function renderList() {{
      const q = query.trim().toLowerCase();
      const filtered = ITEMS.filter(item => {{
        if (activeCategory !== "ALL" && (item.category || "Other") !== activeCategory) return false;
        if (!q) return true;
        const hay = `${{item.title || ""}} ${{item.summary || ""}} ${{item.source_name || ""}} ${{item.category || ""}}`.toLowerCase();
        return hay.includes(q);
      }});
      const list = document.getElementById("list");
      if (!filtered.length) {{
        list.innerHTML = '<div class="empty">No matching updates found.</div>';
        return;
      }}
      list.innerHTML = filtered
        .map(item => {{
          const ts = (item.published_at || "").slice(0, 16).replace("T", " ");
          const safeUrl = /^https?:\\/\\//i.test(item.url || "") ? escapeHtml(item.url) : "#";
          const originBadge = item.origin === "first-party"
            ? '<span class="badge-first-party">First-Party</span>'
            : "";
          return `
            <article class="card">
              <div class="meta">
                <span class="badge">${{escapeHtml(item.category || "Deal")}}</span>
                ${{originBadge}}
                <span class="source">${{escapeHtml(item.source_name || "")}}</span>
                <span>${{escapeHtml(ts)}}</span>
              </div>
              <a class="card-title" href="${{safeUrl}}" target="_blank" rel="noopener noreferrer">${{escapeHtml(item.title || "Update")}}</a>
              <p class="summary">${{escapeHtml(item.summary || "")}}</p>
            </article>
          `;
        }})
        .join("");
    }}

    document.getElementById("searchInput").addEventListener("input", e => {{
      query = e.target.value;
      renderList();
    }});

    renderChips();
    renderList();
  </script>
</body>
</html>
"""
    html_path.parent.mkdir(parents=True, exist_ok=True)
    html_path.write_text(page, encoding="utf-8")
