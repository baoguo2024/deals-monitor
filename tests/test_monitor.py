"""Unit tests for deals-monitor core logic (no external network required)."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from src.fetchers.github_repos import _is_noisy_commit
from src.fetchers.rss_feeds import parse_feed
from src.fetchers.web_watch import extract_clean_lines, summarize_diff
from src.notifiers import (
    _sign_dingtalk,
    _sign_feishu,
    format_markdown_digest,
    format_plain_digest,
)
from src.renderer import (
    END_MARKER,
    START_MARKER,
    update_readme,
    write_html_dashboard,
    write_rss_feed,
)


class TestDealsMonitor(unittest.TestCase):
    def test_sources_config_is_valid(self) -> None:
        config_path = Path(__file__).resolve().parent.parent / "config" / "sources.json"
        data = json.loads(config_path.read_text(encoding="utf-8"))
        self.assertIn("github_repos", data)
        self.assertIn("rss_feeds", data)
        self.assertIn("web_watches", data)
        ids = [
            s["id"]
            for section in ("github_repos", "rss_feeds", "web_watches")
            for s in data[section]
        ]
        self.assertEqual(len(ids), len(set(ids)), "Source IDs must be unique")

    def test_noisy_commit_filter(self) -> None:
        self.assertTrue(_is_noisy_commit("Merge pull request #10 from org/dependabot/npm/foo"))
        self.assertTrue(_is_noisy_commit("chore(deps): bump requests"))
        self.assertFalse(_is_noisy_commit("Add new free LLM provider with 1M tokens/day"))

    def test_parse_atom_feed(self) -> None:
        sample = """<?xml version="1.0" encoding="utf-8"?>
        <feed xmlns="http://www.w3.org/2005/Atom">
          <title>App Store Discounts</title>
          <entry>
            <id>app-1</id>
            <title>Pro Camera: ¥30 -&gt; ¥0</title>
            <link rel="alternate" href="https://apps.apple.com/cn/app/id123"/>
            <updated>2026-12-23T02:00:00Z</updated>
            <summary>&lt;p&gt;Free for limited time&lt;/p&gt;</summary>
          </entry>
        </feed>"""
        entries = parse_feed(sample)
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["entry_id"], "app-1")
        self.assertIn("Pro Camera", entries[0]["title"])
        self.assertEqual(entries[0]["summary"], "Free for limited time")

    def test_parse_rss2_feed(self) -> None:
        sample = """<?xml version="1.0" encoding="UTF-8"?>
        <rss version="2.0"><channel><title>Deals</title>
          <item>
            <guid>deal-42</guid>
            <title>Free API Credit $20</title>
            <link>https://example.com/deal</link>
            <description>&lt;b&gt;New promo&lt;/b&gt;</description>
            <pubDate>Wed, 23 Dec 2026 02:00:00 GMT</pubDate>
          </item>
        </channel></rss>"""
        entries = parse_feed(sample)
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["entry_id"], "deal-42")
        self.assertEqual(entries[0]["summary"], "New promo")
        self.assertEqual(entries[0]["published_at"], "2026-12-23T02:00:00Z")

    def test_web_watch_extract_and_diff(self) -> None:
        html_v1 = "<html><head><script>var x=1;</script></head><body><h1>Pricing</h1><p>Plus: $20/month</p></body></html>"
        html_v2 = "<html><head><script>var x=2;</script></head><body><h1>Pricing</h1><p>Plus: $15/month promo</p></body></html>"
        lines1 = extract_clean_lines(html_v1)
        lines2 = extract_clean_lines(html_v2)
        self.assertEqual(lines1, ["Pricing", "Plus: $20/month"])
        diff_summary = summarize_diff(lines1, lines2)
        self.assertIn("$15/month promo", diff_summary)
        self.assertIn("$20/month", diff_summary)

    def test_notifier_format_and_signing(self) -> None:
        items = [
            {
                "id": "x:1",
                "source_id": "x",
                "source_name": "Test Source",
                "category": "Free AI APIs",
                "title": "New Free Tier",
                "url": "https://example.com/free",
                "summary": "Includes 1M tokens/day",
                "published_at": "2026-12-23T04:00:00Z",
            }
        ]
        md = format_markdown_digest(items)
        plain = format_plain_digest(items)
        self.assertIn("Free AI APIs", md)
        self.assertIn("https://example.com/free", plain)
        self.assertTrue(len(_sign_dingtalk("SECtest", 1700000000000)) > 10)
        self.assertTrue(len(_sign_feishu("secret", 1700000000)) > 10)

    def test_renderers_readme_rss_and_html(self) -> None:
        items = [
            {
                "id": "x:1",
                "source_id": "x",
                "source_name": "Test Source",
                "category": "Free AI APIs",
                "title": "New Free Tier </script>",
                "url": "https://example.com/free",
                "summary": "Includes 1M tokens/day",
                "published_at": "2026-12-23T04:00:00Z",
            }
        ]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            readme = root / "README.md"
            readme.write_text(f"# Demo\n\n{START_MARKER}\nold\n{END_MARKER}\n", encoding="utf-8")
            changed = update_readme(readme, items, updated_at="2026-12-23T04:00:00Z")
            self.assertTrue(changed)
            self.assertIn("New Free Tier", readme.read_text(encoding="utf-8"))

            feed = root / "feed.xml"
            write_rss_feed(feed, items)
            feed_text = feed.read_text(encoding="utf-8")
            self.assertIn('<rss version="2.0">', feed_text)
            self.assertIn("New Free Tier", feed_text)

            dashboard = root / "index.html"
            write_html_dashboard(dashboard, items, updated_at="2026-12-23T04:00:00Z", source_count=10)
            html_text = dashboard.read_text(encoding="utf-8")
            self.assertIn("Deals Monitor", html_text)
            self.assertNotIn("New Free Tier </script>", html_text)
            self.assertIn("<\\/script>", html_text)


if __name__ == "__main__":
    unittest.main()
