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
    ET.SubElement(channel, "title").text = "Deals Monitor — 100% First-Party AI, Cloud & Pricing Radar"
    ET.SubElement(channel, "link").text = site_url
    ET.SubElement(channel, "description").text = (
        "100% first-party open-source radar tracking official free LLM APIs, cloud free tiers, App Store prices, and pricing page diffs."
    )
    ET.SubElement(channel, "lastBuildDate").text = datetime.now(timezone.utc).strftime(
        "%a, %d %b %Y %H:%M:%S +0000"
    )

    for item in items[:max_items]:
        node = ET.SubElement(channel, "item")
        cat = item.get("category", "Update")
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
    free_models: list[dict[str, Any]] | None = None,
    health: dict[str, Any] | None = None,
) -> None:
    """Generate a zero-dependency responsive static dashboard for GitHub Pages."""
    models = free_models or []
    safe_items_json = json.dumps(items, ensure_ascii=False).replace("</", "<\\/")
    safe_models_json = json.dumps(models, ensure_ascii=False).replace("</", "<\\/")
    safe_updated = html.escape(updated_at)
    safe_repo = html.escape(repo_url)

    ok_sources = (health or {}).get("ok_sources", source_count)
    total_sources = (health or {}).get("total_sources", source_count)
    health_color = "var(--green)" if ok_sources == total_sources else "#f59e0b"

    page = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Deals Monitor — 100% First-Party AI, Cloud &amp; Pricing Radar</title>
  <meta name="description" content="100% first-party open-source radar tracking official free LLM APIs, cloud free tiers, App Store prices, and pricing page changes." />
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
      --green-soft: rgba(16, 185, 129, 0.15);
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
      --green-soft: rgba(5, 150, 105, 0.12);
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
      max-width: 1080px;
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
    h2 {{
      margin: 28px 0 12px;
      font-size: 1.15rem;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
    }}
    .subtitle {{
      margin: 0;
      color: var(--muted);
      font-size: 0.94rem;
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
      font-size: 0.84rem;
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
      grid-template-columns: repeat(auto-fit, minmax(175px, 1fr));
      gap: 12px;
      margin-bottom: 22px;
    }}
    .stat-card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 14px 16px;
    }}
    .stat-label {{ color: var(--muted); font-size: 0.78rem; }}
    .stat-value {{ font-size: 1.25rem; font-weight: 700; margin-top: 2px; }}
    .models-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(290px, 1fr));
      gap: 10px;
      margin-bottom: 28px;
    }}
    .model-card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 12px 14px;
      display: flex;
      flex-direction: column;
      gap: 6px;
    }}
    .model-top {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 8px;
      font-size: 0.76rem;
    }}
    .model-name {{
      font-weight: 600;
      font-size: 0.92rem;
      color: var(--text);
      text-decoration: none;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }}
    .model-name:hover {{ color: var(--accent); }}
    .model-id-row {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 8px;
      background: var(--bg);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 5px 8px;
    }}
    .model-id {{
      font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
      font-size: 0.78rem;
      color: var(--muted);
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }}
    .copy-btn {{
      flex-shrink: 0;
      border: 1px solid var(--border);
      background: var(--surface);
      color: var(--text);
      border-radius: 6px;
      padding: 3px 8px;
      font-size: 0.74rem;
      cursor: pointer;
    }}
    .copy-btn:hover {{ border-color: var(--accent); color: var(--accent); }}
    .controls {{
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
      align-items: center;
      margin-bottom: 14px;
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
      margin-bottom: 16px;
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
      background: var(--green-soft);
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
      padding: 36px 20px;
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
        <p class="subtitle">100% first-party open-source radar for live $0 LLM APIs, cloud free tiers, App Store prices &amp; official pricing diffs.</p>
      </div>
      <div class="actions">
        <a class="btn" href="./feed.xml" target="_blank" rel="noopener">RSS Feed</a>
        <a class="btn" href="./data/free_models.json" target="_blank" rel="noopener">Free Models JSON</a>
        <a class="btn" href="./data/latest_deals.json" target="_blank" rel="noopener">Updates JSON</a>
        <button class="btn" id="themeBtn" type="button">Theme</button>
        <a class="btn btn-primary" href="{safe_repo}" target="_blank" rel="noopener">GitHub</a>
      </div>
    </header>

    <section class="stats">
      <div class="stat-card">
        <div class="stat-label">Live $0 Free Models</div>
        <div class="stat-value" style="color:var(--green)">{len(models)}</div>
      </div>
      <div class="stat-card">
        <div class="stat-label">Official Sources Health</div>
        <div class="stat-value" style="color:{health_color}">{ok_sources} / {total_sources} OK</div>
      </div>
      <div class="stat-card">
        <div class="stat-label">Tracked Updates</div>
        <div class="stat-value">{len(items)}</div>
      </div>
      <div class="stat-card">
        <div class="stat-label">Last Sync (UTC)</div>
        <div class="stat-value" style="font-size:0.92rem">{safe_updated}</div>
      </div>
    </section>

    <section id="freeModelsSection">
      <h2>
        <span>Live $0 Free LLM Models (Direct Official APIs)</span>
        <span class="badge-first-party">Auto-verified every 30 min</span>
      </h2>
      <div class="models-grid" id="modelsGrid"></div>
    </section>

    <h2><span>Recent Official Updates &amp; Pricing Changes</span></h2>
    <div class="controls">
      <input class="search" id="searchInput" type="search" placeholder="Search updates, models, providers, or pricing diffs..." aria-label="Search updates" />
    </div>
    <div class="chips" id="chips"></div>
    <main class="list" id="list"></main>

    <footer>
      Powered by <a href="{safe_repo}" target="_blank" rel="noopener">baoguo2024/deals-monitor</a> ·
      100% First-Party Sources · Zero-Dependency Python + GitHub Actions · MIT License
    </footer>
  </div>

  <script>
    const ITEMS = {safe_items_json};
    const FREE_MODELS = {safe_models_json};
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

    function renderFreeModels() {{
      const section = document.getElementById("freeModelsSection");
      const grid = document.getElementById("modelsGrid");
      if (!FREE_MODELS.length) {{
        section.style.display = "none";
        return;
      }}
      grid.innerHTML = FREE_MODELS.map((m, idx) => {{
        const safeUrl = /^https?:\\/\\//i.test(m.url || "") ? escapeHtml(m.url) : "#";
        const ctx = m.context ? `<span class="source">${{escapeHtml(m.context)}}</span>` : "";
        return `
          <div class="model-card">
            <div class="model-top">
              <span class="badge-first-party">${{escapeHtml(m.provider || "Official")}}</span>
              ${{ctx}}
            </div>
            <a class="model-name" href="${{safeUrl}}" target="_blank" rel="noopener noreferrer" title="${{escapeHtml(m.name)}}">${{escapeHtml(m.name)}}</a>
            <div class="model-id-row">
              <span class="model-id" title="${{escapeHtml(m.model_id)}}">${{escapeHtml(m.model_id)}}</span>
              <button class="copy-btn" type="button" data-copy-idx="${{idx}}">Copy ID</button>
            </div>
          </div>
        `;
      }}).join("");

      grid.querySelectorAll(".copy-btn").forEach(btn => {{
        btn.addEventListener("click", async () => {{
          const m = FREE_MODELS[Number(btn.getAttribute("data-copy-idx"))];
          if (!m) return;
          try {{
            await navigator.clipboard.writeText(m.model_id);
            const prev = btn.textContent;
            btn.textContent = "Copied!";
            setTimeout(() => {{ btn.textContent = prev; }}, 1200);
          }} catch (_) {{}}
        }});
      }});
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
                <span class="badge">${{escapeHtml(item.category || "Update")}}</span>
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

    renderFreeModels();
    renderChips();
    renderList();
  </script>
</body>
</html>
"""
    html_path.parent.mkdir(parents=True, exist_ok=True)
    html_path.write_text(page, encoding="utf-8")
