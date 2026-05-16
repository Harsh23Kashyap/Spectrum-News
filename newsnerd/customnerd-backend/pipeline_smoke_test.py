import argparse
import json
import time

from user_search_apis import collect_articles

SMOKE_QUERIES = {
    "english": "starlink ukraine war latest",
    "spanish": "starlink ucrania guerra",
    "french": "starlink ukraine guerre",
    "german": "starlink ukraine krieg",
    "dutch": "starlink oekraine oorlog",
    "portuguese": "starlink ucrania guerra",
    "ukrainian": "старлінк україна війна",
    "russian": "старлинк украина война",
}


def run_smoke(languages, factuality, article_counter):
    started_at = time.time()
    results = []

    for language in languages:
        query = SMOKE_QUERIES.get(language, SMOKE_QUERIES["english"])
        try:
            articles, diagnostics = collect_articles(
                [query],
                article_counter=article_counter,
                source_language=language,
                factuality=factuality,
                include_diagnostics=True,
            )
            collector = diagnostics.get("collector", {})
            recall = diagnostics.get("recall", {})
            results.append(
                {
                    "language": language,
                    "query": query,
                    "raw_items_fetched": int(collector.get("raw_items_fetched", 0)),
                    "items_after_query_filter": int(collector.get("items_after_query_filter", 0)),
                    "items_after_output_cap": int(collector.get("items_after_output_cap", 0)),
                    "final_citations": int(diagnostics.get("final_citations", len(articles or []))),
                    "fallback_used": bool(recall.get("fallback_used", False)),
                    "fallback_count": int(recall.get("fallback_count", 0)),
                    "fallback_reason": str(recall.get("fallback_reason", "")),
                    "curated_match_count": int(recall.get("curated_match_count", 0)),
                    "curated_match_ratio": float(recall.get("curated_match_ratio", 0.0)),
                }
            )
        except Exception as exc:
            results.append(
                {
                    "language": language,
                    "query": query,
                    "error": str(exc),
                }
            )

    elapsed = round(time.time() - started_at, 2)
    return {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "factuality": factuality,
        "article_counter": article_counter,
        "runtime_seconds": elapsed,
        "results": results,
    }


def main():
    parser = argparse.ArgumentParser(description="Run NewsNerd multilingual pipeline smoke tests.")
    parser.add_argument(
        "--languages",
        nargs="*",
        default=list(SMOKE_QUERIES.keys()),
        help="Languages to test.",
    )
    parser.add_argument(
        "--factuality",
        default="high_or_very_high",
        help="Factuality tier.",
    )
    parser.add_argument(
        "--article-counter",
        type=int,
        default=15,
        help="Maximum articles per language.",
    )
    parser.add_argument(
        "--out",
        default="pipeline_smoke_report.json",
        help="Output JSON report path.",
    )
    args = parser.parse_args()

    report = run_smoke(args.languages, args.factuality, args.article_counter)
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)

    print(f"Smoke test complete in {report['runtime_seconds']}s")
    for row in report["results"]:
        if row.get("error"):
            print(f"- {row['language']}: ERROR {row['error']}")
            continue
        print(
            f"- {row['language']}: raw={row['raw_items_fetched']} "
            f"filtered={row['items_after_query_filter']} "
            f"final={row['final_citations']} "
            f"fallback={row['fallback_used']}({row['fallback_count']})"
        )
    print(f"Report written to: {args.out}")


if __name__ == "__main__":
    main()
