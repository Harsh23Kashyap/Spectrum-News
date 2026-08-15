"""End-to-end test for the Ground News integration.

Verifies that the groundnews_v2 trust data flows from the JSONL dataset
all the way through newsnerd's article-processing pipeline.

This test does NOT require an OPENAI_API_KEY. The LLM calls are
monkeypatched to return canned data, so the test exercises:

    collect_articles  ->  organize_database_articles  ->  relevance_classifier  ->  print_referenced_articles

and verifies that the _groundnews field is preserved at each step.

Run:
  cd newsnerd/customnerd-backend
  ./nerd_engine_venv/bin/python test_groundnews_e2e.py
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND_DIR))
os.environ.setdefault("LLM", "OpenAI")
os.environ.setdefault("OPENAI_API_KEY", "")


def stub_llms():
    """Replace the LLM adapter functions with canned data."""
    import openai_executions
    import gemini_executions
    import helper_functions

    def fake_retryable_openai_call(*, messages, temperature=0.3, top_p=1.0, response_format=None):
        user_msg = (messages[1].get("content") or "") if len(messages) > 1 else ""
        low = user_msg.lower()
        if "extractor" in low or "abstract" in low or "title" in low:
            return json.dumps({
                "title": "Stub article title from LLM extractor",
                "authors": "Stub Author",
                "abstract": "Stubbed abstract from the LLM extractor for testing the groundnews integration.",
                "journal": "Stub Journal",
                "id": "stub-pmid-001",
                "doi": "10.0000/stub",
                "url": "https://example.com/stub",
                "date": "2026-01-01",
            })
        if "classify" in low or "study" in low and "review" in low:
            return "study"
        if "summary" in low and "tailored" in low:
            return "Stub user-tailored summary (3-5 sentences)."
        return "stub"

    def fake_retryable_gemini_call(*, prompt, temperature=0.3):
        return fake_retryable_openai_call(
            messages=[{"role": "system", "content": ""}, {"role": "user", "content": prompt}],
            temperature=temperature,
        )

    openai_executions._retryable_openai_call = fake_retryable_openai_call
    gemini_executions._retryable_gemini_call = fake_retryable_gemini_call

    # Also patch on helper_functions — that's the actual call site
    # (helper_functions.py does `from openai_executions import _retryable_openai_call`
    # at module load, so the local binding must be replaced).
    helper_functions._retryable_openai_call = fake_retryable_openai_call
    helper_functions._retryable_gemini_call = fake_retryable_gemini_call

    def stub_openai_per_task(name):
        return lambda *a, **kw: ("stub",) * 0 or "stub"

    helpers_patch = {
        "determine_question_validity_openai": lambda *a, **kw: "True",
        "query_generation_openai": lambda *a, **kw: ("stub query", "stub contention"),
        "get_article_type_openai": lambda *a, **kw: "study",
        "generate_content_from_pdf_openai": lambda *a, **kw: "Stub PDF content.",
        "section_match_openai": lambda *a, **kw: "",
        "generate_final_response_openai": lambda *a, **kw: "Stub final answer",
        "generate_code_from_content_openai": lambda *a, **kw: "# stub",
        "generate_prompt_from_content_openai": lambda *a, **kw: "stub",
    }
    for helper_name, fake in helpers_patch.items():
        if hasattr(openai_executions, helper_name):
            setattr(openai_executions, helper_name, fake)
        if hasattr(gemini_executions, helper_name.replace("_openai", "_gemini")):
            setattr(gemini_executions, helper_name.replace("_openai", "_gemini"), fake)
        # Patch on helper_functions too — it's the actual call site
        if hasattr(helper_functions, helper_name):
            setattr(helper_functions, helper_name, fake)

    # Force re-init the openai client
    openai_executions.client = type("FakeClient", (), {})()


def main():
    stub_llms()

    from groundnews_loader import dataset_stats, get_outlet_trust
    import helper_functions
    from user_search_apis import collect_articles

    # ---- STEP 1: dataset loads correctly ----
    print("=" * 70)
    print("STEP 1: groundnews_loader")
    print("=" * 70)
    stats = dataset_stats()
    print(json.dumps(stats, indent=2))
    assert stats["total_outlets"] > 0, "dataset should load at least some outlets"
    print()
    print("Sample lookups (proves normalization works):")
    for name in ["Reuters", "BBC News", "CNN", "Le Parisien", "Anadolu Ajansı",
                 "News from The Washington Post", "Wapo (will miss — substring fails)",
                 "Unknown Outlet"]:
        trust = get_outlet_trust(name)
        if trust:
            print(f"  {name!r:50} -> bias={trust['bias']!r:12} fact={trust['factuality']!r:10} owner={(trust.get('ownership') or '-')[:30]!r}")
        else:
            print(f"  {name!r:50} -> None")
    print()

    # ---- STEP 2: collect_articles attaches _groundnews ----
    print("=" * 70)
    print("STEP 2: collect_articles() — Spanish RSS, real fetch")
    print("=" * 70)
    t0 = time.time()
    raw_articles = collect_articles(
        ["gobierno españa política"],
        article_counter=4,
        source_language="spanish",
        factuality="high_or_very_high",
    )
    print(f"Got {len(raw_articles)} raw articles in {time.time()-t0:.1f}s")
    print()
    print(f"{'#':3} {'source':30} {'groundnews?':12} {'title':40}")
    print("-" * 90)
    for i, a in enumerate(raw_articles):
        gn = a.get("_groundnews") or {}
        title = (a.get("title") or "")[:40]
        print(f"{i:3} {(a.get('source') or '-')[:30]:30} {'YES' if gn else 'no':12} {title}")
    print()
    raw_with_gn = [a for a in raw_articles if a.get("_groundnews")]
    print(f"Articles with _groundnews: {len(raw_with_gn)}/{len(raw_articles)}")
    assert len(raw_with_gn) == len(raw_articles), "every article should get _groundnews in this fixture"
    print("✓ Step 2 PASS — _groundnews is attached by collect_articles")
    print()

    # ---- STEP 3: organize_database_articles preserves _groundnews ----
    print("=" * 70)
    print("STEP 3: organize_database_articles() — LLM-stubbed, preserves _groundnews")
    print("=" * 70)
    organized = []
    for art in raw_articles:
        # Debug: confirm the input article has _groundnews before organize
        assert art.get("_groundnews"), f"input article from collect_articles should have _groundnews: {art}"
        t0 = time.time()
        org = helper_functions.organize_database_articles(art, user_query="gobierno españa")
        elapsed = time.time() - t0
        organized.append(org)
        gn = org.get("_groundnews")
        print(f"  source={(org.get('source') or '-')[:25]:25} | _groundnews={'YES' if gn else 'NO':3} | bias={gn.get('bias') if gn else '-':10} | time={elapsed:.2f}s")
    print()
    org_with_gn = [a for a in organized if a.get("_groundnews")]
    print(f"Organized articles with _groundnews: {len(org_with_gn)}/{len(organized)}")
    assert len(org_with_gn) == len(organized), "organize must preserve _groundnews"
    print("✓ Step 3 PASS — _groundnews survives organize_database_articles")
    print()

    # ---- STEP 4: relevance_classifier preserves _groundnews ----
    print("=" * 70)
    print("STEP 4: relevance_classifier() — preserves _groundnews")
    print("=" * 70)
    relevant, irrelevant = helper_functions.concurrent_relevance_classification(
        organized, user_query="gobierno españa"
    )
    print(f"  relevant: {len(relevant)}, irrelevant: {len(irrelevant)}")
    rel_with_gn = [a for a in relevant if a.get("_groundnews")]
    print(f"  relevant articles with _groundnews: {len(rel_with_gn)}/{len(relevant)}")
    if relevant:
        assert len(rel_with_gn) == len(relevant), "relevance must preserve _groundnews"
        print("✓ Step 4 PASS — _groundnews survives relevance classification")
    else:
        print("(no relevant articles; relevance classification skipped)")
    print()

    # ---- STEP 5: simulate the final citations list as it would appear in SSE payload ----
    print("=" * 70)
    print("STEP 5: final citations shape (what the frontend would render)")
    print("=" * 70)
    citations = []
    for a in relevant or organized:
        citations.append({
            "title": a.get("title"),
            "url": a.get("url"),
            "source": a.get("source"),
            "source_language": a.get("source_language"),
            "source_factuality": a.get("source_factuality"),
            "publishedAt": a.get("publishedAt"),
            "_groundnews": a.get("_groundnews"),
        })
    print(f"Total citations: {len(citations)}")
    for i, c in enumerate(citations[:5]):
        gn = c.get("_groundnews") or {}
        print(f"  [{i+1}] {c.get('source','-'):25} | title={(c.get('title') or '-')[:40]:40}")
        if gn:
            print(f"      groundnews: bias={gn.get('bias')!r} | factuality={gn.get('factuality')!r} | ownership={gn.get('ownership')!r}")
    print()

    # ---- STEP 6: print_referenced_articles — the actual function main.py calls ----
    # This proves the field flows all the way through to the citations list
    # that gets returned to the frontend via the SSE stream.
    print("=" * 70)
    print("STEP 6: print_referenced_articles() — the function main.py actually calls")
    print("=" * 70)

    # Build a fake final_output that references each article by title so the
    # function will match them through the references block.
    final_output_articles = relevant or organized
    ref_lines = []
    for i, a in enumerate(final_output_articles, 1):
        title = a.get("title") or a.get("title_original") or f"Article {i}"
        ref_lines.append(f"[{i}] {title}. eldiario.es. 2026.")
    fake_final_output = (
        "Some intro paragraph about the topic.\n\n"
        "References:\n"
        + "\n".join(ref_lines)
        + "\n\n**Disclaimer:** Stub disclaimer."
    )

    final_citations = helper_functions.print_referenced_articles(
        final_output=fake_final_output,
        json_data=final_output_articles,
    )
    print(f"Total final citations from print_referenced_articles: {len(final_citations)}")
    fc_with_gn = [c for c in final_citations if c.get("_groundnews")]
    print(f"Final citations with _groundnews: {len(fc_with_gn)}/{len(final_citations)}")
    assert len(fc_with_gn) == len(final_citations), (
        "print_referenced_articles must propagate _groundnews to frontend payload"
    )
    for i, c in enumerate(final_citations[:5]):
        gn = c.get("_groundnews") or {}
        print(f"  [{i+1}] {c.get('source','-'):25} | title={(c.get('title') or '-')[:40]:40}")
        if gn:
            print(f"      _groundnews dict in citation: bias={gn.get('bias')!r} | "
                  f"factuality={gn.get('factuality')!r} | ownership={gn.get('ownership')!r}")
            assert isinstance(gn, dict), f"_groundnews must be a dict, got {type(gn)}"
            assert gn.get("bias"), f"bias should be present in _groundnews for {c.get('source')}"
    print("✓ Step 6 PASS — print_referenced_articles propagates _groundnews to the frontend payload")
    print()

    print("=" * 70)
    print("E2E TEST: PASS — _groundnews flows from JSONL → collect_articles →")
    print("                organize → relevance → print_referenced_articles → frontend")
    print("=" * 70)
    return 0


if __name__ == "__main__":
    sys.exit(main())
