"""Unit tests for deals-monitor core logic (no external network required)."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from src.fetchers.appstore_api import parse_itunes_lookup
from src.fetchers.free_models_api import (
    parse_opencode_go_free_models,
    parse_openrouter_free_models,
)
from src.fetchers.github_repos import _is_noisy_commit
from src.fetchers.rss_feeds import parse_feed
from src.fetchers.telegram_channels import parse_telegram_channel_html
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
        sections = (
            "free_models_apis",
            "appstore_watches",
            "github_repos",
            "rss_feeds",
            "telegram_channels",
            "web_watches",
        )
        for sec in sections:
            self.assertIn(sec, data)
        all_sources = [s for section in sections for s in data[section]]
        ids = [s["id"] for s in all_sources]
        self.assertEqual(len(ids), len(set(ids)), "Source IDs must be unique")
        for s in all_sources:
            self.assertEqual(
                s.get("origin"),
                "first-party",
                f"Default source {s['id']} must be first-party",
            )

    def test_telegram_channel_parser(self) -> None:
        sample_html = """
        <div class="tgme_widget_message" data-post="openai_demo/101">
          <div class="tgme_widget_message_text">Free API credits promo!<br>Use code TEST</div>
          <time datetime="2026-12-24T01:00:00+00:00"></time>
        </div>
        """
        posts = parse_telegram_channel_html(sample_html)
        self.assertEqual(len(posts), 1)
        self.assertEqual(posts[0]["post_id"], "openai_demo/101")
        self.assertEqual(posts[0]["url"], "https://t.me/openai_demo/101")
        self.assertIn("Free API credits promo!", posts[0]["summary"])

    def test_first_party_parsers(self) -> None:
        or_models = parse_openrouter_free_models(
            {
                "data": [
                    {
                        "id": "demo/model-a:free",
                        "name": "Demo Free Model",
                        "context_length": 128000,
                        "pricing": {"prompt": "0", "completion": "0"},
                        "created": 1798000000,
                    },
                    {
                        "id": "demo/paid",
                        "name": "Paid Model",
                        "pricing": {"prompt": "0.000001", "completion": "0.000002"},
                    },
                ]
            }
        )
        self.assertEqual(len(or_models), 1)
        self.assertEqual(or_models[0]["model_id"], "demo/model-a:free")

        oc_models = parse_opencode_go_free_models(
            {
                "data": [
                    {
                        "id": "demo-free",
                        "name": "Demo Go Free",
                        "cost": {"text": {"input": {"price": 0}, "output": {"price": 0}}},
                    },
                    {
                        "id": "demo-paid",
                        "name": "Demo Go Paid",
                        "cost": {"text": {"input": {"price": 1.5}, "output": {"price": 3.0}}},
                    },
                ]
            }
        )
        self.assertEqual(len(oc_models), 1)
        self.assertEqual(oc_models[0]["model_id"], "opencode-go/demo-free")

        apple = parse_itunes_lookup(
            {
                "results": [
                    {
                        "trackId": 904237743,
                        "trackName": "Things 3",
                        "price": 9.99,
                        "formattedPrice": "$9.99",
                        "currency": "USD",
                        "trackViewUrl": "https://apps.apple.com/us/app/id904237743",
                    }
                ]
            }
        )
        self.assertIn("904237743", apple)
        self.assertEqual(apple["904237743"]["price"], 9.99)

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
            write_html_dashboard(
                dashboard,
                items,
                updated_at="2026-12-23T04:00:00Z",
                source_count=35,
                free_models=[
                    {
                        "provider": "OpenRouter",
                        "model_id": "demo/model-a:free",
                        "name": "Demo Free",
                        "context": "128K",
                        "url": "https://openrouter.ai/demo/model-a",
                    }
                ],
                health={"ok_sources": 35, "total_sources": 35},
            )
            html_text = dashboard.read_text(encoding="utf-8")
            self.assertIn("Deals Monitor", html_text)
            self.assertIn("demo/model-a:free", html_text)
            self.assertIn("35 / 35 OK", html_text)
            self.assertNotIn("New Free Tier </script>", html_text)
            self.assertIn("<\\/script>", html_text)


if __name__ == "__main__":
    unittest.main()
