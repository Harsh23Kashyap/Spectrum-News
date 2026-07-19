"""Ground News Scraper v2 — CLI entry point.

Subcommands:

  scrape       Run a scrape. Reads the WAL on startup (resumes), runs the
               async orchestrator, writes results as it goes.
  status       Print a summary of the current WAL state (counts only).
  compact      Convert the WAL to a final JSONL of records (successes only,
               or all with --include-partial).
  validate     Validate the storage_state.json (alias for
               python -m groundnews_v2.storage_state validate).
  reauth       Open Chromium so the user can re-login (alias for
               python -m groundnews_v2.storage_state reauth).
  diagnostic   Open a single URL and print the live DOM (alias for
               python -m groundnews_v2.diagnostic).

Usage:

  python -m groundnews_v2 scrape \\
      --seed the-washington-post reuters \\
      --max 50 \\
      --concurrency 8

  python -m groundnews_v2 status

  python -m groundnews_v2 compact --out final.jsonl --include-partial
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path
from typing import List, Optional, Tuple

from .queue_manager import QueueManager
from .scraper import Scraper, ScraperConfig, run_scrape
from .wal import WalReader, WalWriter, replay


# --- Subcommand handlers ---------------------------------------------------


def _cmd_scrape(args: argparse.Namespace) -> int:
    from .scraper import run_scrape as _run
    stats, qm = asyncio.run(
        _run(
            seed_slugs=args.seed,
            max_unique=args.max,
            initial_n=args.concurrency,
            wal_path=Path(args.wal),
            storage_state_path=Path(args.state) if args.state else None,
            run_id=args.run_id,
        )
    )
    summary = qm.summary()
    print()
    print("=" * 60)
    print("Run summary")
    print("=" * 60)
    print(json.dumps(stats.to_dict(), indent=2))
    print()
    print(json.dumps(summary, indent=2))
    return 0


def _cmd_status(args: argparse.Namespace) -> int:
    p = Path(args.wal)
    if not p.exists():
        print(f"WAL not found: {p}")
        return 1
    state = replay(p)
    print(json.dumps({
        "wal_path": str(p),
        "next_id": state.next_id,
        "done_count": len(state.done_urls),
        "success_count": len(state.success),
        "error_count": len(state.errors),
        "dead_letter_count": len(state.dead_letter),
        "retry_queue_size": len(state.retry_queue),
        "auth_stale": state.auth_stale,
        "anti_bot_events": len(state.anti_bot_events),
        "record_count": state.record_count(),
    }, indent=2))
    return 0


def _cmd_compact(args: argparse.Namespace) -> int:
    p = Path(args.wal)
    if not p.exists():
        print(f"WAL not found: {p}")
        return 1
    state = replay(p)
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    n_written = 0
    with out_path.open("w", encoding="utf-8") as f:
        # Successes first, in id order.
        succ_sorted = sorted(state.success, key=lambda r: r.payload.get("id", 0))
        for rec in succ_sorted:
            if not args.include_partial and rec.payload.get("partial", False):
                continue
            row = {
                "id": rec.payload.get("id"),
                "url": rec.payload.get("url"),
                "partial": rec.payload.get("partial", False),
                "record": rec.payload.get("record", {}),
            }
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            n_written += 1
        if args.include_partial:
            # Append errors too, with their info.
            for rec in state.errors:
                row = {
                    "id": rec.payload.get("id"),
                    "url": rec.payload.get("url"),
                    "error": rec.payload.get("error"),
                    "attempts": rec.payload.get("attempts", 1),
                    "last_status": rec.payload.get("last_status"),
                    "kind": "error",
                }
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
                n_written += 1
    print(f"Wrote {n_written} records to {out_path}")
    return 0


def _cmd_validate(args: argparse.Namespace) -> int:
    from .storage_state import validate
    summary = validate(Path(args.state) if args.state else None)
    print(json.dumps(summary.to_dict(), indent=2))
    return 0 if summary.valid else 1


def _cmd_reauth(args: argparse.Namespace) -> int:
    from .storage_state import reauth
    out = reauth(out_path=Path(args.out) if args.out else None, headless=args.headless)
    print(f"Saved: {out}")
    return 0


def _cmd_diagnostic(args: argparse.Namespace) -> int:
    from .diagnostic import main as diag_main
    new_argv = []
    if args.slug:
        new_argv.extend(["--slug", args.slug])
    if args.url:
        new_argv.extend(["--url", args.url])
    if args.state:
        new_argv.extend(["--state", args.state])
    if args.out:
        new_argv.extend(["--out", args.out])
    if args.out_json:
        new_argv.extend(["--out-json", args.out_json])
    if args.headless:
        new_argv.append("--headless")
    else:
        new_argv.append("--no-headless")
    return diag_main(new_argv)


# --- Argument parser ------------------------------------------------------


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="python -m groundnews_v2",
        description="Ground News Scraper v2 — standalone, fault-tolerant, latency-tuned.",
    )
    sub = p.add_subparsers(dest="cmd", required=True)

    # scrape
    sp = sub.add_parser("scrape", help="Run a scrape (resumes from WAL on startup).")
    sp.add_argument(
        "--seed",
        nargs="*",
        default=["the-washington-post"],
        help="Interest slugs or full URLs to seed the BFS. Default: the-washington-post.",
    )
    sp.add_argument(
        "--seed-file",
        type=Path,
        default=None,
        help="Read seeds from a file (one per line, # for comments).",
    )
    sp.add_argument(
        "--max",
        type=int,
        default=None,
        help="Stop after this many successful records. Default: unlimited.",
    )
    sp.add_argument(
        "--concurrency",
        type=int,
        default=8,
        help="Initial number of concurrent pages. Default: 8.",
    )
    sp.add_argument(
        "--wal",
        type=Path,
        default=Path("groundnews_v2.wal.jsonl"),
        help="Path to the WAL. Default: ./groundnews_v2.wal.jsonl",
    )
    sp.add_argument(
        "--state",
        type=Path,
        default=None,
        help="Path to storage_state.json. Default: auto-detect.",
    )
    sp.add_argument(
        "--run-id",
        default=None,
        help="Optional run identifier. Default: auto-generated.",
    )
    sp.set_defaults(func=_cmd_scrape)

    # status
    sp = sub.add_parser("status", help="Print a summary of the current WAL.")
    sp.add_argument("--wal", type=Path, default=Path("groundnews_v2.wal.jsonl"))
    sp.set_defaults(func=_cmd_status)

    # compact
    sp = sub.add_parser("compact", help="Convert the WAL to a final JSONL.")
    sp.add_argument("--wal", type=Path, default=Path("groundnews_v2.wal.jsonl"))
    sp.add_argument(
        "--out",
        type=Path,
        default=Path("groundnews_v2_final.jsonl"),
        help="Output JSONL path.",
    )
    sp.add_argument(
        "--include-partial",
        action="store_true",
        help="Include partial records and errors in the output.",
    )
    sp.set_defaults(func=_cmd_compact)

    # validate
    sp = sub.add_parser("validate", help="Validate the storage_state.json.")
    sp.add_argument("--state", type=Path, default=None)
    sp.set_defaults(func=_cmd_validate)

    # reauth
    sp = sub.add_parser("reauth", help="Re-authenticate and save a new state.")
    sp.add_argument("--out", type=Path, default=None)
    sp.add_argument("--headless", action="store_true")
    sp.set_defaults(func=_cmd_reauth)

    # diagnostic
    sp = sub.add_parser("diagnostic", help="Open a URL and print the live DOM.")
    sp.add_argument("--slug", default=None)
    sp.add_argument("--url", default=None)
    sp.add_argument("--state", type=Path, default=None)
    sp.add_argument("--out", type=Path, default=None)
    sp.add_argument("--out-json", type=Path, default=None)
    sp.add_argument("--headless", action="store_true", default=True)
    sp.add_argument("--no-headless", dest="headless", action="store_false")
    sp.set_defaults(func=_cmd_diagnostic)

    return p


def main(argv: Optional[List[str]] = None) -> int:
    args = _build_parser().parse_args(argv)
    # If --seed-file is provided, merge it into args.seed.
    if getattr(args, "cmd", None) == "scrape" and getattr(args, "seed_file", None):
        from .queue_manager import load_seed_list
        extra = load_seed_list(args.seed_file)
        if extra:
            args.seed = list(args.seed or []) + extra
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
