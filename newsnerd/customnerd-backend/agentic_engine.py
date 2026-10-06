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
        extra = [x for x in extra if x.get("source") != "Wikipedia"]  # reference pages belong to window 2
        extra = extra_sources.focused_filter(extra, question, min_hits=2)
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


def _drop_bad_citations(text, n):
    import re
    return re.sub(r"\s?\[(\d+)\]", lambda m: m.group(0) if 1 <= int(m.group(1)) <= n else "", text)


def _remove_quotes(text, quotes):
    for q in quotes:
        text = text.replace('"' + q + '"', q)
    return text


def finalize(answer, articles, question, max_rounds=2):
    """Critic loop on the finished answer. Only safe, deterministic repairs are applied (drop dangling [n], unquote
    unverified quotes). Other issues are reported, not rewritten (LLM repair is not built). Returns (answer, report). Never raises."""
    report = dict(used=False)
    try:
        if not enabled():
            return answer, report
        import answer_critic, re
        r = news_intent.route(question)
        r["profile"] = dict(r["profile"])
        trace = []
        for rd in range(1, max_rounds + 1):
            issues = answer_critic.check(answer, articles, r["profile"])
            trace.append(dict(round=rd, issues=[i["code"] + ":" + i["detail"][:40] for i in issues]))
            codes = {i["code"] for i in issues}
            if not (codes & {"dangling_citation", "unverified_quote"}):
                break
            if "dangling_citation" in codes:
                answer = _drop_bad_citations(answer, len(articles))
            if "unverified_quote" in codes:
                answer = _remove_quotes(answer, [i["detail"] for i in issues if i["code"] == "unverified_quote"])
        report = dict(used=True, category=r["category"], mode=r["mode"], trace=trace)
        return answer, report
    except Exception as e:
        report["error"] = type(e).__name__
        return answer, report
