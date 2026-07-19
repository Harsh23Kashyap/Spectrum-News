"""Ground News authentication state.

The existing pipeline saves a Playwright `storage_state.json` from a one-time
login via noVNC. This module:

- Loads + validates the state file.
- Detects Colab vs local paths.
- Provides a `reauth` subcommand that opens a headful Chromium so the user
  can re-login interactively when the session expires.

It is intentionally separate from the scraper so it can be unit-tested
without spinning up a browser.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


# --- Path resolution --------------------------------------------------------

# This file is the source of truth for "where the auth state lives by default."
# Resolution order (first match wins):
#   1. GROUNDNEWS_STATE_PATH env var (absolute or relative)
#   2. /content/storage_state.json (legacy Colab path)
#   3. <package_dir>/storage_state.json — sits next to this module
#      (so the user can just `cp` the file once and the CLI finds it)
#   4. ./storage_state.json — current working directory
COLAB_LEGACY_PATH = Path("/content/storage_state.json")
PACKAGE_DIR = Path(__file__).resolve().parent
PACKAGE_STATE_PATH = PACKAGE_DIR / "storage_state.json"
LOCAL_CWD_STATE_PATH = Path("storage_state.json")


def detect_runtime() -> str:
    """Return "colab" if we are running inside Google Colab, else "local"."""
    if Path("/content").exists() and os.access("/content", os.W_OK):
        return "colab"
    return "local"


def _resolve_existing_state_path() -> Optional[Path]:
    """Walk the search order and return the first existing candidate.

    Returns None if no candidate exists yet (so the caller can decide what
    to do — e.g. prompt for reauth).
    """
    for candidate in (COLAB_LEGACY_PATH, PACKAGE_STATE_PATH, LOCAL_CWD_STATE_PATH):
        try:
            p = candidate.expanduser().resolve()
        except Exception:
            continue
        if p.exists():
            return p
    return None


def default_state_path() -> Path:
    """The default location of the storage_state.json file.

    Priority:
      1. GROUNDNEWS_STATE_PATH env var (if set and non-empty).
      2. First existing candidate from the search order
         (Colab legacy > package dir > cwd).
      3. The package-dir default (so the CLI can tell the user exactly
         where to drop the file).
    """
    override = os.getenv("GROUNDNEWS_STATE_PATH", "").strip()
    if override:
        return Path(override).expanduser().resolve()
    found = _resolve_existing_state_path()
    if found is not None:
        return found
    if detect_runtime() == "colab":
        return COLAB_LEGACY_PATH
    return PACKAGE_STATE_PATH


# --- Validation -------------------------------------------------------------

MIN_COOKIES = 1  # a logged-in Ground News session has at least 1 auth cookie
REQUIRED_COOKIE_KEYS = {"name", "value", "domain"}


class StateValidationError(Exception):
    """Raised when the storage_state.json file is missing or malformed."""


@dataclass(frozen=True)
class StateSummary:
    """A small, JSON-serializable summary of the state for logging/CLI."""

    path: str
    exists: bool
    valid: bool
    cookie_count: int
    origin_count: int
    has_session: bool
    reason: str = ""

    def to_dict(self) -> dict:
        return {
            "path": self.path,
            "exists": self.exists,
            "valid": self.valid,
            "cookie_count": self.cookie_count,
            "origin_count": self.origin_count,
            "has_session": self.has_session,
            "reason": self.reason,
        }


def _looks_like_valid_cookie(cookie: dict) -> bool:
    if not isinstance(cookie, dict):
        return False
    if not REQUIRED_COOKIE_KEYS.issubset(cookie.keys()):
        return False
    if not cookie.get("name") or not cookie.get("value"):
        return False
    if not cookie.get("domain"):
        return False
    return True


def load(path: Optional[Path] = None) -> dict:
    """Load the storage_state.json file and return the raw dict.

    Raises StateValidationError if the file is missing or malformed.
    """
    p = (path or default_state_path()).expanduser().resolve()
    if not p.exists():
        raise StateValidationError(f"storage_state file not found at {p}")
    try:
        with p.open("r", encoding="utf-8") as f:
            data = json.load(f)
    except json.JSONDecodeError as e:
        raise StateValidationError(f"storage_state at {p} is not valid JSON: {e}") from e
    if not isinstance(data, dict):
        raise StateValidationError(
            f"storage_state at {p} is not a JSON object (got {type(data).__name__})"
        )
    if "cookies" not in data:
        raise StateValidationError(
            f"storage_state at {p} is missing the 'cookies' key"
        )
    if not isinstance(data["cookies"], list):
        raise StateValidationError(
            f"storage_state at {p}: 'cookies' must be a list (got {type(data['cookies']).__name__})"
        )
    return data


def validate(path: Optional[Path] = None) -> StateSummary:
    """Inspect the storage_state file and return a StateSummary."""
    p = (path or default_state_path()).expanduser().resolve()
    if not p.exists():
        return StateSummary(
            path=str(p),
            exists=False,
            valid=False,
            cookie_count=0,
            origin_count=0,
            has_session=False,
            reason="file_not_found",
        )
    try:
        data = load(p)
    except StateValidationError as e:
        return StateSummary(
            path=str(p),
            exists=True,
            valid=False,
            cookie_count=0,
            origin_count=0,
            has_session=False,
            reason=str(e),
        )

    cookies = data.get("cookies", [])
    valid_cookies = [c for c in cookies if _looks_like_valid_cookie(c)]
    origins = data.get("origins", [])
    has_ground_cookies = any(
        isinstance(c, dict) and "ground.news" in str(c.get("domain", "")).lower()
        for c in valid_cookies
    )
    if len(valid_cookies) < MIN_COOKIES:
        return StateSummary(
            path=str(p),
            exists=True,
            valid=False,
            cookie_count=len(valid_cookies),
            origin_count=len(origins) if isinstance(origins, list) else 0,
            has_session=False,
            reason=f"no_valid_cookies (need >= {MIN_COOKIES})",
        )
    if not has_ground_cookies:
        return StateSummary(
            path=str(p),
            exists=True,
            valid=False,
            cookie_count=len(valid_cookies),
            origin_count=len(origins) if isinstance(origins, list) else 0,
            has_session=False,
            reason="no_ground_news_cookies_found",
        )
    return StateSummary(
        path=str(p),
        exists=True,
        valid=True,
        cookie_count=len(valid_cookies),
        origin_count=len(origins) if isinstance(origins, list) else 0,
        has_session=has_ground_cookies,
        reason="ok",
    )


# --- Re-authentication ------------------------------------------------------


def reauth(out_path: Optional[Path] = None, headless: bool = False) -> Path:
    """Open Chromium (default: headful) so the user can re-login.

    Saves the storage state to `out_path` (defaults to `default_state_path()`).
    Returns the path of the saved state.
    """
    try:
        from playwright.sync_api import sync_playwright  # type: ignore
    except ImportError as e:
        raise RuntimeError(
            "playwright is not installed. Run: pip install playwright && playwright install chromium"
        ) from e

    target = (out_path or default_state_path()).expanduser().resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=headless,
            args=["--no-sandbox", "--disable-dev-shm-usage"],
        )
        try:
            context = browser.new_context()
            page = context.new_page()
            page.goto("https://ground.news", wait_until="domcontentloaded")
            print("→ In the browser window, log into Ground News.")
            print("  When you are fully logged in, come back here and press ENTER.")
            input("Press ENTER to save the session →")
            context.storage_state(path=str(target))
        finally:
            browser.close()
    summary = validate(target)
    print(json.dumps(summary.to_dict(), indent=2))
    if not summary.valid:
        raise StateValidationError(
            f"Saved state at {target} is not valid: {summary.reason}"
        )
    return target


# --- CLI --------------------------------------------------------------------


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="python -m groundnews_v2.storage_state",
        description="Validate or refresh the Ground News Playwright storage state.",
    )
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("validate", help="Inspect the storage_state file and exit.")
    p_validate = sub.add_parser(
        "check",
        help="Alias for validate (exits 0 if valid, 1 if not).",
    )
    p_validate.add_argument(
        "--path",
        type=Path,
        default=None,
        help="Override the storage_state.json path.",
    )

    p_reauth = sub.add_parser(
        "reauth",
        help="Open Chromium so the user can re-login and save a new state.",
    )
    p_reauth.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Override the output path for the new state.",
    )
    p_reauth.add_argument(
        "--headless",
        action="store_true",
        help="Run Chromium in headless mode (not recommended for login).",
    )
    return p


def main(argv: Optional[list] = None) -> int:
    args = _build_parser().parse_args(argv)
    if args.cmd == "validate" or args.cmd == "check":
        path = getattr(args, "path", None)
        summary = validate(path)
        print(json.dumps(summary.to_dict(), indent=2))
        return 0 if summary.valid else 1
    if args.cmd == "reauth":
        out = reauth(out_path=args.out, headless=args.headless)
        print(f"Saved to: {out}")
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
