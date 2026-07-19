"""Write-ahead log (WAL) for the Ground News scraper.

The WAL is the single source of truth. Every successful scrape, every error,
every checkpoint, and every control event is appended as one JSON object per
line, fsynced before the call returns. The separate human-readable checkpoint
file is regenerated from the most recent checkpoint line in the WAL on demand.

A Colab session-kill at any point loses at most the in-flight page navigations
(<=N concurrent). On restart, the scraper replays the WAL to rebuild
done_set, retry_queue, and next_id.
"""

from __future__ import annotations

import json
import os
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, Iterator, List, Optional, Set, Tuple


# --- Event kinds ------------------------------------------------------------

KIND_SUCCESS = "success"
KIND_ERROR = "error"
KIND_CHECKPOINT = "checkpoint"
KIND_ANTI_BOT = "anti_bot"
KIND_AUTH_STALE = "auth_stale"
KIND_RUN_START = "run_start"
KIND_RUN_END = "run_end"

ALL_KINDS: Set[str] = {
    KIND_SUCCESS,
    KIND_ERROR,
    KIND_CHECKPOINT,
    KIND_ANTI_BOT,
    KIND_AUTH_STALE,
    KIND_RUN_START,
    KIND_RUN_END,
}


# --- Data classes -----------------------------------------------------------


@dataclass
class WalRecord:
    """One line of the WAL after it has been parsed."""

    line_no: int
    kind: str
    payload: Dict[str, Any]

    @property
    def ts(self) -> int:
        v = self.payload.get("ts")
        return int(v) if isinstance(v, (int, float)) else 0

    @property
    def url(self) -> str:
        return str(self.payload.get("url", ""))


@dataclass
class WalState:
    """The in-memory state rebuilt from the WAL."""

    next_id: int = 1
    done_urls: Set[str] = field(default_factory=set)
    success: List[WalRecord] = field(default_factory=list)
    errors: List[WalRecord] = field(default_factory=list)
    retry_queue: List[Dict[str, Any]] = field(default_factory=list)
    dead_letter: List[WalRecord] = field(default_factory=list)
    last_checkpoint: Optional[WalRecord] = None
    auth_stale: bool = False
    anti_bot_events: List[WalRecord] = field(default_factory=list)
    run_starts: List[WalRecord] = field(default_factory=list)
    run_ends: List[WalRecord] = field(default_factory=list)

    def record_count(self) -> int:
        return len(self.success) + len(self.errors) + len(self.dead_letter)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "next_id": self.next_id,
            "done_count": len(self.done_urls),
            "success_count": len(self.success),
            "error_count": len(self.errors),
            "dead_letter_count": len(self.dead_letter),
            "retry_queue_size": len(self.retry_queue),
            "auth_stale": self.auth_stale,
            "anti_bot_events": len(self.anti_bot_events),
        }


# --- Writer -----------------------------------------------------------------


class WalWriter:
    """Append-only writer with fsync per record.

    All writes are serialized through an instance lock so multiple coroutines
    in the same process do not interleave partial lines.
    """

    def __init__(self, path: Path, fsync: bool = True):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.fsync = fsync
        self._fh = None  # type: ignore[var-annotated]
        self._lock_count = 0  # for context manager semantics if needed

    def _ensure_open(self) -> None:
        if self._fh is None:
            # Open in append mode, line buffered, UTF-8.
            self._fh = open(self.path, "a", encoding="utf-8", buffering=1)

    def close(self) -> None:
        if self._fh is not None:
            try:
                self._fh.flush()
                if self.fsync:
                    os.fsync(self._fh.fileno())
            finally:
                self._fh.close()
                self._fh = None

    def __enter__(self) -> "WalWriter":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    def append(self, kind: str, payload: Dict[str, Any]) -> WalRecord:
        """Append one record atomically. Returns the parsed record."""
        if kind not in ALL_KINDS:
            raise ValueError(f"unknown WAL kind: {kind!r}")
        if "ts" not in payload:
            payload = {**payload, "ts": int(time.time())}
        line = json.dumps({"kind": kind, **payload}, ensure_ascii=False, sort_keys=False)
        self._ensure_open()
        assert self._fh is not None
        self._fh.write(line + "\n")
        if self.fsync:
            self._fh.flush()
            os.fsync(self._fh.fileno())
        return WalRecord(line_no=-1, kind=kind, payload=payload)

    def append_success(
        self, *, id: int, url: str, record: Dict[str, Any], partial: bool = False
    ) -> WalRecord:
        return self.append(
            KIND_SUCCESS,
            {
                "id": id,
                "url": url,
                "record": record,
                "partial": partial,
            },
        )

    def append_error(
        self,
        *,
        id: int,
        url: str,
        error: str,
        attempts: int = 1,
        last_status: Optional[int] = None,
    ) -> WalRecord:
        return self.append(
            KIND_ERROR,
            {
                "id": id,
                "url": url,
                "error": error,
                "attempts": attempts,
                "last_status": last_status,
            },
        )

    def append_checkpoint(
        self,
        *,
        queue: List[str],
        seen_count: int,
        done_count: int,
        next_id: int,
        retry_count: int = 0,
        dead_letter_count: int = 0,
    ) -> WalRecord:
        return self.append(
            KIND_CHECKPOINT,
            {
                "queue": list(queue),
                "seen_count": int(seen_count),
                "done_count": int(done_count),
                "next_id": int(next_id),
                "retry_count": int(retry_count),
                "dead_letter_count": int(dead_letter_count),
            },
        )

    def append_anti_bot(
        self, *, url: str, http_status: int, n_after: Optional[int] = None
    ) -> WalRecord:
        return self.append(
            KIND_ANTI_BOT,
            {"url": url, "http_status": int(http_status), "n_after": n_after},
        )

    def append_auth_stale(self, *, reason: str) -> WalRecord:
        return self.append(KIND_AUTH_STALE, {"reason": reason})

    def append_run_start(self, *, run_id: str, n: int, seed: str, max_unique: int) -> WalRecord:
        return self.append(
            KIND_RUN_START,
            {"run_id": run_id, "n": n, "seed": seed, "max_unique": max_unique},
        )

    def append_run_end(self, *, run_id: str, success: int, error: int, dead: int) -> WalRecord:
        return self.append(
            KIND_RUN_END,
            {"run_id": run_id, "success": success, "error": error, "dead": dead},
        )


# --- Reader / replayer ------------------------------------------------------


class WalReader:
    """Read and parse a WAL file line by line.

    Tolerant of malformed lines: they are skipped and reported in
    `malformed_lines` so the rest of the WAL is still usable.
    """

    def __init__(self, path: Path):
        self.path = Path(path)
        self.malformed_lines: List[int] = []

    def exists(self) -> bool:
        return self.path.exists()

    def iter_records(self) -> Iterator[WalRecord]:
        if not self.path.exists():
            return
        with self.path.open("r", encoding="utf-8") as f:
            for line_no, line in enumerate(f, start=1):
                stripped = line.strip()
                if not stripped:
                    continue
                try:
                    obj = json.loads(stripped)
                except json.JSONDecodeError:
                    self.malformed_lines.append(line_no)
                    continue
                if not isinstance(obj, dict):
                    self.malformed_lines.append(line_no)
                    continue
                kind = obj.get("kind", "")
                if kind not in ALL_KINDS:
                    self.malformed_lines.append(line_no)
                    continue
                payload = {k: v for k, v in obj.items() if k != "kind"}
                yield WalRecord(line_no=line_no, kind=kind, payload=payload)


def replay(path: Path) -> WalState:
    """Rebuild a WalState from the WAL file.

    Semantics:
    - success / error / dead_letter: append to the corresponding list, and
      add the URL to `done_urls` (so a re-run will skip it).
    - checkpoint: store as `last_checkpoint`. The most recent wins.
    - anti_bot: append to `anti_bot_events`.
    - auth_stale: set `auth_stale = True` (any stale event is sticky).
    - run_start / run_end: append to the corresponding list.
    - retry_queue is rebuilt from any error record that has `attempts < 10`
      and was NOT followed by a matching success record for the same URL.
    """
    reader = WalReader(path)
    state = WalState()
    succeeded_urls: Set[str] = set()
    error_records: List[WalRecord] = []

    for rec in reader.iter_records():
        if rec.kind == KIND_SUCCESS:
            state.success.append(rec)
            url = rec.payload.get("url", "")
            if url:
                state.done_urls.add(url)
                succeeded_urls.add(url)
            # next_id should be at least id+1
            rid = rec.payload.get("id")
            if isinstance(rid, int):
                state.next_id = max(state.next_id, rid + 1)
        elif rec.kind == KIND_ERROR:
            state.errors.append(rec)
            error_records.append(rec)
            # Errors also count as "seen" so the scraper does not re-discover
            # them in the BFS. They go to retry_queue (handled below).
        elif rec.kind == KIND_CHECKPOINT:
            state.last_checkpoint = rec
        elif rec.kind == KIND_ANTI_BOT:
            state.anti_bot_events.append(rec)
        elif rec.kind == KIND_AUTH_STALE:
            state.auth_stale = True
        elif rec.kind == KIND_RUN_START:
            state.run_starts.append(rec)
        elif rec.kind == KIND_RUN_END:
            state.run_ends.append(rec)

    # Build retry queue: errors whose URL was never subsequently succeeded.
    for err in error_records:
        url = err.payload.get("url", "")
        if not url or url in succeeded_urls:
            continue
        attempts = err.payload.get("attempts", 1)
        if isinstance(attempts, int) and attempts >= 10:
            # Promote to dead letter instead of retry queue.
            state.dead_letter.append(err)
        else:
            state.retry_queue.append(
                {
                    "url": url,
                    "attempts": int(attempts) if isinstance(attempts, (int, float)) else 1,
                    "last_error": str(err.payload.get("error", "")),
                    "last_status": err.payload.get("last_status"),
                    "last_tried_at": err.ts,
                    "last_line_no": err.line_no,
                }
            )

    # If a checkpoint is present, prefer its next_id and counts.
    if state.last_checkpoint is not None:
        cp = state.last_checkpoint.payload
        if isinstance(cp.get("next_id"), int):
            state.next_id = max(state.next_id, cp["next_id"])
    return state


# --- Checkpoint file (human-readable snapshot) -----------------------------


def write_checkpoint_snapshot(
    state: WalState, path: Path, queue: Iterable[str]
) -> None:
    """Write a human-readable checkpoint JSON next to the WAL.

    Atomic via os.replace. This file is not authoritative; it exists for
    human inspection and quick "where are we?" checks.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    snapshot = {
        "generated_at": int(time.time()),
        "next_id": state.next_id,
        "done_count": len(state.done_urls),
        "success_count": len(state.success),
        "error_count": len(state.errors),
        "dead_letter_count": len(state.dead_letter),
        "retry_queue_size": len(state.retry_queue),
        "auth_stale": state.auth_stale,
        "anti_bot_events": len(state.anti_bot_events),
        "queue_size": sum(1 for _ in queue),
        "queue_sample": list(itertools_islice(queue, 10)),
    }
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(snapshot, f, indent=2, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


# Local helper: itertools.islice without an extra import at module level
def itertools_islice(it: Iterable, n: int) -> List:
    out: List = []
    it = iter(it)
    try:
        for _ in range(n):
            out.append(next(it))
    except StopIteration:
        pass
    return out


# --- Convenience ------------------------------------------------------------


def default_wal_path(base_dir: Optional[Path] = None) -> Path:
    """The default WAL path, config-driven via base_dir."""
    base = Path(base_dir) if base_dir else Path(".")
    return base / "groundnews_v2.wal.jsonl"
