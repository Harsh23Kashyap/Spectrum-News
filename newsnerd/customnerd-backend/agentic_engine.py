"""Orchestrator for the agentic news engine. Off unless NEWSNERD_AGENTIC=1. Never raises: any failure returns the input unchanged.

Window 1 = current news (existing RSS/Google News articles + extra sources). Window 2 = reference documents (Wikipedia etc.), kept separate.
"""
import os
from collections import Counter

import news_intent, extra_sources, reference_sources


def enabled():
    return os.environ.get("NEWSNERD_AGENTIC", "").strip() == "1"


def outlet_cap(items, cap):
    """Keep at most `cap` items per outlet, preserving order."""
    seen, out = Counter(), []
    for a in items:
        k = str(a.get("source") or a.get("outlet") or a.get("domain") or "").lower()
        if seen[k] < cap:
            seen[k] += 1; out.append(a)
    return out


def augment(question, articles, llm=None, newsapi_key=None):
    """Return (articles, report). Adds on-topic extra-source articles (window 1) to the existing list, then caps per outlet."""
    report = dict(used=False)
    try:
        if not enabled():
            return articles, report
        r = news_intent.route(question, llm=llm)
        prof = r["profile"]
        extra, errs = extra_sources.fetch_all(question, prof["feeds"], days=prof["days"], newsapi_key=newsapi_key)
        extra = extra_sources.keyword_filter(extra, question, min_hits=2)
        have = {str(a.get("url", "")).split("?")[0].lower() for a in articles if isinstance(a, dict)}
        new = [dict(a, agentic_source=True) for a in extra if a.get("url", "").split("?")[0].lower() not in have]
        merged = outlet_cap(list(articles) + new, max(prof["diversity"] * 4, 6))
        report = dict(used=True, category=r["category"], mode=r["mode"], added=len(new), total=len(merged), errors=errs)
        return merged, report
    except Exception as e:
        report["error"] = type(e).__name__
        return articles, report


def reference_window(question):
    """Window 2: reference documents for historical context. Returns [] on any failure."""
    try:
        return reference_sources.fetch_reference(question)[0] if enabled() else []
    except Exception:
        return []
