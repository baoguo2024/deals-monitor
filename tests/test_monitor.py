"""Unit tests for deals-monitor core logic (no external network required)."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from src.fetchers.rss_feeds import parse_feed
from src.fetchers.web_watch import extract_clean_lines, summarize_diff
from src.notifiers import format_markdown_digest
from src.renderer import END_MARKER, START_MARKER, update_readme, write_rss_feed


class TestDealsMonitor(unittest.TestCase):
    def test_parse_atom_feed(self) -> None:
        sample = """<?xml version="1.0" encoding="utf-8"?>
        <feed xmlns="http://www.w3.org/2005/Atom">
          <title>App Store Discounts</title>
          <entry>
            <id>app-1</id>
            <title>Pro Camera: ¥30 -&gt; ¥0</title>
            <link rel="alternate" href="https://apps.apple.com/cn/app/id123"/>
            <updated>2026-12-23T02:00:00Z</updated>
            <summary>&lt;p&gt;限时免费&lt;/p&gt;</summary>
          </entry>
        </feed>"""
        entries = parse_feed(sample)
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["entry_id"], "app-1")
        self.assertIn("Pro Camera", entries[0]["title"])
        self.assertEqual(entries[0]["summary"], "限时免费")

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

    def test_markdown_digest_and_renderers(self) -> None:
        items = [
            {
                "id": "x:1",
                "source_id": "x",
                "source_name": "Test Source",
                "category": "AI 免费额度",
                "title": "New Free Tier",
                "url": "https://example.com/free",
                "summary": "Includes 1M tokens/day",
                "published_at": "2026-12-23T04:00:00Z",
            }
        ]
        digest = format_markdown_digest(items)
        self.assertIn("AI 免费额度", digest)
        self.assertIn("New Free Tier", digest)

        with tempfile.TemporaryDirectory() as tmp:
            readme = Path(tmp) / "README.md"
            readme.write_text(f"# Demo\n\n{START_MARKER}\nold\n{END_MARKER}\n", encoding="utf-8")
            changed = update_readme(readme, items, updated_at="2026-12-23T04:00:00Z")
            self.assertTrue(changed)
            text = readme.read_text(encoding="utf-8")
            self.assertIn("New Free Tier", text)

            feed = Path(tmp) / "feed.xml"
            write_rss_feed(feed, items)
            feed_text = feed.read_text(encoding="utf-8")
            self.assertIn("<rss version=\"2.0\">", feed_text)
            self.assertIn("New Free Tier", feed_text)


if __name__ == "__main__":
    unittest.main()
