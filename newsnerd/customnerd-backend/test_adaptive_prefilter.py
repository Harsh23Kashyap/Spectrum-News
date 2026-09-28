"""Regression tests for the adaptive pre-translation prefilter in main.py.

Bug: for short/ambiguous queries the prefilter hardcoded a score threshold of
1 (ignoring the plan / PRETRANSLATION_PREFILTER_MIN_SCORE override) and, when
too few articles passed, fell back to the ENTIRE pool - so weak one-term
matches and even zero-overlap articles reached the organizer and surfaced as
off-topic citations (e.g. "colombia earthquake latest news").

Run:  python test_adaptive_prefilter.py
Deps: fastapi, sse-starlette, scikit-learn, json5, pydantic, python-dotenv,
      python-multipart (same as main.py). helper_functions and sse_events are
      stubbed here because the prefilter functions do not use them.
"""
import os
import sys
import types

# --- stub heavy / uncommitted modules that main.py imports at load time ---
_hf = types.ModuleType("helper_functions")
_hf.__all__ = []
sys.modules["helper_functions"] = _hf

_sse = types.ModuleType("sse_events")
_sse.make_source_discovered = lambda article: {"type": "source_discovered"}
sys.modules["sse_events"] = _sse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import main  # noqa: E402

PASS = []


def check(name, condition, detail=""):
    status = "PASS" if condition else "FAIL"
    PASS.append(condition)
    print(f"[{status}] {name}" + (f" - {detail}" if detail and not condition else ""))


def art(aid, title, desc, date="2026-09-10T10:00:00Z"):
    return {"id": aid, "title_original": title, "description_original": desc,
            "publishedAt": date}


def pool_with(strong, weak, zero):
    pool = [
        art(f"strong-{i}", f"Colombia earthquake rescue effort {i}",
            "A powerful earthquake struck Colombia overnight.")
        for i in range(strong)
    ]
    pool += [
        art(f"weak-{i}", f"Digest {i}",
            f"Colombia coffee exports hit record highs ({i}).")
        for i in range(weak)
    ]
    pool += [
        art(f"zero-{i}", f"Bulletin {i}",
            f"Local council approves new cycling lanes ({i}).")
        for i in range(zero)
    ]
    return pool


QUERY = "colombia earthquake latest news"

# 1) Plan: short/ambiguous queries must require more than a single weak hit.
plan = main._build_adaptive_retrieval_plan(QUERY, 1)
check("short/ambiguous plan sets min_prefilter_score=2",
      plan["short_or_ambiguous"] is True and plan["min_prefilter_score"] == 2)

# 2) Weak one-term and zero-match articles are dropped when strong ones exist.
kept, stats = main._fast_prefilter_articles(pool_with(6, 5, 5), QUERY, plan)
ids = [a["id"] for a in kept]
check("strong matches all kept", sum(i.startswith("strong") for i in ids) == 6)
check("weak one-term off-topic articles dropped",
      sum(i.startswith("weak") for i in ids) == 0, str(ids))
check("zero-overlap articles dropped",
      sum(i.startswith("zero") for i in ids) == 0, str(ids))
check("no recall fallback when threshold is met",
      stats["recall_fallback_used"] is False)

# 3) The short branch honours the operator override.
os.environ["PRETRANSLATION_PREFILTER_MIN_SCORE"] = "3"
try:
    plan3 = main._build_adaptive_retrieval_plan(QUERY, 1)
    kept3, _ = main._fast_prefilter_articles(pool_with(6, 5, 5), QUERY, plan3)
    ids3 = [a["id"] for a in kept3]
    check("PRETRANSLATION_PREFILTER_MIN_SCORE=3 respected in short branch",
          sum(i.startswith("weak") for i in ids3) == 0
          and sum(i.startswith("zero") for i in ids3) == 0)
finally:
    os.environ.pop("PRETRANSLATION_PREFILTER_MIN_SCORE", None)

# 4) Recall fallback: when NOTHING meets the threshold, weak one-term matches
#    are kept (weak evidence beats none) but zero-overlap articles are not.
kept4, stats4 = main._fast_prefilter_articles(pool_with(0, 4, 3), QUERY, plan)
ids4 = [a["id"] for a in kept4]
check("fallback keeps weak matches when no strong match exists",
      sum(i.startswith("weak") for i in ids4) == 4)
check("fallback still drops zero-overlap articles",
      sum(i.startswith("zero") for i in ids4) == 0)
check("fallback flagged in stats", stats4["recall_fallback_used"] is True)

# 5) Total vocabulary mismatch contributes no evidence. Returning the raw pool
#    here would reintroduce the zero-overlap relevance defect.
kept5, stats5 = main._fast_prefilter_articles(pool_with(0, 0, 4), QUERY, plan)
check("total mismatch does not readmit zero-overlap articles",
      kept5 == [] and stats5["recall_fallback_used"] is False)

# 6) Non-short queries: threshold behaviour unchanged, and the recall top-up
#    no longer readmits zero-overlap articles.
LONG = "what are the economic implications of rising interest rates in europe"
plan6 = main._build_adaptive_retrieval_plan(LONG, 1)
check("long query is not short/ambiguous", plan6["short_or_ambiguous"] is False)
long_pool = [
    art("fit-0", "Europe interest rates rise again",
        "The ECB raised interest rates across Europe amid inflation."),
    art("fit-1", "Rate decision looms",
        "Interest rates in Europe are expected to climb, economists say."),
    art("zero-0", "Sports roundup", "A weekend of football across the continent."),
    art("zero-1", "Tech digest", "New gadgets announced at a trade show."),
]
kept6, _ = main._fast_prefilter_articles(long_pool, LONG, plan6)
ids6 = [a["id"] for a in kept6]
check("long query keeps on-topic articles",
      "fit-0" in ids6 and "fit-1" in ids6, str(ids6))
check("long query does not readmit zero-overlap articles",
      sum(i.startswith("zero") for i in ids6) == 0, str(ids6))

# 7) Gate disabled: prefilter skips cleanly.
kept7, stats7 = main._fast_prefilter_articles(
    pool_with(2, 2, 2), QUERY, {"pretranslation_gate_enabled": False})
check("disabled gate passes pool through untouched",
      len(kept7) == 6 and stats7.get("skipped") is True)

# 8) Empty pool stays empty.
kept8, stats8 = main._fast_prefilter_articles([], QUERY, plan)
check("empty pool handled", kept8 == [] and stats8["input_count"] == 0)

print()
if all(PASS):
    print(f"ALL {len(PASS)} CHECKS PASSED")
    sys.exit(0)
print(f"{PASS.count(False)}/{len(PASS)} CHECKS FAILED")
sys.exit(1)
