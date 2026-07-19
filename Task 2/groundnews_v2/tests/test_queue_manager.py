"""Unit tests for groundnews_v2.queue_manager.

Run: python -m groundnews_v2.tests.test_queue_manager
"""

from __future__ import annotations

import json
import sys
import tempfile
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve()
PKG_ROOT = HERE.parents[2]
if str(PKG_ROOT) not in sys.path:
    sys.path.insert(0, str(PKG_ROOT))

from groundnews_v2.queue_manager import (  # type: ignore  # noqa: E402
    DEFAULT_MAX_ATTEMPTS,
    DEFAULT_SEED_SLUGS,
    QueueManager,
    RetryEntry,
    _slug_to_url,
    load_seed_list,
)
from groundnews_v2.wal import WalWriter, replay  # type: ignore  # noqa: E402


class TempDirMixin:
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)


class TestSlugHelper(unittest.TestCase):
    def test_bare_slug(self):
        self.assertEqual(_slug_to_url("wpo"), "https://ground.news/interest/wpo")

    def test_full_url_passthrough(self):
        url = "https://ground.news/interest/the-washington-post"
        self.assertEqual(_slug_to_url(url), url)

    def test_empty(self):
        self.assertEqual(_slug_to_url(""), "")
        self.assertEqual(_slug_to_url("   "), "")


class TestFromSeed(unittest.TestCase):
    def test_seeds_added_to_main_queue(self):
        qm = QueueManager.from_seed(DEFAULT_SEED_SLUGS)
        self.assertEqual(len(qm.main_queue), len(DEFAULT_SEED_SLUGS))
        for slug in DEFAULT_SEED_SLUGS:
            self.assertIn(f"https://ground.news/interest/{slug}", qm.seen)

    def test_dedup_seed(self):
        qm = QueueManager.from_seed(["wpo", "wpo", "cnn"])
        self.assertEqual(len(qm.main_queue), 2)


class TestPushMain(TempDirMixin, unittest.TestCase):
    def test_dedup(self):
        qm = QueueManager.from_seed([])
        self.assertTrue(qm.push_main("https://ground.news/interest/wpo"))
        self.assertFalse(qm.push_main("https://ground.news/interest/wpo"))
        self.assertEqual(len(qm.main_queue), 1)

    def test_bulk(self):
        qm = QueueManager.from_seed([])
        n = qm.push_main_many(
            [
                "https://ground.news/interest/a",
                "https://ground.news/interest/b",
                "https://ground.news/interest/a",  # dup
            ]
        )
        self.assertEqual(n, 2)
        self.assertEqual(len(qm.main_queue), 2)


class TestPop(unittest.TestCase):
    def test_pop_returns_main_then_none(self):
        qm = QueueManager.from_seed(["a", "b"])
        first = qm.pop()
        self.assertIsNotNone(first)
        self.assertEqual(first[0], "https://ground.news/interest/a")
        second = qm.pop()
        self.assertIsNotNone(second)
        self.assertEqual(second[0], "https://ground.news/interest/b")
        self.assertIsNone(qm.pop())

    def test_max_unique_bounds_work(self):
        qm = QueueManager.from_seed(["a", "b", "c"], max_unique=2)
        ids = []
        while True:
            r = qm.pop()
            if r is None:
                break
            url, rid = r
            qm.mark_done(url)
            ids.append(rid)
        self.assertEqual(len(ids), 2)

    def test_retry_taken_before_main(self):
        qm = QueueManager.from_seed(["a"])
        # Simulate a prior failure that should retry now.
        qm.retry_queue.append(
            RetryEntry(url="https://ground.news/interest/old", attempts=1, last_error="timeout", last_tried_at=0)
        )
        url, _ = qm.pop()
        self.assertEqual(url, "https://ground.news/interest/old")

    def test_retry_not_yet_ready_is_skipped(self):
        qm = QueueManager.from_seed(["a"])
        future = int(time.time()) + 10_000
        qm.retry_queue.append(
            RetryEntry(
                url="https://ground.news/interest/old",
                attempts=1,
                last_error="timeout",
                last_tried_at=future,
            )
        )
        url, _ = qm.pop()
        self.assertEqual(url, "https://ground.news/interest/a")  # not the retry

    def test_id_counter_increments(self):
        qm = QueueManager.from_seed(["a", "b", "c"])
        ids = [qm.pop()[1] for _ in range(3)]
        self.assertEqual(ids, [1, 2, 3])
        self.assertEqual(qm.next_id, 4)

    def test_resume_continues_id_from_wal(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "wal.jsonl"
            with WalWriter(p) as w:
                w.append_success(id=42, url="https://ground.news/interest/done", record={})
            # WAL is non-empty, but no pending work. Seeds are appended
            # because the user provided them and there's nothing to do.
            qm, _ = QueueManager.from_wal(p, ["new"], append_seed_if_exhausted=True)
            url, rid = qm.pop()
            self.assertEqual(url, "https://ground.news/interest/new")
            self.assertEqual(rid, 43)


class TestRetryQueue(unittest.TestCase):
    def test_push_retry_creates_entry(self):
        qm = QueueManager.from_seed([])
        qm.push_retry("https://ground.news/interest/x", error="timeout")
        self.assertEqual(len(qm.retry_queue), 1)
        self.assertEqual(qm.retry_queue[0].attempts, 1)

    def test_push_retry_increments_attempts(self):
        qm = QueueManager.from_seed([])
        qm.push_retry("https://ground.news/interest/x", error="timeout")
        qm.push_retry("https://ground.news/interest/x", error="timeout")
        self.assertEqual(qm.retry_queue[0].attempts, 2)

    def test_push_retry_promotes_to_dead_letter_at_max(self):
        qm = QueueManager.from_seed([], max_attempts=3)
        for _ in range(3):
            qm.push_retry("https://ground.news/interest/x", error="timeout")
        self.assertEqual(len(qm.retry_queue), 0)
        self.assertEqual(len(qm.dead_letter), 1)
        self.assertEqual(qm.dead_letter[0].attempts, 3)

    def test_retry_cooloff_for_429(self):
        now = time.time()
        entry = RetryEntry(
            url="u",
            attempts=1,
            last_error="429",
            last_status=429,
            last_tried_at=int(now),
        )
        # Should not be ready for at least 30 + 60 = 90 seconds
        self.assertGreater(entry.ready_at(), now + 80)

    def test_retry_no_status_no_cooloff(self):
        now = time.time()
        entry = RetryEntry(
            url="u",
            attempts=1,
            last_error="timeout",
            last_tried_at=int(now),
        )
        # Just the base backoff: 30 seconds
        self.assertGreater(entry.ready_at(), now + 25)
        self.assertLess(entry.ready_at(), now + 35)


class TestFromWal(TempDirMixin, unittest.TestCase):
    def test_rebuilds_done_and_retry_from_wal(self):
        p = self.base / "wal.jsonl"
        with WalWriter(p) as w:
            w.append_success(id=1, url="https://ground.news/interest/done1", record={})
            w.append_error(id=2, url="https://ground.news/interest/will-retry", error="timeout", attempts=2)
        qm, state = QueueManager.from_wal(p, ["seed"], append_seed_if_exhausted=True)
        self.assertIn("https://ground.news/interest/done1", qm.done)
        self.assertEqual(len(qm.retry_queue), 1)
        self.assertEqual(qm.retry_queue[0].url, "https://ground.news/interest/will-retry")
        self.assertEqual(qm.retry_queue[0].attempts, 2)

    def test_dead_letter_promoted_from_wal(self):
        p = self.base / "wal.jsonl"
        with WalWriter(p) as w:
            w.append_error(id=1, url="https://ground.news/interest/x", error="timeout", attempts=10)
        qm, _ = QueueManager.from_wal(p, ["seed"])
        self.assertEqual(len(qm.retry_queue), 0)
        self.assertEqual(len(qm.dead_letter), 1)

    def test_successful_url_dropped_from_retry(self):
        p = self.base / "wal.jsonl"
        with WalWriter(p) as w:
            w.append_error(id=1, url="https://ground.news/interest/x", error="timeout", attempts=2)
            w.append_success(id=2, url="https://ground.news/interest/x", record={})
        qm, _ = QueueManager.from_wal(p, ["seed"])
        self.assertEqual(len(qm.retry_queue), 0)
        self.assertIn("https://ground.news/interest/x", qm.done)

    def test_empty_wal_falls_back_to_seeds(self):
        p = self.base / "wal.jsonl"  # does not exist
        qm, _ = QueueManager.from_wal(p, ["a", "b"], append_seed_if_exhausted=True)
        self.assertEqual(len(qm.main_queue), 2)

    def test_empty_wal_no_seeds_means_empty_queue(self):
        p = self.base / "wal.jsonl"  # does not exist
        qm, _ = QueueManager.from_wal(p, [], append_seed_if_exhausted=False)
        self.assertEqual(len(qm.main_queue), 0)


class TestSummaryAndCheckpoint(unittest.TestCase):
    def test_summary_keys(self):
        qm = QueueManager.from_seed(["a", "b"], max_unique=100)
        s = qm.summary()
        for k in ("main_queue_size", "retry_queue_size", "dead_letter_size",
                  "seen_count", "done_count", "next_id", "max_attempts", "max_unique"):
            self.assertIn(k, s)
        self.assertEqual(s["main_queue_size"], 2)
        self.assertEqual(s["max_unique"], 100)

    def test_checkpoint_payload_roundtrips(self):
        qm = QueueManager.from_seed(["a", "b"], max_unique=10)
        qm.push_retry("https://ground.news/interest/c", error="timeout")
        cp = qm.checkpoint_payload()
        self.assertEqual(cp["next_id"], qm.next_id)
        self.assertEqual(cp["done_count"], 0)
        self.assertEqual(cp["retry_count"], 1)
        # main_queue urls are present
        self.assertIn("https://ground.news/interest/a", cp["queue"])


class TestSeedListLoader(TempDirMixin, unittest.TestCase):
    def test_loads_basic(self):
        f = self.base / "seeds.txt"
        f.write_text("# comment\nwpo\nreuters\n\nhttps://ground.news/interest/cnn\n")
        out = load_seed_list(f)
        self.assertEqual(out, ["wpo", "reuters", "https://ground.news/interest/cnn"])

    def test_missing_returns_empty(self):
        out = load_seed_list(self.base / "does_not_exist.txt")
        self.assertEqual(out, [])


if __name__ == "__main__":
    unittest.main()
