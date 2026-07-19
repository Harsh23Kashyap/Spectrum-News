"""URL queue manager for the Ground News scraper.

The queue manager is the single owner of "what to scrape next." It holds:

- A main FIFO of pending URLs (seed + newly discovered via BFS).
- A retry_queue (LIFO) for URLs that hit transient errors.
- A dead_letter list for URLs that have failed >= 10 attempts.
- A done_set (URLs already in the WAL as success or error).

It builds itself from the WAL on startup, so a re-run resumes cleanly.
"""

from __future__ import annotations

import json
import time
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Deque, Dict, Iterable, List, Optional, Set, Tuple

from .wal import (
    KIND_ERROR,
    WalState,
    WalWriter,
    replay,
)


# --- Configuration ---------------------------------------------------------


# A small set of high-quality seed slugs known to be present on Ground News.
# We start the BFS from these. The BFS will then discover more via the
# "Similar News Topics" and "Sources Covering Similar Topics" sections.
DEFAULT_SEED_SLUGS: Tuple[str, ...] = (
    "the-washington-post",
    "reuters",
    "associated-press-news",
    "bbc-news",
    "the-guardian",
)


# Max attempts before a URL is moved to dead_letter.
DEFAULT_MAX_ATTEMPTS = 10


# How long to wait before retrying a transient error (seconds).
RETRY_BACKOFF_BASE_SECS = 30.0


# --- Data classes ----------------------------------------------------------


@dataclass
class RetryEntry:
    url: str
    attempts: int
    last_error: str
    last_status: Optional[int] = None
    last_tried_at: int = 0

    def ready_at(self) -> float:
        """Earliest epoch time at which this entry can be retried."""
        if not self.last_tried_at:
            return 0.0
        backoff = RETRY_BACKOFF_BASE_SECS * max(1, self.attempts)
        cooloff = 60.0 if self.last_status in (403, 429) else 0.0
        return float(self.last_tried_at) + backoff + cooloff


@dataclass
class DeadLetterEntry:
    url: str
    last_error: str
    attempts: int
    last_status: Optional[int] = None
    last_tried_at: int = 0


@dataclass
class QueueManager:
    """Owns the work list and the done set.

    Not thread-safe by itself; the Scraper serializes access.
    """

    main_queue: Deque[str] = field(default_factory=deque)
    seen: Set[str] = field(default_factory=set)
    done: Set[str] = field(default_factory=set)
    retry_queue: Deque[RetryEntry] = field(default_factory=deque)
    dead_letter: List[DeadLetterEntry] = field(default_factory=list)
    next_id: int = 1
    max_attempts: int = DEFAULT_MAX_ATTEMPTS
    max_unique: Optional[int] = None  # None = unbounded

    # --- Construction from a seed list ---

    @classmethod
    def from_seed(
        cls,
        seed_slugs: Iterable[str],
        max_unique: Optional[int] = None,
        max_attempts: int = DEFAULT_MAX_ATTEMPTS,
    ) -> "QueueManager":
        qm = cls(max_unique=max_unique, max_attempts=max_attempts)
        for slug in seed_slugs:
            url = _slug_to_url(slug)
            if url not in qm.seen:
                qm.seen.add(url)
                qm.main_queue.append(url)
        return qm

    # --- Construction from an existing WAL ---

    @classmethod
    def from_wal(
        cls,
        wal_path: Path,
        seed_slugs: Iterable[str],
        max_unique: Optional[int] = None,
        max_attempts: int = DEFAULT_MAX_ATTEMPTS,
        append_seed_if_exhausted: bool = True,
    ) -> Tuple["QueueManager", WalState]:
        """Rebuild from a WAL on disk; fall back to seeds if no progress yet."""
        qm = cls(max_unique=max_unique, max_attempts=max_attempts)
        state = replay(wal_path)
        qm.next_id = state.next_id
        qm.done = set(state.done_urls)
        qm.seen = set(state.done_urls)
        # Rebuild retry queue from WAL.
        for entry in state.retry_queue:
            qm.retry_queue.append(
                RetryEntry(
                    url=str(entry.get("url", "")),
                    attempts=int(entry.get("attempts", 1)),
                    last_error=str(entry.get("last_error", "")),
                    last_status=entry.get("last_status"),
                    last_tried_at=int(entry.get("last_tried_at", 0) or 0),
                )
            )
        # Rebuild dead letter.
        for rec in state.dead_letter:
            url = str(rec.payload.get("url", ""))
            if not url:
                continue
            qm.dead_letter.append(
                DeadLetterEntry(
                    url=url,
                    last_error=str(rec.payload.get("error", "")),
                    attempts=int(rec.payload.get("attempts", 1)),
                    last_status=rec.payload.get("last_status"),
                    last_tried_at=rec.ts,
                )
            )
        # If we have progress, also keep the checkpoint's queue if any.
        if state.last_checkpoint is not None:
            for url in state.last_checkpoint.payload.get("queue", []):
                if url and url not in qm.seen:
                    qm.seen.add(url)
                    qm.main_queue.append(url)
        # If nothing to do, fall back to seeds (only if the user wants them
        # appended, so a fresh run from an empty WAL still works).
        if append_seed_if_exhausted and not qm.main_queue and not qm.retry_queue:
            for slug in seed_slugs:
                url = _slug_to_url(slug)
                if url not in qm.seen:
                    qm.seen.add(url)
                    qm.main_queue.append(url)
        return qm, state

    # --- Pop / push ---

    def pop(self, now: Optional[float] = None) -> Optional[Tuple[str, int]]:
        """Return the next (url, id) to scrape, or None if nothing is ready.

        Order:
          1. retry_queue, but only entries whose `ready_at()` is <= now.
          2. main_queue (FIFO).
        """
        now = now if now is not None else time.time()
        # Drain ready retries first (LIFO).
        while self.retry_queue:
            entry = self.retry_queue[0]  # popleft, but we want the most recent ready one
            # Use the rightmost ready entry to keep LIFO semantics.
            ready_idx = None
            for i in range(len(self.retry_queue) - 1, -1, -1):
                if self.retry_queue[i].ready_at() <= now:
                    ready_idx = i
                    break
            if ready_idx is None:
                break
            entry = self.retry_queue[ready_idx]
            del self.retry_queue[ready_idx]
            if entry.url in self.done:
                continue  # succeeded in between
            return entry.url, self._take_id()
        if self.main_queue:
            if self.max_unique is not None and len(self.done) >= self.max_unique:
                return None
            url = self.main_queue.popleft()
            if url in self.done:
                return self.pop(now=now)  # already done, skip
            return url, self._take_id()
        return None

    def _take_id(self) -> int:
        rid = self.next_id
        self.next_id += 1
        return rid

    def push_main(self, url: str) -> bool:
        """Add a new URL to the main queue. Returns False if already seen."""
        if not url or url in self.seen:
            return False
        self.seen.add(url)
        self.main_queue.append(url)
        return True

    def push_main_many(self, urls: Iterable[str]) -> int:
        return sum(1 for u in urls if self.push_main(u))

    def mark_done(self, url: str) -> None:
        """Mark a URL as permanently done (success or dead)."""
        if url:
            self.done.add(url)

    def push_retry(
        self,
        url: str,
        error: str,
        last_status: Optional[int] = None,
        bump_attempts: bool = True,
    ) -> None:
        """Record a transient error and re-queue the URL.

        If the URL has already been retried `max_attempts` times, move it
        to dead_letter instead.
        """
        if not url:
            return
        existing = None
        for i, e in enumerate(self.retry_queue):
            if e.url == url:
                existing = (i, e)
                break
        if existing is None:
            # Look in dead_letter too.
            for d in self.dead_letter:
                if d.url == url:
                    # already dead; do nothing.
                    return
        attempts = (existing[1].attempts + 1) if (existing and bump_attempts) else (existing[1].attempts if existing else 1)
        if attempts >= self.max_attempts:
            self.dead_letter.append(
                DeadLetterEntry(
                    url=url,
                    last_error=error,
                    attempts=attempts,
                    last_status=last_status,
                    last_tried_at=int(time.time()),
                )
            )
            if existing is not None:
                del self.retry_queue[existing[0]]
            return
        new_entry = RetryEntry(
            url=url,
            attempts=attempts,
            last_error=error,
            last_status=last_status,
            last_tried_at=int(time.time()),
        )
        if existing is not None:
            del self.retry_queue[existing[0]]
        self.retry_queue.append(new_entry)

    # --- Inspection ---

    def is_finished(self) -> bool:
        return not self.main_queue and not self.retry_queue

    def summary(self) -> Dict[str, Any]:
        return {
            "main_queue_size": len(self.main_queue),
            "retry_queue_size": len(self.retry_queue),
            "dead_letter_size": len(self.dead_letter),
            "seen_count": len(self.seen),
            "done_count": len(self.done),
            "next_id": self.next_id,
            "max_attempts": self.max_attempts,
            "max_unique": self.max_unique,
        }

    def checkpoint_payload(self) -> Dict[str, Any]:
        """Snapshot for the WAL checkpoint record."""
        return {
            "queue": list(self.main_queue),
            "seen_count": len(self.seen),
            "done_count": len(self.done),
            "next_id": self.next_id,
            "retry_count": len(self.retry_queue),
            "dead_letter_count": len(self.dead_letter),
        }


# --- Slug helper ------------------------------------------------------------


def _slug_to_url(slug: str) -> str:
    """Accept either a bare slug ('the-washington-post') or a full URL."""
    s = (slug or "").strip()
    if not s:
        return ""
    if s.startswith("http://") or s.startswith("https://"):
        return s
    return f"https://ground.news/interest/{s}"


# --- Seed loader ------------------------------------------------------------


def load_seed_list(path: Path) -> List[str]:
    """Read a seed list from a text file. One slug or URL per line. Blank lines
    and lines starting with '#' are ignored.
    """
    out: List[str] = []
    if not path.exists():
        return out
    for line in path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        out.append(s)
    return out
