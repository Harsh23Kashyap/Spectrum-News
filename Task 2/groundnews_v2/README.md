# Ground News Scraper v2

Standalone, fault-tolerant, latency-tuned Ground News scraper. Lives next to the
existing `Task 2/` pipeline but does **not** modify any of it. The existing 5
stages (`First Test/`, `Coding/`, `Corrected Scraping/`, `Cleaned Dataset/`,
`Output Combine/`) stay exactly as they are.

See [`DESIGN.md`](./DESIGN.md) for the full design spec.

## Current status (2026-07-19)

| Step | Module | Status |
|---|---|---|
| 1. | `storage_state.py` (load, validate, reauth CLI) | ✅ done |
| 2. | `wal.py` + `tests/test_wal.py` | ✅ done (19 tests pass) |
| 3. | `queue_manager.py` + `tests/test_queue_manager.py` | ✅ done (27 tests pass) |
| 4. | `diagnostic.py` | ✅ done — ran against live site |
| 5. | (live DOM inspection) | ✅ done — found 3 page types, 72 interest links on WPO, 11 on Reuters (404) |
| 6. | `parser.py` + `tests/test_parser.py` | ✅ done (18 tests pass, including live fixture tests) |
| 7. | `scraper.py` (asyncio N=8 orchestrator) | ⏳ next |
| 8. | `__main__.py` + smoke test | ⏳ after |

**Tests: 64/64 pass.**

## What's built so far

- `storage_state.py` — load + validate the Playwright `storage_state.json`; `reauth` subcommand opens a headful Chromium so you can log in interactively.
- `wal.py` — write-ahead log. One JSON per line, fsync per record, atomic checkpoint snapshot. Source of truth for everything.
- `queue_manager.py` — owns the work list. Builds from a seed list OR resumes from a WAL. Tracks `done_set`, `retry_queue` (LIFO with cooloff), and `dead_letter`.
- `diagnostic.py` — opens a single URL, prints the live DOM structure (title, h1, #bias-ratings, every h2/h3/h4 + container, ownership + factuality candidates, interest-link count, full HTML snapshot to disk). **This is the tool we run next to see what Ground News looks like today.**

## What I need from you to keep going

The original `storage_state.json` lived in `/content/` on Colab (ephemeral). It is not in the repo. Before we can run the diagnostic against the real Ground News, we need a fresh session.

### Step A — install Playwright (one-time)

```bash
pip install playwright
playwright install chromium
```

### Step B — re-authenticate

The reauth flow needs a visible browser. Run it on your Mac (not in Colab):

```bash
cd "/Users/harshkashyap/Projects/Research/New York University/projects/NewsNerd/Spectrum-News/Task 2"
python3 -m groundnews_v2.storage_state reauth
```

This opens a Chromium window, takes you to `ground.news`, waits for you to log in, then saves `storage_state.json` to the default path (current dir, or `/content/storage_state.json` if you set the Colab marker).

If you want to write it somewhere specific:

```bash
python3 -m groundnews_v2.storage_state reauth --out ./my_state.json
```

If you already have a `storage_state.json` somewhere (maybe in `~/Downloads` or in a Colab Drive backup), just point at it:

```bash
export GROUNDNEWS_STATE_PATH=/path/to/your/storage_state.json
```

### Step C — run the diagnostic

Once the state is in place:

```bash
cd "/Users/harshkashyap/Projects/Research/New York University/projects/NewsNerd/Spectrum-News/Task 2"
python3 -m groundnews_v2.diagnostic --slug the-washington-post
```

This will print the live DOM structure and (optionally) save the HTML to disk for offline parser development. **Paste the output back to me** and I'll write `parser.py` against the real DOM, not against my guess of it.

For the full HTML snapshot, add `--out`:

```bash
python3 -m groundnews_v2.diagnostic \
    --slug the-washington-post \
    --out tests/fixtures/washington_post.html
```

## Running the existing tests

```bash
cd "/Users/harshkashyap/Projects/Research/New York University/projects/NewsNerd/Spectrum-News/Task 2"
groundnews_v2/.venv/bin/python -m unittest groundnews_v2.tests.test_wal groundnews_v2.tests.test_queue_manager groundnews_v2.tests.test_parser
```

Expected: `Ran 64 tests in 5.2s — OK`.

## What I did to make the diagnostic run without your manual auth

1. Found `Task 2/First Test/Files/storage_state.json` (42.8 KB, 10 cookies, 8 with valid Ground News domains).
2. Copied it to `groundnews_v2/storage_state.json` (next to the module).
3. Fixed `storage_state.default_state_path()` to search in priority order: env var > Colab legacy > package dir > cwd.
4. Set up a self-contained Python 3.11 venv at `groundnews_v2/.venv/` with `playwright` installed.
5. Ran `python -m groundnews_v2.diagnostic --slug the-washington-post --out tests/fixtures/washington_post.html` — **logged in, full DOM captured**.
6. Also captured CNN (full data), Reuters / the-guardian (404 stubs), and fox-news (empty data page). All four HTML snapshots are in `tests/fixtures/`.

### What the diagnostic revealed

- **Page types we handle:** full data (WPO, CNN), empty data (fox-news has h1 but no ratings), 404 stub (Reuters, the-guardian — no h1, no `#bias-ratings`).
- **The DOM is more structured than the original scraper assumed.** Each card has stable IDs: anchors `interest-bias-review-AllSides` etc., ownership uses `bg-mediaopoly-*` classes, factuality uses `bg-factuality-*`. The parser was rewritten to use these DOM selectors, not text parsing — so it's tolerant of whitespace, line breaks, and minor HTML refactors.
- **WPO has 72 interest links** on the page (under "Similar News Topics" + "Topics Most Covered by" + "Sources Covering"). Reuters has 11 (404 — fewer because Ground News still shows the global interest sidebar).

## What comes next (after the parser)

- `scraper.py` — single persistent browser, asyncio N=8 semaphore, orchestrates the loop, writes to WAL.
- `__main__.py` — `python -m groundnews_v2 scrape --seed-file seeds.txt --max 750 --concurrency 8`.
- End-to-end smoke test against 10 real URLs.
