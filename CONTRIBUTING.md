# Contributing to Deals Monitor

Thank you for considering contributing to **Deals Monitor**!

## Ways to Contribute

1. **Suggest or add reliable public sources**: Open a [Source Request](https://github.com/baoguo2024/deals-monitor/issues/new?template=source_request.md) or submit a PR updating `config/sources.json`.
   - Only legitimate, publicly accessible free tiers, official pricing pages, open-source lists, and authorized discount feeds are accepted.
   - Do not submit paywall bypasses, pirated software, leaked credentials, or gray-market sources.
2. **Add new fetchers or notification channels**: Keep runtime dependencies at zero (Python 3.10+ standard library) unless a strong architectural reason is discussed in an issue first.
3. **Improve the static dashboard or documentation**: Enhancements to `src/renderer.py`, accessibility, tests, or docs are always welcome.

## Development Workflow

```bash
git clone https://github.com/baoguo2024/deals-monitor.git
cd deals-monitor

# Run unit tests
python -m unittest discover -s tests -v

# Validate sources JSON
python -m json.tool config/sources.json > /dev/null

# Test locally without writing files or pushing notifications
python -m src.monitor --dry-run
```

## Pull Request Checklist

- All unit tests pass (`python -m unittest discover -s tests -v`).
- No secrets, tokens, or personal webhook URLs are committed.
- Generated artifacts (`_site/`, `data/`, `feed.xml`, `index.html`) are **not** committed to `main` — they are published exclusively to `gh-pages`.
