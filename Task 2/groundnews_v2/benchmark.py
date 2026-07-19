"""Benchmark the v2 scraper against 50 Ground News interest queries.

For each query (slug or topic):
  - Navigate to https://ground.news/interest/<slug>
  - Run the parser
  - Time the navigation + parse
  - Record: slug, outlet, time_seconds, has_bias, has_factuality, has_ownership,
    total_fields_filled, partial, parse_notes

Output: a CSV file with one row per query, plus a stdout summary.

Usage:
  python -m groundnews_v2.benchmark --out benchmark.csv
  python -m groundnews_v2.benchmark --queries fifa-world-cup moody --out short.csv
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import json
import statistics
import sys
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import List, Optional

try:
    from playwright.async_api import async_playwright  # type: ignore
except ImportError:
    print("playwright not installed. Run: pip install playwright && playwright install chromium", file=sys.stderr)
    raise

from .parser import parse  # type: ignore
from .storage_state import default_state_path  # type: ignore


# --- Default 50-query test set --------------------------------------------

DEFAULT_QUERIES: List[str] = [
    # 15 outlets
    "the-washington-post",
    "cnn",
    "fox-news",
    "bbc-news",
    "al-jazeera",
    "reuters",
    "the-guardian",
    "associated-press-news",
    "nbc-news",
    "usa-today",
    "the-new-york-times",
    "the-hindu",
    "the-times-of-india",
    "abc-news",
    "bloomberg",
    # 15 topics
    "fifa-world-cup",
    "world-war",
    "climate-change",
    "ai",
    "ukraine",
    "covid",
    "nato",
    "ai_8e72ad",
    "putin",
    "trump",
    "elon-musk",
    "taylor-swift",
    "olympics",
    "bitcoin",
    "tesla",
    # 10 people / events / misc
    "moody",
    "putin_8d99d5",
    "zelenskyy",
    "xi-jinping",
    "biden",
    "harry",
    "meghan",
    "epstein",
    "chatgpt",
    "openai",
    "climate",
    "walmart",
    "ai_8e72ad",
    "israel",
    "hamas",
    "north-korea",
    "russia",
    "china",
    "vaccine",
    "european-union",
]


# --- Per-query result ------------------------------------------------------


@dataclass
class QueryResult:
    slug: str
    url: str
    outlet: str
    bias_average: str
    bias_sources: int
    factuality_average: str
    factuality_sources: int
    ownership: str
    total_fields_filled: int
    partial: bool
    nav_seconds: float
    parse_seconds: float
    total_seconds: float
    http_status: Optional[int]
    parse_notes: str

    def to_csv_row(self) -> dict:
        return asdict(self)


# --- Benchmark -------------------------------------------------------------


@dataclass
class BenchmarkSummary:
    total_queries: int = 0
    successful: int = 0
    partial: int = 0
    failed: int = 0
    avg_total_seconds: float = 0.0
    median_total_seconds: float = 0.0
    p95_total_seconds: float = 0.0
    min_total_seconds: float = 0.0
    max_total_seconds: float = 0.0
    avg_nav_seconds: float = 0.0
    avg_parse_seconds: float = 0.0
    with_bias: int = 0
    with_factuality: int = 0
    with_ownership: int = 0
    with_any_data: int = 0
    field_fill_rate_pct: float = 0.0

    def to_dict(self) -> dict:
        return asdict(self)


NAV_TIMEOUT_MS = 30_000


def _summarize(results: List[QueryResult]) -> BenchmarkSummary:
    if not results:
        return BenchmarkSummary()
    times = sorted(r.total_seconds for r in results)
    n = len(times)
    p95_idx = max(0, int(n * 0.95) - 1)
    s = BenchmarkSummary(
        total_queries=n,
        successful=sum(1 for r in results if not r.partial and r.outlet),
        partial=sum(1 for r in results if r.partial),
        failed=sum(1 for r in results if r.nav_seconds == 0.0 and r.outlet == ""),
        avg_total_seconds=round(statistics.mean(times), 3),
        median_total_seconds=round(statistics.median(times), 3),
        p95_total_seconds=round(times[p95_idx], 3),
        min_total_seconds=round(min(times), 3),
        max_total_seconds=round(max(times), 3),
        avg_nav_seconds=round(statistics.mean(r.nav_seconds for r in results), 3),
        avg_parse_seconds=round(statistics.mean(r.parse_seconds for r in results), 3),
        with_bias=sum(1 for r in results if r.bias_average),
        with_factuality=sum(1 for r in results if r.factuality_average),
        with_ownership=sum(1 for r in results if r.ownership),
        with_any_data=sum(1 for r in results if r.outlet or r.bias_average or r.factuality_average or r.ownership),
    )
    s.field_fill_rate_pct = round(
        100.0 * (s.with_bias + s.with_factuality + s.with_ownership) / (3 * n), 1
    )
    return s


async def _scrape_one(context, slug: str) -> QueryResult:
    """Open one URL in a fresh page, parse, return a QueryResult."""
    url = f"https://ground.news/interest/{slug}"
    page = await context.new_page()
    http_status: Optional[int] = None
    nav_start = time.perf_counter()
    try:
        response = await page.goto(url, wait_until="domcontentloaded", timeout=NAV_TIMEOUT_MS)
        if response is not None:
            try:
                http_status = response.status
            except Exception:
                pass
    except Exception:
        await page.close()
        return QueryResult(
            slug=slug, url=url, outlet="", bias_average="", bias_sources=0,
            factuality_average="", factuality_sources=0, ownership="",
            total_fields_filled=0, partial=True, nav_seconds=0.0, parse_seconds=0.0,
            total_seconds=0.0, http_status=http_status,
            parse_notes="nav_timeout_or_exception",
        )
    nav_end = time.perf_counter()
    nav_seconds = round(nav_end - nav_start, 3)

    parse_start = time.perf_counter()
    try:
        record = await parse(page, url=url, http_status=http_status)
    except Exception as e:
        await page.close()
        return QueryResult(
            slug=slug, url=url, outlet="", bias_average="", bias_sources=0,
            factuality_average="", factuality_sources=0, ownership="",
            total_fields_filled=0, partial=True, nav_seconds=nav_seconds, parse_seconds=0.0,
            total_seconds=nav_seconds, http_status=http_status,
            parse_notes=f"parse_exception: {type(e).__name__}",
        )
    parse_end = time.perf_counter()
    parse_seconds = round(parse_end - parse_start, 3)
    await page.close()

    total_seconds = round(nav_seconds + parse_seconds, 3)
    fields = sum(1 for f in [
        bool(record.outlet),
        bool(record.media_bias.get("average")),
        bool(record.media_bias.get("by_source")),
        bool(record.factuality.get("average")),
        bool(record.factuality.get("by_source")),
        bool(record.ownership),
    ] if f)
    return QueryResult(
        slug=slug,
        url=url,
        outlet=record.outlet,
        bias_average=record.media_bias.get("average", ""),
        bias_sources=len(record.media_bias.get("by_source", {})),
        factuality_average=record.factuality.get("average", ""),
        factuality_sources=len(record.factuality.get("by_source", {})),
        ownership=record.ownership,
        total_fields_filled=fields,
        partial=record.partial,
        nav_seconds=nav_seconds,
        parse_seconds=parse_seconds,
        total_seconds=total_seconds,
        http_status=http_status,
        parse_notes="; ".join(record.parse_notes) if record.parse_notes else "",
    )


async def _run_benchmark(
    queries: List[str],
    storage_state: Optional[Path] = None,
    concurrency: int = 1,
) -> List[QueryResult]:
    if storage_state is None:
        storage_state = default_state_path()
    if not storage_state.exists():
        raise FileNotFoundError(
            f"storage_state.json not found at {storage_state}. "
            f"Run: python -m groundnews_v2.storage_state reauth"
        )

    results: List[QueryResult] = []
    sem = asyncio.Semaphore(concurrency)
    started_at = time.time()

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True, args=["--no-sandbox", "--disable-dev-shm-usage"]
        )
        try:
            context = await browser.new_context(storage_state=str(storage_state))

            async def run_with_sem(slug: str):
                async with sem:
                    r = await _scrape_one(context, slug)
                    return r

            tasks = [asyncio.create_task(run_with_sem(slug)) for slug in queries]
            completed = 0
            total = len(tasks)
            for fut in asyncio.as_completed(tasks):
                r = await fut
                results.append(r)
                completed += 1
                elapsed = time.time() - started_at
                rate = completed / elapsed if elapsed > 0 else 0
                print(
                    f"[{completed}/{total}] {r.slug:30} outlet={r.outlet[:30]!r:34} "
                    f"bias={r.bias_average!r:14} fact={r.factuality_average!r:14} "
                    f"own={(r.ownership or '')[:24]!r:26} {r.total_seconds}s",
                    flush=True,
                )
            await context.close()
        finally:
            await browser.close()
    return results


# --- CLI -------------------------------------------------------------------


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="python -m groundnews_v2.benchmark",
        description="Benchmark the v2 scraper against 50 Ground News queries.",
    )
    p.add_argument(
        "--queries", nargs="*", default=None,
        help="Specific slugs to test. Default: the built-in 50-query set.",
    )
    p.add_argument("--out", type=Path, default=Path("benchmark.csv"),
                   help="Output CSV path.")
    p.add_argument(
        "--concurrency", type=int, default=4,
        help="Number of concurrent pages. Default: 4.",
    )
    p.add_argument("--state", type=Path, default=None,
                   help="Path to storage_state.json. Default: auto-detect.")
    p.add_argument(
        "--limit", type=int, default=None,
        help="If set, only run the first N queries (for quick smoke testing).",
    )
    return p


def main(argv: Optional[List[str]] = None) -> int:
    args = _build_parser().parse_args(argv)
    queries = args.queries or DEFAULT_QUERIES
    if args.limit is not None:
        queries = queries[: args.limit]

    print(f"Running benchmark on {len(queries)} queries, concurrency={args.concurrency}")
    print(f"Output: {args.out}")
    print()
    results = asyncio.run(
        _run_benchmark(queries, storage_state=args.state, concurrency=args.concurrency)
    )

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", encoding="utf-8", newline="") as f:
        if not results:
            print("No results to write.")
            return 0
        writer = csv.DictWriter(f, fieldnames=list(results[0].to_csv_row().keys()))
        writer.writeheader()
        for r in results:
            writer.writerow(r.to_csv_row())
    print(f"\nWrote {len(results)} rows to {args.out}")

    summary = _summarize(results)
    print()
    print("=" * 60)
    print("Benchmark summary")
    print("=" * 60)
    print(json.dumps(summary.to_dict(), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
