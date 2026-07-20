"""Ground News interest-page parser.

Given a Playwright Page (already navigated to ground.news/interest/<slug>),
extract the outlet, media bias, factuality, and ownership into a Record.

The parser is **DOM-based**, not text-based. We locate elements via stable
selectors (anchor IDs, badge classes, section containers) instead of relying
on `inner_text()` which depends on browser layout. This makes the parser
tolerant of whitespace, line breaks, and minor HTML refactors.

DOM contract (observed from live diagnostic + saved HTML, 2026-07-19):

  <h1>News from {outlet_name}</h1>

  <div id="bias-ratings">
    <h3>Media Bias Ratings</h3>
    <div>Average Bias Rating: <div class="...badge">Lean Left</div></div>
    <div>
      <div class="...badge">Lean Left</div>by
      <a id="interest-bias-review-AllSides"
         href="https://www.allsides.com/...">AllSides</a>
    </div>
    <div>... (one block per source) ...</div>
  </div>

  <h3>Factuality</h3>
  <div>... mirror structure, with same interest-bias-review-* anchor IDs ...</div>

  <h3>Ownership</h3>
  <div class="...badge ...">Other: Jeff Bezos</div>

Page types we handle:
  1. Full data: outlet + bias + factuality + ownership all present.
  2. Empty data: h1 present but bias block has no ratings (e.g. fox-news).
  3. 404 stub: no h1, no #bias-ratings, no h3 cards. partial=True, all empty.

This module is pure DOM logic: it takes a Page and returns a Record. It
never touches the network and never holds state.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional


# --- CSS selectors ---------------------------------------------------------

# Inside #bias-ratings: each source's review anchor uses this id prefix.
REVIEW_ANCHOR_ID_PREFIX = "interest-bias-review-"

# Badge class fragment that marks the rating chip on the bias / factuality cards.
# The full class list varies, but they all include this fragment.
BIAS_BADGE_CLASS_FRAGMENT = "rounded-[4px]"

# A more specific selector that picks up the rating badges inside a card.
# They are the "rounded-[4px] text-12 ... bg-ground-new-dark-blue" elements.
BIAS_RATING_BADGE_SELECTOR = (
    "div.rounded-\\[4px\\].bg-ground-new-dark-blue, "
    "div.rounded-\\[4px\\][class*='bg-ground-new-dark-blue']"
)
FACTUALITY_BADGE_SELECTOR = (
    "div.rounded-\\[4px\\].bg-factuality-high, "
    "div.rounded-\\[4px\\][class*='bg-factuality-']"
)
# Ownership badge: a div with rounded corners and one of the mediaopoly classes.
OWNERSHIP_BADGE_SELECTOR = "div.rounded-\\[4px\\][class*='bg-mediaopoly-']"

# Element ids used by the page to mark per-source review links.
REVIEW_ID_TO_SOURCE = {
    "interest-bias-review-allsides": "AllSides",
    "interest-bias-review-ad-fontes-media": "Ad Fontes Media",
    "interest-bias-review-media-bias-fact-check": "Media Bias/Fact Check",
}


# --- Data classes ----------------------------------------------------------


@dataclass
class Record:
    """The extracted record for one interest page."""

    outlet: str = ""
    url: str = ""
    media_bias: Dict[str, Any] = field(default_factory=lambda: {"average": "", "by_source": {}})
    factuality: Dict[str, Any] = field(default_factory=lambda: {"average": "", "by_source": {}})
    ownership: str = ""
    http_status: Optional[int] = None
    partial: bool = False
    parse_notes: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    def has_any_data(self) -> bool:
        return bool(
            self.outlet
            or self.media_bias.get("average")
            or self.media_bias.get("by_source")
            or self.factuality.get("average")
            or self.factuality.get("by_source")
            or self.ownership
        )


# --- Low-level helpers -----------------------------------------------------


def _safe_text(loc, timeout_ms: int = 2_000) -> str:
    try:
        if loc.count() == 0:
            return ""
        return (loc.first.inner_text(timeout=timeout_ms) or "").strip()
    except Exception:
        return ""


async def _async_text(loc, timeout_ms: int = 2_000) -> str:
    try:
        cnt = await loc.count()
        if cnt == 0:
            return ""
        return ((await loc.first.inner_text(timeout=timeout_ms)) or "").strip()
    except Exception:
        return ""


async def _async_attr(loc, name: str) -> str:
    try:
        cnt = await loc.count()
        if cnt == 0:
            return ""
        v = await loc.first.get_attribute(name)
        return (v or "").strip()
    except Exception:
        return ""


async def _async_count(loc) -> int:
    try:
        return await loc.count()
    except Exception:
        return 0


def _clean_outlet(h1_text: str) -> str:
    """Strip the 'News from ' prefix that Ground News adds to every h1."""
    s = (h1_text or "").strip()
    if s.lower().startswith("news from "):
        s = s[len("News from "):]
    return s.strip()


async def _find_card_by_heading(page, heading_text: str) -> Optional[Any]:
    """Return a Playwright locator for the section container of an h3.

    Walks ancestors up to 7 levels looking for one whose inner text contains
    the marker text "Learn more about" (the trailing link inside the card).
    Returns None if not found.
    """
    h3 = page.locator(
        f"xpath=//h3[contains(normalize-space(), {heading_text!r})]"
    ).first
    try:
        if (await h3.count()) == 0:
            return None
        # wait_for is best-effort; we still proceed even if the element isn't
        # "visible" (which it might not be in fixture HTML). Short timeout
        # because the live page is loaded by the scraper before we get here.
        try:
            await h3.wait_for(timeout=2_000, state="attached")
        except Exception:
            pass
    except Exception:
        return None
    for k in range(1, 8):
        cand = h3.locator(f"xpath=ancestor::div[{k}]")
        try:
            if (await cand.count()) == 0:
                break
            if (await cand.locator("xpath=.//a[contains(@href, '/rating-system#')]").count()) > 0:
                return cand
        except Exception:
            continue
    try:
        return h3.locator("xpath=ancestor::div[1]")
    except Exception:
        return None


# --- Card-specific extractors ----------------------------------------------


async def _extract_outlet(page) -> tuple[str, list[str]]:
    notes: list[str] = []
    h1_text = await _async_text(page.locator("h1").first)
    if not h1_text:
        notes.append("h1_missing_or_empty")
    return _clean_outlet(h1_text), notes


async def _extract_bias_block(page) -> tuple[Dict[str, Any], list[str]]:
    notes: list[str] = []
    bias_root = page.locator("#bias-ratings").first
    if (await bias_root.count()) == 0:
        notes.append("bias_block_missing")
        return {"average": "", "by_source": {}}, notes

    average = ""
    try:
        first_badge = bias_root.locator("div.rounded-\\[4px\\]").first
        if (await first_badge.count()) > 0:
            average = await _async_text(first_badge)
    except Exception:
        pass

    by_source: Dict[str, str] = {}
    try:
        anchors = bias_root.locator(f"a[id^='{REVIEW_ANCHOR_ID_PREFIX}']")
        n = await anchors.count()
        for i in range(n):
            a = anchors.nth(i)
            anchor_id = await _async_attr(a, "id")
            source = REVIEW_ID_TO_SOURCE.get(anchor_id.lower()) or await _async_text(a)
            if not source:
                continue
            rating = ""
            try:
                badge = a.locator("xpath=../div[contains(@class, 'rounded-')]").first
                if (await badge.count()) > 0:
                    rating = await _async_text(badge)
            except Exception:
                pass
            if rating:
                by_source[source] = rating
    except Exception as e:
        notes.append(f"bias_by_source_parse_error: {type(e).__name__}")

    if not average and not by_source:
        notes.append("bias_block_present_but_empty")

    return {"average": average, "by_source": by_source}, notes


async def _extract_factuality(page) -> tuple[Dict[str, Any], list[str]]:
    notes: list[str] = []
    card = await _find_card_by_heading(page, "Factuality")
    if card is None:
        notes.append("factuality_card_missing")
        return {"average": "", "by_source": {}}, notes

    average = ""
    by_source: Dict[str, str] = {}

    try:
        first_badge = card.locator("div.rounded-\\[4px\\]").first
        if (await first_badge.count()) > 0:
            average = await _async_text(first_badge)
    except Exception:
        pass

    try:
        anchors = card.locator(f"a[id^='{REVIEW_ANCHOR_ID_PREFIX}']")
        n = await anchors.count()
        for i in range(n):
            a = anchors.nth(i)
            anchor_id = await _async_attr(a, "id")
            source = REVIEW_ID_TO_SOURCE.get(anchor_id.lower()) or await _async_text(a)
            if not source:
                continue
            rating = ""
            try:
                badge = a.locator("xpath=../div[contains(@class, 'rounded-')]").first
                if (await badge.count()) > 0:
                    rating = await _async_text(badge)
            except Exception:
                pass
            if rating:
                by_source[source] = rating
    except Exception:
        pass

    if not average and not by_source:
        notes.append("factuality_card_present_but_empty")

    return {"average": average, "by_source": by_source}, notes


async def _extract_ownership(page) -> tuple[str, list[str]]:
    notes: list[str] = []
    card = await _find_card_by_heading(page, "Ownership")
    if card is None:
        notes.append("ownership_card_missing")
        return "", notes

    ownership = ""
    try:
        badge = card.locator("div.rounded-\\[4px\\][class*='bg-mediaopoly-']").first
        if (await badge.count()) > 0:
            ownership = await _async_text(badge)
        else:
            fallback = card.locator("div.rounded-\\[4px\\]").first
            if (await fallback.count()) > 0:
                ownership = await _async_text(fallback)
    except Exception:
        pass

    if not ownership:
        notes.append("ownership_card_present_but_empty")

    return ownership, notes


# --- Main entry point ------------------------------------------------------


async def parse(page, url: str = "", http_status: Optional[int] = None) -> Record:
    """Extract a Record from a Playwright Page that has been navigated to
    a ground.news/interest/<slug> page.

    Async to match the scraper's async Playwright context. Tests that use
    the sync API should call `asyncio.run(parse(page, url, http_status))`.
    """
    notes: list[str] = []

    outlet, n = await _extract_outlet(page)
    notes.extend(n)

    mb, n = await _extract_bias_block(page)
    notes.extend(n)

    fact, n = await _extract_factuality(page)
    notes.extend(n)

    ownership, n = await _extract_ownership(page)
    notes.extend(n)

    rec = Record(
        outlet=outlet,
        url=url,
        media_bias=mb,
        factuality=fact,
        ownership=ownership,
        http_status=http_status,
        partial=not outlet,
        parse_notes=notes,
    )
    return rec
