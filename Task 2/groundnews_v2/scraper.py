"""Ground News scraper orchestrator.

A single persistent Chromium, N=8 concurrent pages, asyncio. The scraper:

  - Boots a single BrowserContext from the storage_state.
  - Spawns N Pages, all sharing the same context.
  - Reads the next (url, id) from the QueueManager.
  - Navigates with an asyncio.Semaphore gate (so at most N are in flight).
  - Runs the parser, writes a record to the WAL.
  - Discovers new /interest/ links from the BFS sections and pushes them
    to the queue.
  - Detects 403/429 -> anti-bot (halve N, pause).
  - Detects 401/login-redirect -> auth-stale (graceful stop).

The scraper is the only component that knows about Playwright AND the WAL
AND the queue. Every other module is a leaf.
"""

from __future__ import annotations

import asyncio
import json
import logging
import random
import re
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Awaitable, Callable, Dict, List, Optional, Set, Tuple

from .parser import parse as parse_page
from .queue_manager import QueueManager
from .wal import (
    WalWriter,
)


# --- Logging ---------------------------------------------------------------

logger = logging.getLogger("groundnews_v2")


# --- Constants -------------------------------------------------------------

NAV_TIMEOUT_MS = 45_000
HARD_TIMEOUT_SECS = 120  # worst-case per page
GOTO_MIN_GAP_SECS = 0.20  # min gap between page.goto calls (any worker)
INTER_PAGE_JITTER_SECS = (0.05, 0.15)
THINKING_PAUSE_EVERY = 40
THINKING_PAUSE_SECS = 5.0
LONG_PAUSE_EVERY = 200
LONG_PAUSE_SECS = 30.0
ANTI_BOT_HALVE_THRESHOLD = 3
ANTI_BOT_PAUSE_SECS = 60
AUTH_STALE_DONE = "[DONE]"  # sentinel used in session_status


# --- Helpers ---------------------------------------------------------------


def _slug_from_url(url: str) -> str:
    """Extract the slug from a Ground News interest URL."""
    s = str(url or "").strip()
    m = re.search(r"/interest/([^/?#]+)", s)
    return m.group(1) if m else s


async def _looks_like_anti_bot_response(page, http_status: Optional[int]) -> bool:
    """Return True if the response looks like an anti-bot challenge."""
    if http_status is not None and http_status in (401, 403, 429):
        return True
    try:
        url = page.url or ""
    except Exception:
        url = ""
    if "/interest/" in (url or "") and "/login" not in (url or ""):
        return False
    try:
        body = (await page.content() or "").lower()
    except Exception:
        body = ""
    needles = ("captcha", "unusual traffic", "are you a robot", "access denied", "rate limit")
    return any(n in body for n in needles)


async def _looks_like_login_wall(page) -> bool:
    """Return True if the page redirected to a login wall."""
    try:
        url = (page.url or "").lower()
    except Exception:
        url = ""
    if "login" in url or "sign-in" in url or "signin" in url:
        return True
    try:
        if (await page.locator("input[type='password']").count()) > 0:
            return True
    except Exception:
        pass
    return False


_INTEREST_LINK_LOCATOR = "a[href*='/interest/']"


async def _extract_interest_links(page) -> List[str]:
    """Return /interest/ slugs from the BFS sections (Similar Topics + Sources)."""
    out: Set[str] = set()
    try:
        locs = page.locator(_INTEREST_LINK_LOCATOR)
        n = await locs.count()
        for i in range(min(n, 200)):
            try:
                href = await locs.nth(i).get_attribute("href")
            except Exception:
                continue
            if not href:
                continue
            m = re.search(r"/interest/([^/?#]+)", href)
            if m:
                out.add(m.group(1))
    except Exception:
        pass
    return sorted(out)


# --- Statistics -----------------------------------------------------------


@dataclass
class RunStats:
    started_at: float = field(default_factory=time.time)
    ended_at: float = 0.0
    pages_attempted: int = 0
    pages_succeeded: int = 0
    pages_partial: int = 0
    pages_errored: int = 0
    pages_retried: int = 0
    pages_dead_letter: int = 0
    anti_bot_events: int = 0
    auth_stale: bool = False
    current_n: int = 0
    queue_size: int = 0
    done_count: int = 0
    new_links_discovered: int = 0
    navigation_seconds_total: float = 0.0
    parse_seconds_total: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        d = {
            "started_at_epoch": self.started_at,
            "ended_at_epoch": self.ended_at,
            "elapsed_seconds": round(self.ended_at - self.started_at, 3) if self.ended_at else 0.0,
            "pages_attempted": self.pages_attempted,
            "pages_succeeded": self.pages_succeeded,
            "pages_partial": self.pages_partial,
            "pages_errored": self.pages_errored,
            "pages_retried": self.pages_retried,
            "pages_dead_letter": self.pages_dead_letter,
            "anti_bot_events": self.anti_bot_events,
            "auth_stale": self.auth_stale,
            "current_n": self.current_n,
            "queue_size": self.queue_size,
            "done_count": self.done_count,
            "new_links_discovered": self.new_links_discovered,
            "navigation_seconds_total": round(self.navigation_seconds_total, 3),
            "parse_seconds_total": round(self.parse_seconds_total, 3),
        }
        return d


# --- The main runner ------------------------------------------------------


@dataclass
class ScraperConfig:
    seed_slugs: Tuple[str, ...] = ("the-washington-post",)
    max_unique: Optional[int] = None
    initial_n: int = 8
    wal_path: Path = field(default_factory=lambda: Path("groundnews_v2.wal.jsonl"))
    storage_state_path: Optional[Path] = None
    run_id: str = field(default_factory=lambda: f"run-{uuid.uuid4().hex[:8]}")
    pacing: bool = True
    collect_interest_links: bool = True


class Scraper:
    def __init__(self, config: ScraperConfig, queue: QueueManager, wal: WalWriter):
        self.cfg = config
        self.qm = queue
        self.wal = wal
        self.stats = RunStats(current_n=config.initial_n)
        self._stop = asyncio.Event()  # type: ignore[var-annotated]
        self._sem: Optional[asyncio.Semaphore] = None
        self._last_goto_at = 0.0
        self._last_checkpoint_at = 0.0
        self._lock = asyncio.Lock()

    # --- Lifecycle --------------------------------------------------------

    def request_stop(self) -> None:
        self._stop.set()

    async def _check_stop(self) -> bool:
        if self._stop.is_set():
            return True
        if self.qm.is_finished():
            return True
        if self.qm.max_unique is not None and len(self.qm.done) >= self.qm.max_unique:
            return True
        return False

    # --- Core worker -------------------------------------------------------

    async def _process_one(self, page, url: str, rid: int) -> None:
        """Navigate to `url`, parse, write to WAL, push new links."""
        if await self._check_stop():
            return

        # Per-worker gap so we never fire two gotos faster than GOTO_MIN_GAP_SECS.
        now = time.perf_counter()
        gap = GOTO_MIN_GAP_SECS - (now - self._last_goto_at)
        if gap > 0:
            await asyncio.sleep(gap)

        nav_start = time.perf_counter()
        http_status: Optional[int] = None
        try:
            response = await page.goto(url, wait_until="domcontentloaded", timeout=NAV_TIMEOUT_MS)
            if response is not None:
                try:
                    http_status = response.status
                except Exception:
                    http_status = None
        except asyncio.TimeoutError:
            self._record_error(rid, url, "nav_timeout", last_status=http_status)
            self.qm.push_retry(url, error="nav_timeout", last_status=http_status)
            self._last_goto_at = time.perf_counter()
            return
        except Exception as e:
            self._record_error(rid, url, f"goto_exception: {type(e).__name__}: {e}", last_status=http_status)
            self.qm.push_retry(url, error=f"goto_exception: {e}", last_status=http_status)
            self._last_goto_at = time.perf_counter()
            return
        self._last_goto_at = time.perf_counter()
        self.stats.navigation_seconds_total += self._last_goto_at - nav_start

        # Auth-stale detection.
        if await _looks_like_login_wall(page):
            self.wal.append_auth_stale(reason="login_wall_detected")
            self.stats.auth_stale = True
            logger.warning("[auth] login wall detected for %s; stopping", url)
            self.request_stop()
            return

        # Anti-bot detection.
        if await _looks_like_anti_bot_response(page, http_status):
            self.wal.append_anti_bot(url=url, http_status=http_status or 0, n_after=self.stats.current_n)
            self.stats.anti_bot_events += 1
            self.qm.push_retry(url, error=f"anti_bot_{http_status}", last_status=http_status)
            # Halve concurrency on threshold.
            if self.stats.anti_bot_events >= ANTI_BOT_HALVE_THRESHOLD:
                self._halve_concurrency()
            # Pause the run.
            logger.warning("[anti-bot] %s for %s; pausing %ds", http_status, url, ANTI_BOT_PAUSE_SECS)
            await asyncio.sleep(ANTI_BOT_PAUSE_SECS)
            return

        # Parse.
        parse_start = time.perf_counter()
        try:
            record = await parse_page(page, url=url, http_status=http_status)
        except Exception as e:
            self._record_error(rid, url, f"parse_exception: {type(e).__name__}: {e}", last_status=http_status)
            self.qm.push_retry(url, error=f"parse_exception: {e}", last_status=http_status)
            self.stats.parse_seconds_total += time.perf_counter() - parse_start
            return
        self.stats.parse_seconds_total += time.perf_counter() - parse_start

        if record.partial:
            self.stats.pages_partial += 1
        else:
            self.stats.pages_succeeded += 1

        # Write to WAL.
        self.wal.append_success(
            id=rid,
            url=url,
            record=record.to_dict(),
            partial=record.partial,
        )
        self.qm.mark_done(url)
        self.stats.pages_attempted += 1

        # Discover new interest links.
        if self.cfg.collect_interest_links:
            try:
                slugs = await _extract_interest_links(page)
                added = 0
                for slug in slugs:
                    full = f"https://ground.news/interest/{slug}"
                    if self.qm.push_main(full):
                        added += 1
                self.stats.new_links_discovered += added
            except Exception as e:
                logger.debug("link discovery error: %s", e)

        # Inter-page jitter.
        if self.cfg.pacing:
            await asyncio.sleep(random.uniform(*INTER_PAGE_JITTER_SECS))
            if self.stats.pages_attempted > 0 and self.stats.pages_attempted % THINKING_PAUSE_EVERY == 0:
                logger.info("[pace] thinking pause %ds after %d pages", THINKING_PAUSE_SECS, self.stats.pages_attempted)
                await asyncio.sleep(THINKING_PAUSE_SECS)
            if self.stats.pages_attempted > 0 and self.stats.pages_attempted % LONG_PAUSE_EVERY == 0:
                logger.info("[pace] long pause %ds after %d pages", LONG_PAUSE_SECS, self.stats.pages_attempted)
                await asyncio.sleep(LONG_PAUSE_SECS)

    # --- Concurrency control ---------------------------------------------

    def _halve_concurrency(self) -> None:
        new_n = max(1, self.stats.current_n // 2)
        if new_n == self.stats.current_n:
            return
        old = self.stats.current_n
        self.stats.current_n = new_n
        self._sem = asyncio.Semaphore(new_n)
        logger.warning("[anti-bot] N halved: %d -> %d", old, new_n)

    # --- Errors ------------------------------------------------------------

    def _record_error(
        self,
        rid: int,
        url: str,
        error: str,
        last_status: Optional[int] = None,
    ) -> None:
        self.stats.pages_errored += 1
        self.wal.append_error(
            id=rid,
            url=url,
            error=error,
            attempts=1,
            last_status=last_status,
        )

    # --- Checkpoint -------------------------------------------------------

    async def _maybe_checkpoint(self) -> None:
        if self.stats.pages_attempted == 0:
            return
        if self.stats.pages_attempted % 25 != 0:
            return
        if time.time() - self._last_checkpoint_at < 1.0:
            return
        self._last_checkpoint_at = time.time()
        async with self._lock:
            cp = self.qm.checkpoint_payload()
            self.wal.append_checkpoint(**cp)

    # --- Run --------------------------------------------------------------

    async def run(self) -> RunStats:
        # Import here to avoid hard-failing at module import time if playwright
        # is not installed (e.g. during unit tests).
        from playwright.async_api import async_playwright  # type: ignore

        storage_state = self.cfg.storage_state_path
        if storage_state is None:
            from .storage_state import default_state_path
            storage_state = default_state_path()
        if not storage_state.exists():
            raise FileNotFoundError(
                f"storage_state.json not found at {storage_state}. "
                f"Run: python -m groundnews_v2.storage_state reauth"
            )

        self.wal.append_run_start(
            run_id=self.cfg.run_id,
            n=self.cfg.initial_n,
            seed=",".join(self.cfg.seed_slugs) if self.cfg.seed_slugs else "",
            max_unique=int(self.cfg.max_unique or 0),
        )

        self._sem = asyncio.Semaphore(self.stats.current_n)

        async with async_playwright() as p:
            browser = await p.chromium.launch(
                headless=True,
                args=["--no-sandbox", "--disable-dev-shm-usage"],
            )
            try:
                context = await browser.new_context(storage_state=str(storage_state))
                pages = [await context.new_page() for _ in range(self.stats.current_n)]
                try:
                    while not await self._check_stop():
                        # Pop up to N work items in this wave.
                        wave: List[Tuple[Any, str, int]] = []
                        for _ in range(self.stats.current_n):
                            if self._stop.is_set():
                                break
                            if self.qm.max_unique is not None and len(self.qm.done) >= self.qm.max_unique:
                                break
                            item = self.qm.pop()
                            if item is None:
                                break
                            url, rid = item
                            # Assign pages round-robin.
                            page = pages[len(wave) % len(pages)]
                            wave.append((page, url, rid))

                        if not wave:
                            # Nothing to do (no more URLs, or all done).
                            # Retry queue may have more later; break and let the
                            # outer loop check.
                            if self.qm.is_finished():
                                break
                            await asyncio.sleep(1.0)
                            continue

                        async def run_one(page, url, rid):
                            async with self._sem:
                                await self._process_one(page, url, rid)

                        await asyncio.gather(
                            *(run_one(p, u, r) for p, u, r in wave),
                            return_exceptions=False,
                        )
                        await self._maybe_checkpoint()
                        # If anti-bot halving shrunk N, recreate the page pool.
                        if len(pages) != self.stats.current_n:
                            # Release unused pages; create new ones.
                            new_n = self.stats.current_n
                            for extra in pages[new_n:]:
                                try:
                                    await extra.close()
                                except Exception:
                                    pass
                            pages = pages[:new_n]
                            while len(pages) < new_n:
                                pages.append(await context.new_page())
                finally:
                    for pg in pages:
                        try:
                            await pg.close()
                        except Exception:
                            pass
                    await context.close()
            finally:
                await browser.close()

        self.stats.ended_at = time.time()
        self.stats.queue_size = len(self.qm.main_queue) + len(self.qm.retry_queue)
        self.stats.done_count = len(self.qm.done)
        self.wal.append_run_end(
            run_id=self.cfg.run_id,
            success=self.stats.pages_succeeded,
            error=self.stats.pages_errored,
            dead=len(self.qm.dead_letter),
        )
        return self.stats


# --- Top-level entry ------------------------------------------------------


async def run_scrape(
    seed_slugs: List[str],
    max_unique: Optional[int] = None,
    initial_n: int = 8,
    wal_path: Optional[Path] = None,
    storage_state_path: Optional[Path] = None,
    run_id: Optional[str] = None,
    append_seed_if_exhausted: bool = True,
) -> Tuple[RunStats, QueueManager]:
    """High-level entry point: build queue from WAL or seed, run, return stats.

    Use this from a script or notebook; the CLI in __main__.py is a thin
    wrapper around it.
    """
    wal_path = Path(wal_path) if wal_path else Path("groundnews_v2.wal.jsonl")
    wal = WalWriter(wal_path)

    if wal_path.exists():
        qm, _ = QueueManager.from_wal(
            wal_path,
            seed_slugs=seed_slugs,
            max_unique=max_unique,
            append_seed_if_exhausted=append_seed_if_exhausted,
        )
    else:
        qm = QueueManager.from_seed(seed_slugs, max_unique=max_unique)

    cfg = ScraperConfig(
        seed_slugs=tuple(seed_slugs),
        max_unique=max_unique,
        initial_n=initial_n,
        wal_path=wal_path,
        storage_state_path=Path(storage_state_path) if storage_state_path else None,
        run_id=run_id or f"run-{uuid.uuid4().hex[:8]}",
    )
    scraper = Scraper(cfg, qm, wal)
    try:
        stats = await scraper.run()
    finally:
        wal.close()
    return stats, qm
