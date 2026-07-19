"""Unit tests for groundnews_v2.wal.

Run: python -m groundnews_v2.tests.test_wal
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from typing import List

# Make the package importable when running tests directly.
HERE = Path(__file__).resolve()
PKG_ROOT = HERE.parents[2]  # groundnews_v2/ -> Task 2/
if str(PKG_ROOT) not in sys.path:
    sys.path.insert(0, str(PKG_ROOT))

from groundnews_v2.wal import (  # type: ignore  # noqa: E402
    KIND_ANTI_BOT,
    KIND_AUTH_STALE,
    KIND_CHECKPOINT,
    KIND_ERROR,
    KIND_RUN_END,
    KIND_RUN_START,
    KIND_SUCCESS,
    WalReader,
    WalState,
    WalWriter,
    default_wal_path,
    replay,
    write_checkpoint_snapshot,
)


class TempDirMixin:
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)

    def wal_path(self) -> Path:
        return self.base / "test.wal.jsonl"

    def checkpoint_path(self) -> Path:
        return self.base / "test.checkpoint.json"


class TestWalWriter(TempDirMixin, unittest.TestCase):
    def test_appends_one_json_per_line(self):
        p = self.wal_path()
        with WalWriter(p) as w:
            w.append_success(id=1, url="https://ground.news/interest/wpo", record={"outlet": "Washington Post"})
            w.append_success(id=2, url="https://ground.news/interest/cnn", record={"outlet": "CNN"})
        raw = p.read_text(encoding="utf-8")
        lines = [ln for ln in raw.splitlines() if ln.strip()]
        self.assertEqual(len(lines), 2)
        for ln in lines:
            obj = json.loads(ln)
            self.assertEqual(obj["kind"], KIND_SUCCESS)
            self.assertIn("ts", obj)
        self.assertEqual(json.loads(lines[0])["id"], 1)
        self.assertEqual(json.loads(lines[1])["id"], 2)

    def test_appends_in_order_with_fsync(self):
        p = self.wal_path()
        with WalWriter(p, fsync=True) as w:
            for i in range(1, 11):
                w.append_success(
                    id=i,
                    url=f"https://ground.news/interest/outlet{i}",
                    record={"outlet": f"Outlet {i}"},
                )
        # After close, file should exist and have 10 lines.
        self.assertTrue(p.exists())
        with p.open() as f:
            self.assertEqual(sum(1 for _ in f), 10)

    def test_rejects_unknown_kind(self):
        p = self.wal_path()
        with WalWriter(p) as w:
            with self.assertRaises(ValueError):
                w.append("not_a_kind", {"x": 1})

    def test_each_helper_writes_correct_kind(self):
        p = self.wal_path()
        with WalWriter(p) as w:
            w.append_success(id=1, url="u1", record={})
            w.append_error(id=2, url="u2", error="timeout", attempts=3, last_status=504)
            w.append_checkpoint(queue=["u3"], seen_count=2, done_count=1, next_id=3)
            w.append_anti_bot(url="u4", http_status=429, n_after=4)
            w.append_auth_stale(reason="redirect_to_login")
            w.append_run_start(run_id="r1", n=8, seed="wpo", max_unique=750)
            w.append_run_end(run_id="r1", success=10, error=2, dead=0)
        with p.open() as f:
            kinds = [json.loads(ln)["kind"] for ln in f if ln.strip()]
        self.assertEqual(
            kinds,
            [
                KIND_SUCCESS,
                KIND_ERROR,
                KIND_CHECKPOINT,
                KIND_ANTI_BOT,
                KIND_AUTH_STALE,
                KIND_RUN_START,
                KIND_RUN_END,
            ],
        )

    def test_close_is_idempotent(self):
        p = self.wal_path()
        w = WalWriter(p)
        w.append_success(id=1, url="u1", record={})
        w.close()
        w.close()  # second call must be safe
        self.assertTrue(p.exists())


class TestWalReaderAndReplay(TempDirMixin, unittest.TestCase):
    def _build_minimal_wal(self, path: Path) -> None:
        with WalWriter(path) as w:
            w.append_success(
                id=1, url="https://ground.news/interest/wpo", record={"outlet": "Washington Post"}
            )
            w.append_error(id=2, url="https://ground.news/interest/cnn", error="timeout", attempts=2)
            w.append_checkpoint(
                queue=["https://ground.news/interest/fox"],
                seen_count=3,
                done_count=1,
                next_id=3,
            )

    def test_iter_records(self):
        self._build_minimal_wal(self.wal_path())
        reader = WalReader(self.wal_path())
        recs = list(reader.iter_records())
        self.assertEqual(len(recs), 3)
        self.assertEqual([r.kind for r in recs], [KIND_SUCCESS, KIND_ERROR, KIND_CHECKPOINT])

    def test_replay_basic_state(self):
        self._build_minimal_wal(self.wal_path())
        state = replay(self.wal_path())
        self.assertEqual(state.next_id, 3)
        self.assertIn("https://ground.news/interest/wpo", state.done_urls)
        self.assertEqual(len(state.success), 1)
        self.assertEqual(len(state.errors), 1)
        self.assertEqual(len(state.retry_queue), 1)  # cnn has attempts=2 < 10
        self.assertIsNotNone(state.last_checkpoint)
        self.assertEqual(state.last_checkpoint.payload["next_id"], 3)

    def test_replay_promotes_to_dead_letter_at_attempts_10(self):
        with WalWriter(self.wal_path()) as w:
            w.append_error(id=1, url="https://ground.news/interest/bad", error="timeout", attempts=10)
        state = replay(self.wal_path())
        self.assertEqual(len(state.retry_queue), 0)
        self.assertEqual(len(state.dead_letter), 1)

    def test_replay_drops_error_from_retry_if_later_succeeded(self):
        with WalWriter(self.wal_path()) as w:
            w.append_error(id=1, url="https://ground.news/interest/x", error="timeout", attempts=2)
            w.append_success(id=2, url="https://ground.news/interest/x", record={"outlet": "X"})
        state = replay(self.wal_path())
        self.assertEqual(len(state.retry_queue), 0)  # succeeded, no retry needed
        self.assertEqual(len(state.success), 1)

    def test_replay_sets_auth_stale(self):
        with WalWriter(self.wal_path()) as w:
            w.append_success(id=1, url="u1", record={})
            w.append_auth_stale(reason="redirect_to_login")
        state = replay(self.wal_path())
        self.assertTrue(state.auth_stale)

    def test_replay_records_anti_bot(self):
        with WalWriter(self.wal_path()) as w:
            w.append_anti_bot(url="u1", http_status=429, n_after=4)
            w.append_anti_bot(url="u2", http_status=403)
        state = replay(self.wal_path())
        self.assertEqual(len(state.anti_bot_events), 2)

    def test_replay_tolerates_malformed_lines(self):
        p = self.wal_path()
        with WalWriter(p) as w:
            w.append_success(id=1, url="u1", record={})
        # Append garbage and an unknown kind.
        with p.open("a") as f:
            f.write("not json at all\n")
            f.write('{"kind": "made_up", "x": 1}\n')
        state = replay(p)
        self.assertEqual(len(state.success), 1)  # only the well-formed record counts
        # Reader should have flagged the malformed line numbers.
        reader = WalReader(p)
        list(reader.iter_records())  # forces a read
        self.assertGreaterEqual(len(reader.malformed_lines), 1)

    def test_replay_handles_empty_wal(self):
        state = replay(self.wal_path())  # file does not exist
        self.assertEqual(state.next_id, 1)
        self.assertEqual(len(state.done_urls), 0)
        self.assertEqual(len(state.retry_queue), 0)

    def test_replay_progresses_next_id(self):
        with WalWriter(self.wal_path()) as w:
            w.append_success(id=5, url="u1", record={})
            w.append_success(id=10, url="u2", record={})
        state = replay(self.wal_path())
        self.assertEqual(state.next_id, 11)  # max(id) + 1

    def test_replay_does_not_overwrite_next_id_with_smaller_checkpoint(self):
        with WalWriter(self.wal_path()) as w:
            w.append_success(id=10, url="u1", record={})
            w.append_checkpoint(
                queue=[], seen_count=1, done_count=1, next_id=1
            )  # regression; should be ignored
        state = replay(self.wal_path())
        self.assertEqual(state.next_id, 11)  # from the success record


class TestCheckpointSnapshot(TempDirMixin, unittest.TestCase):
    def test_writes_atomic_snapshot(self):
        p = self.wal_path()
        with WalWriter(p) as w:
            w.append_success(id=1, url="u1", record={})
        state = replay(p)
        snapshot_path = self.checkpoint_path()
        write_checkpoint_snapshot(state, snapshot_path, queue=["u2", "u3"])
        self.assertTrue(snapshot_path.exists())
        data = json.loads(snapshot_path.read_text())
        self.assertEqual(data["next_id"], 2)
        self.assertEqual(data["done_count"], 1)
        self.assertIn("u2", data["queue_sample"])

    def test_snapshot_overwrites_atomically(self):
        p = self.wal_path()
        with WalWriter(p) as w:
            w.append_success(id=1, url="u1", record={})
        state = replay(p)
        snapshot_path = self.checkpoint_path()
        write_checkpoint_snapshot(state, snapshot_path, queue=[])
        first_mtime = snapshot_path.stat().st_mtime
        time.sleep(0.05)  # ensure a different mtime on most filesystems
        write_checkpoint_snapshot(state, snapshot_path, queue=["u2"])
        second_mtime = snapshot_path.stat().st_mtime
        self.assertNotEqual(first_mtime, second_mtime)
        data = json.loads(snapshot_path.read_text())
        self.assertEqual(data["queue_sample"], ["u2"])

    def test_snapshot_creates_parent_dirs(self):
        p = self.wal_path()
        with WalWriter(p) as w:
            w.append_success(id=1, url="u1", record={})
        state = replay(p)
        nested = self.base / "a" / "b" / "c" / "snap.json"
        write_checkpoint_snapshot(state, nested, queue=[])
        self.assertTrue(nested.exists())


class TestDefaults(unittest.TestCase):
    def test_default_wal_path_is_under_cwd(self):
        p = default_wal_path()
        self.assertTrue(str(p).endswith("groundnews_v2.wal.jsonl"))


if __name__ == "__main__":
    unittest.main()
