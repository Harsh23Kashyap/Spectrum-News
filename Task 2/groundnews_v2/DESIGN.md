# Ground News Scraper v2 — Design Spec

**Status:** Design approved 2026-07-19. Spec doc written. **Not yet implemented.**
**Constraint:** No edits to any file outside `Task 2/groundnews_v2/`. Existing `Task 2/` pipeline stays as-is.

---

## 1. Why a v2

The existing 5-stage Ground News pipeline (`Task 2/First Test/`, `Coding/`, `Corrected Scraping/`, `Cleaned Dataset/`, `Output Combine/`) is fragile in two ways the user is hitting:

1. **Data loss.** The scrape writes JSONL to `/content/` in Colab (ephemeral). 598 of 750 attempted URLs have no surviving data — only the progress JSON (queue/seen/done/written) made it back to the repo.
2. **Latency.** The scraper launches a new headless Chromium for every batch, waits 60s on `#bias-ratings` per page, paces 1.3–3.7s between pages, and runs single-threaded. A 750-URL run is ~40+ minutes minimum, and any session-kill loses the in-flight batch.

The user wants: **build a new scraper on top of the existing approach (Playwright) that fixes the latency, is fault-tolerant, and doesn't touch the existing code**.

---

## 2. Architecture

A standalone package in `Task 2/groundnews_v2/`. Runs locally (Python 3.11+) or in Colab — auto-detects via `Path("/content/drive").exists()`.

```
Task 2/groundnews_v2/
├── __main__.py         # entry point + CLI
├── config.py           # env / CLI / defaults (N=8, pacing, paths)
├── scraper.py          # browser lifecycle, asyncio N=8 page nav
├── parser.py           # DOM → record (bias, factuality, ownership)
├── wal.py              # write-ahead log + atomic checkpoint
├── queue_manager.py    # URL queue w/ retry semantics + seen-set
├── storage_state.py    # login state, validation, refresh hook
├── diagnostic.py       # one-shot tool to probe live DOM, print selectors
├── tests/
│   ├── test_wal.py
│   ├── test_queue_manager.py
│   └── fixtures/       # saved HTML snapshots for parser tests
└── README.md           # how to run, env vars, troubleshooting
```

**Separation of concerns:**
- `scraper.py` knows Playwright. Nothing else does.
- `parser.py` knows the Ground News DOM. Takes raw HTML + a Page object, returns a `Record`. Testable without a browser.
- `wal.py` knows persistence. WAL is one JSON per line, `fsync()` per write.
- `queue_manager.py` is the single owner of "what to scrape next." On startup it rebuilds queue state from the WAL.
- No global state, no module-level singletons. Each component is a class with a constructor that takes its dependencies.

---

## 3. Data flow & checkpointing

### Lifecycle of one URL

```
queue.pop() → Scraper.scrape(url) → Parser.parse(page) → Record
                                                       ↓
                        [validation: outlet present? bias present?]
                                                       ↓
                            ┌─── valid → WAL.append(record) → checkpoint
                            │
                            └─── invalid → retry_queue.append(url) + WAL.append({url, error})
```

### WAL format (append-only, one JSON per line, fsync per write)

```jsonl
{"kind": "success", "id": 501, "ts": 1737000000, "url": "...", "outlet": "...", "media_bias": {...}, "factuality": {...}, "ownership": "...", "partial": false}
{"kind": "error",   "id": 502, "ts": 1737000001, "url": "...", "error": "nav_timeout", "attempts": 3}
{"kind": "checkpoint", "queue": [...], "seen_count": N, "done_count": M, "next_id": 503, "ts": ...}
{"kind": "anti_bot", "ts": ..., "url": "...", "http_status": 429, "n_after": 4}
{"kind": "auth_stale", "ts": ..., "reason": "redirect_to_login"}
```

### On startup

1. Read WAL line-by-line. Rebuild in-memory `done_set` and `retry_queue` from records.
2. Load the most recent `checkpoint` line.
3. If checkpoint is missing or stale, fall back to existing `*_progress.json` files in `Task 2/.../JSON/` (backward compat — we don't have to re-derive what we already know).

### On every successful record (4 writes, all atomic)

1. `wal.fsync(jsonl_line)` — durable in <50ms.
2. In-memory `done_set.add(url)`, `next_id += 1`.
3. Every 50 records: write a new `checkpoint` line to WAL and `os.replace(tmp, checkpoint_path)` to a separate human-readable progress file.

### Failure modes & recovery

| Failure | What happens | Recovery |
|---|---|---|
| Colab kills session mid-scrape | Up to 8 in-flight records lost; everything in WAL is safe | Restart, replay WAL, skip done URLs |
| Browser context dies (`storage_state` expired) | Detect via auth-page redirect or 401; capture cookies before death | Mark session `STALE` in WAL, prompt re-auth on next start |
| `page.goto` times out for one URL | Other 7 keep going | That URL goes to `retry_queue` with attempt count |
| 8 concurrent `page.goto` triggers anti-bot | Some pages return 403/429; check `http_status` in record | Back off: reduce N to 4 for next 20 URLs, then retry |
| Storage state corrupt | `storage_state.py` validates JSON shape on load | If invalid, force re-login before any scrape starts |

**Why this is fault-tolerant:**
- WAL is the source of truth. Anything in WAL is permanent.
- Checkpoint file is just a human-readable snapshot for inspection.
- A Colab restart at any point loses only what's currently in-flight (≤8 records).
- No URLs ever get marked `done` until their record is in the WAL.

---

## 4. Error handling & retry policy

### Error classes

| Error | Detection | Action |
|---|---|---|
| **Network / 5xx** | `page.goto` raises, or `http_status >= 500` | Retry with exponential backoff (1s, 2s, 4s). After 3 attempts → `retry_queue` for next pass. |
| **Timeout** | `asyncio.TimeoutError` after 45s | 1 retry immediately. If still fails → `retry_queue`. Don't count as `done`. |
| **403 / 429 (anti-bot)** | `http_status in {403, 429}` | **Pause the whole run** for 60s. Log warning. If seen 3+ times in a row, halve concurrency (`N = max(1, N // 2)`) for the rest of the run. |
| **Auth expired (401, or page has "Sign In")** | URL redirect to `/login` or `http_status == 401` | Mark session `STALE` in WAL. Stop the run gracefully. Next start: prompt re-auth. |
| **Parse failure (cards missing)** | Outlet empty after timeout; `media_bias.average` empty | Record what we got, mark `partial=True`, write to WAL anyway. Don't discard partial data. |
| **Storage state corrupt** | JSON parse error or missing `cookies` key | Force re-auth. |
| **Out of memory** | OOM exception in browser | Catch, restart browser with 1 page, continue from WAL. |

### Retry queue mechanics

- A `retry_queue` is a list of `(url, attempts, last_error, last_tried_at)`.
- Popped in **LIFO order** so the most recent failure retries first (a transient outage will have cleared by the time we come back).
- A URL only enters `retry_queue` after exhausting in-flight retries. **Never** marked `done` until success or max-retry cap (10 attempts) → then moved to a `dead_letter` file for manual review.
- Between retry attempts: minimum 30s gap, plus `retry_count × 60s` cool-off if the failure was 403/429.

### Concurrency control

- Default `N=8` (configurable via `--concurrency` CLI flag or `GROUNDNEWS_N` env var).
- A single `asyncio.Semaphore(N)` gates `page.goto` calls.
- All 8 pages share the same `BrowserContext` and `storage_state`.
- After every 50 successful records, take a 10s breath (no page.goto, just yield) to look like human traffic.

### Pacing

- Per-page: 200ms minimum gap from `goto` start to next `goto` start within the same worker (drift, not fixed sleep).
- Inter-page between distinct URLs: 50–150ms random jitter.
- Every 40 records: a 5s "thinking" pause.
- Every 200 records: a 30s "long" pause (lets any rate-limit window expire).

### Observability (printed + written to `run.log`)

```
[boot] N=8, seed=wpo, WAL=…, checkpoint every 50 records
[scrape] #501 ground.news/interest/wpo → outlet=… bias=… factuality=… (1.2s)
[retry] #517 timeout, attempt 2/3, retrying in 4s
[anti-bot] 429 detected, pausing 60s; reducing N=8→4
[auth] session expired, stopping run cleanly, run `reauth` to refresh
```

---

## 5. Testing approach & MVP scope

### MVP order (what we build first)

1. **`storage_state.py`** — load + validate, with a `reauth` CLI subcommand that opens noVNC like the old flow but writes to a stable path.
2. **`wal.py`** — append, replay, atomic checkpoint. Pure file I/O, no browser. Unit-testable.
3. **`queue_manager.py`** — build queue from a seed list (configurable), consume from WAL on startup, emit to retry/dead-letter.
4. **`diagnostic.py`** — open a URL, print actual `<h1>`, `#bias-ratings` text, badge classes, ownership card structure. Lets us see what the live DOM looks like today before we lock in selectors.
5. **`parser.py`** — take a `playwright.Page`, return a `Record`. Adapted to whatever `diagnostic.py` revealed.
6. **`scraper.py`** — single browser, asyncio, N=8 semaphore. Orchestrates the loop.
7. **`__main__.py` + `config.py`** — CLI: `python -m groundnews_v2 scrape --seed wpo --max 750 --concurrency 8`.

### Testing approach (3 levels)

1. **Unit tests** (no browser):
   - `tests/test_wal.py` — write 1000 lines, kill mid-write, replay → assert no duplicates, no missing.
   - `tests/test_queue_manager.py` — feed fake WAL, assert seen/done/retry split is correct.
   - `tests/test_parser.py` — feed saved HTML fixtures (one per known good URL pattern), assert record shape.

2. **Diagnostic test** (live, 1 URL):
   - `python -m groundnews_v2 diagnostic --url https://ground.news/interest/the-washington-post`
   - Opens the URL, prints the actual DOM structure. **Required step before we write `parser.py`.**

3. **Smoke test** (live, 10 URLs):
   - `python -m groundnews_v2 scrape --seed wpo --max 10 --concurrency 4`
   - Validates the full pipeline end-to-end. Asserts: 10 records in WAL, no records in dead_letter, all 10 have outlet.

### Success criteria — "we've fixed it" means

| Metric | Current state | Target |
|---|---|---|
| 750 URLs total run time | ~40+ min (lost data mid-run) | < 12 min (750 ÷ 8 × ~2s per page) |
| Records lost to crash | All in-flight (entire run) | ≤ 8 (one batch) |
| Records with `outlet` empty | 0–20% (per batch, varies) | < 2% |
| Records with `media_bias.average` empty | ~20% | < 2% |
| Records with `factuality.average` empty | ~20% | < 2% |
| Recoverable from session-kill | No — all data lost | Yes — replay WAL, resume |
| Idempotent re-run | No — duplicates likely | Yes — skip URLs already in WAL |

### Out of scope (explicitly)

- Re-designing the parser to extract `factuality.by_source`. (Ground News may not show per-source factuality at all; the field is 0% in the surviving 152 records. If `diagnostic.py` shows it's there, we add it. If not, we drop the field.)
- Changing the existing 5 stages in `Task 2/`.
- Migrating the 152 surviving `groundnews_final.jsonl` records into the new schema (separate `migrate.py` later if needed).
- A full re-crawl of the missing 598 URLs (that's a follow-up run, not the design itself).

---

## 6. Deliverable path

- All code goes in `Task 2/groundnews_v2/`. No file outside this directory is modified.
- `README.md` explains how to run, the env vars, the diagnostic flow, the failure modes.
- First commit message: `groundnews v2: standalone latency+FT scraper (no edits to existing Task 2 code)`.
- Phase order: spec → `storage_state` → `wal` + unit tests → `queue_manager` + unit tests → `diagnostic` → live DOM inspection → `parser` + fixture tests → `scraper` → `__main__` + smoke test.

---

## 7. Key risks acknowledged

- **Ground News may serve different content to headless Chromium.** Mitigated by `diagnostic.py` before parser design.
- **`storage_state.json` may expire mid-run.** Mitigated by 401/redirect detection → graceful stop → re-auth.
- **8 concurrent `page.goto` may trigger anti-bot.** Mitigated by 429 detection → halve N to 4. If still 429, halve to 1.
- **DOM has changed since the original scrape.** Mitigated by `diagnostic.py` printing the live structure before we lock in selectors. Brittle selectors are explicitly out of scope of *this* design; we build the parser to be testable so it can be re-tuned.

---

## 8. Why not just rewrite the existing pipeline?

The user said "we are scraping it without touching any of the existing code." Reasons to honor that:

1. The existing 5 stages are committed. Touching them would dirty the git history for a side project the user may not want to publish.
2. The new design (WAL, asyncio, single browser) is structurally different. A rewrite-in-place would be a much bigger diff than a clean new package.
3. We can ship the v2 alongside, then migrate later if/when it's proven.

---

## 9. Open questions for implementation phase

These can be decided during coding, not now:

- Exact CLI shape (argparse vs. typer).
- Where the WAL lives by default (`./groundnews_v2/wal/` vs. config-driven).
- Whether to also support a `--seed-list path/to/file.txt` mode for batch seeding.
- Whether `migrate.py` (porting the 152 surviving records) is in v2.0 or a separate ticket.
