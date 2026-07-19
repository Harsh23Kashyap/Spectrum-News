"""Ground News live-DOM diagnostic tool.

This is the FIRST tool we run against the real site. It opens a single URL
and prints:

- The page <title> and <h1> text.
- The raw text of the #bias-ratings block (if present).
- The full set of card-like headings (h2/h3) and their immediate container text.
- The HTML snapshot, written to disk so the parser can be developed offline.
- The user's login state (logged in vs. login wall).

Run:
    python -m groundnews_v2.diagnostic --slug the-washington-post
    python -m groundnews_v2.diagnostic --url https://ground.news/interest/reuters --out fixtures/reuters.html
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    from playwright.sync_api import sync_playwright  # type: ignore
except ImportError as e:  # pragma: no cover
    print("playwright is not installed. Run: pip install playwright && playwright install chromium", file=sys.stderr)
    raise


DEFAULT_SLUG = "the-washington-post"
NAV_TIMEOUT_MS = 30_000


def _safe_text(loc, timeout: int = 2_000) -> str:
    """Best-effort inner_text() with a short timeout. Empty string on failure."""
    try:
        if loc.count() == 0:
            return ""
        return (loc.first.inner_text(timeout=timeout) or "").strip()
    except Exception:
        return ""


def _safe_html(loc, timeout: int = 2_000) -> str:
    """Best-effort inner_html() with a short timeout."""
    try:
        if loc.count() == 0:
            return ""
        return (loc.first.inner_html(timeout=timeout) or "").strip()
    except Exception:
        return ""


def _safe_attr(loc, attr: str) -> str:
    try:
        if loc.count() == 0:
            return ""
        v = loc.first.get_attribute(attr)
        return (v or "").strip()
    except Exception:
        return ""


def probe_url(
    url: str,
    storage_state: Optional[Path] = None,
    headless: bool = True,
) -> Dict[str, Any]:
    """Open a single URL and return a structured diagnostic snapshot."""
    started_at = time.time()
    result: Dict[str, Any] = {
        "url": url,
        "started_at_epoch": started_at,
        "ok": False,
        "error": None,
        "page_title": "",
        "page_url_after_redirects": "",
        "h1": "",
        "logged_in": False,
        "has_login_form": False,
        "has_bias_block": False,
        "bias_block_text": "",
        "bias_block_html": "",
        "headings": [],  # list of {tag, text, container_text}
        "ownership_candidate_text": "",
        "factuality_candidate_text": "",
        "cards": [],  # list of {heading, container_text, container_html}
        "interest_links_count": 0,
        "interest_links_sample": [],
        "raw_html": "",
        "raw_html_size_bytes": 0,
        "load_seconds": 0.0,
    }

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=headless,
            args=["--no-sandbox", "--disable-dev-shm-usage"],
        )
        try:
            kwargs = {}
            if storage_state and storage_state.exists():
                kwargs["storage_state"] = str(storage_state)
            context = browser.new_context(**kwargs)
            page = context.new_page()
            try:
                response = page.goto(url, wait_until="domcontentloaded", timeout=NAV_TIMEOUT_MS)
            except Exception as e:
                result["error"] = f"goto_failed: {type(e).__name__}: {e}"
                return result

            result["page_url_after_redirects"] = page.url
            result["load_seconds"] = round(time.time() - started_at, 3)

            # Light wait for client-side rendering.
            try:
                page.wait_for_timeout(1500)
            except Exception:
                pass

            result["page_title"] = _safe_text(page.locator("title"))
            result["h1"] = _safe_text(page.locator("h1").first)

            # Login detection: a login form, or a redirect to a login page.
            result["has_login_form"] = (
                page.locator("input[type='password']").count() > 0
                or page.locator("form[action*='login']").count() > 0
            )
            # Heuristic for "logged in": page contains "interest" but no login form.
            result["logged_in"] = (
                "interest" in (page.url or "")
                and not result["has_login_form"]
                and bool(result["h1"])
            )

            # Bias block.
            bias = page.locator("#bias-ratings")
            if bias.count() > 0:
                result["has_bias_block"] = True
                result["bias_block_text"] = _safe_text(bias)
                result["bias_block_html"] = _safe_html(bias)

            # All h2/h3/h4 with their nearest small container.
            for tag in ("h2", "h3", "h4"):
                locs = page.locator(tag)
                for i in range(locs.count()):
                    h = locs.nth(i)
                    text = _safe_text(h)
                    if not text:
                        continue
                    # Walk up to the nearest container that includes 'Learn more about'
                    # (matches the existing scraper's heuristic so we can see the same shape).
                    container_text = ""
                    for k in range(1, 8):
                        cand = h.locator(f"xpath=ancestor::div[{k}]")
                        try:
                            t = (cand.inner_text(timeout=1000) or "").strip()
                        except Exception:
                            t = ""
                        if "Learn more about" in t:
                            container_text = t
                            break
                    if not container_text:
                        try:
                            container_text = (h.locator("xpath=ancestor::div[1]").inner_text(timeout=1000) or "").strip()
                        except Exception:
                            container_text = ""
                    result["headings"].append({
                        "tag": tag,
                        "text": text,
                        "container_text": container_text[:1000],
                    })

            # Cards (heading -> container text + html).
            for h in result["headings"]:
                if h["tag"] != "h3":
                    continue
                # The container text is already computed above; locate the
                # container's first 1500 chars of HTML.
                text = h["text"].lower()
                if "ownership" in text or "owner" in text:
                    result["ownership_candidate_text"] = h["container_text"]
                if "factuality" in text:
                    result["factuality_candidate_text"] = h["container_text"]
                result["cards"].append({
                    "heading": h["text"],
                    "container_text": h["container_text"][:600],
                })

            # Interest links: a /interest/ link in any "Similar News Topics" section.
            section_locator = page.locator(
                "xpath=//*[self::h2 or self::h3 or self::h4]"
            )
            for i in range(min(20, section_locator.count())):
                h = section_locator.nth(i)
                h_text = _safe_text(h).lower()
                if "similar" in h_text or "covering" in h_text:
                    try:
                        a_count = h.locator("xpath=ancestor::div[1]//a[contains(@href,'/interest/')]").count()
                    except Exception:
                        a_count = 0
                    result["interest_links_count"] += a_count
            # Direct count of /interest/ links on the page.
            try:
                a_all = page.locator("a[href*='/interest/']")
                result["interest_links_count"] = max(
                    result["interest_links_count"], a_all.count()
                )
                for i in range(min(8, a_all.count())):
                    href = a_all.nth(i).get_attribute("href")
                    if href:
                        result["interest_links_sample"].append(href)
            except Exception:
                pass

            # Full HTML snapshot for offline parser development.
            try:
                result["raw_html"] = page.content()
            except Exception as e:
                result["raw_html"] = f"<error capturing html: {e}>"
            result["raw_html_size_bytes"] = len(result["raw_html"])

            result["ok"] = True
        finally:
            browser.close()

    return result


def print_report(report: Dict[str, Any]) -> None:
    print("=" * 70)
    print(f"URL: {report['url']}")
    if report.get("page_url_after_redirects") and report["page_url_after_redirects"] != report["url"]:
        print(f"Redirected to: {report['page_url_after_redirects']}")
    print(f"Load time: {report.get('load_seconds')}s")
    print(f"OK: {report.get('ok')}, Error: {report.get('error')}")
    print(f"Page title: {report.get('page_title')!r}")
    print(f"H1: {report.get('h1')!r}")
    print(f"Logged in: {report.get('logged_in')}  (login form present: {report.get('has_login_form')})")
    print(f"#bias-ratings present: {report.get('has_bias_block')}")
    if report.get("has_bias_block"):
        print("--- bias block text (first 500 chars) ---")
        print((report.get("bias_block_text") or "")[:500])
    print()
    print(f"Headings found: {len(report.get('headings', []))}")
    for h in report.get("headings", [])[:20]:
        print(f"  <{h['tag']}> {h['text']!r}")
    print()
    print(f"Cards (h3 with container): {len(report.get('cards', []))}")
    for c in report.get("cards", [])[:10]:
        print(f"  CARD: {c['heading']!r}")
        if c["container_text"]:
            print("    container_text (first 400):")
            print("    " + c["container_text"][:400].replace("\n", "\n    "))
    print()
    if report.get("ownership_candidate_text"):
        print("Ownership candidate (first 400):")
        print(report["ownership_candidate_text"][:400])
    if report.get("factuality_candidate_text"):
        print("Factuality candidate (first 400):")
        print(report["factuality_candidate_text"][:400])
    print()
    print(f"Interest links on page: {report.get('interest_links_count')}")
    for u in report.get("interest_links_sample", [])[:8]:
        print(f"  {u}")
    print()
    print(f"Raw HTML size: {report.get('raw_html_size_bytes')} bytes")
    print("=" * 70)


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="python -m groundnews_v2.diagnostic",
        description="Open a single Ground News URL and print the live DOM structure.",
    )
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--slug", help="Interest slug (e.g. the-washington-post)")
    g.add_argument("--url", help="Full URL")
    p.add_argument(
        "--state",
        type=Path,
        default=None,
        help="Path to storage_state.json (default: GROUNDNEWS_STATE_PATH or auto).",
    )
    p.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Write the full HTML snapshot to this file (for offline parser dev).",
    )
    p.add_argument(
        "--out-json",
        type=Path,
        default=None,
        help="Write the full diagnostic JSON to this file.",
    )
    p.add_argument(
        "--headless",
        action="store_true",
        default=True,
        help="Run headless (default: True).",
    )
    p.add_argument(
        "--no-headless",
        dest="headless",
        action="store_false",
        help="Run with a visible browser (useful for debugging).",
    )
    return p


def main(argv: Optional[List[str]] = None) -> int:
    args = _build_parser().parse_args(argv)
    url = args.url or f"https://ground.news/interest/{args.slug}"
    state_path = args.state
    if state_path is None:
        from .storage_state import default_state_path
        state_path = default_state_path()
    report = probe_url(url, storage_state=state_path, headless=args.headless)
    print_report(report)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(report.get("raw_html", ""), encoding="utf-8")
        print(f"HTML snapshot written to: {args.out}")
    if args.out_json:
        args.out_json.parent.mkdir(parents=True, exist_ok=True)
        # Don't dump the raw HTML into the JSON (too big); keep a path reference.
        report_to_dump = dict(report)
        if args.out and not args.out_json:
            report_to_dump["raw_html_path"] = str(args.out)
        report_to_dump["raw_html"] = ""
        args.out_json.write_text(
            json.dumps(report_to_dump, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        print(f"Diagnostic JSON written to: {args.out_json}")
    return 0 if report.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
