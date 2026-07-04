import argparse
import json
import time
from collections import defaultdict

from user_search_apis import (
    FACTUALITY_DEFAULT,
    _collect_rss_items_from_urls,
    _dedupe_source_profiles,
    _normalize_factuality,
    _normalize_source_language,
    _select_source_profiles,
)

SUPPORTED_LANGUAGES = [
    "english",
    "spanish",
    "french",
    "german",
    "dutch",
    "portuguese",
    "ukrainian",
    "russian",
    "romanian",
    "italian",
    "turkish",
]


def _assess_source(profile, language):
    urls = profile.get("urls", []) or []
    if not urls:
        return {
            "name": profile.get("name", "unknown"),
            "factuality": profile.get("factuality", "unknown"),
            "urls": [],
            "status": "non_rss",
            "raw_items": 0,
            "errors": [],
            "circuit_skips": [],
        }

    runtime_stats = {"source_errors": [], "circuit_skips": [], "source_raw_counts": {}}
    items = _collect_rss_items_from_urls(
        urls,
        source_name=profile.get("name", "unknown"),
        source_language=language,
        source_factuality=profile.get("factuality", "unknown"),
        stats_bucket=runtime_stats,
    )

    if items and runtime_stats.get("source_errors"):
        status = "degraded"
    elif items:
        status = "healthy"
    elif runtime_stats.get("source_errors"):
        status = "down"
    elif runtime_stats.get("circuit_skips"):
        status = "degraded"
    else:
        status = "empty"

    return {
        "name": profile.get("name", "unknown"),
        "factuality": profile.get("factuality", "unknown"),
        "urls": profile.get("urls", []),
        "status": status,
        "raw_items": len(items),
        "errors": runtime_stats.get("source_errors", []),
        "circuit_skips": runtime_stats.get("circuit_skips", []),
    }


def run_health_check(languages, factuality):
    started_at = time.time()
    report = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "factuality": factuality,
        "languages": {},
        "summary": {},
    }

    aggregate_status = defaultdict(int)
    total_sources = 0

    for language in languages:
        normalized_language = _normalize_source_language(language)
        normalized_factuality = _normalize_factuality(factuality)

        profiles = _dedupe_source_profiles(
            _select_source_profiles(normalized_language, normalized_factuality)
        )

        source_results = [_assess_source(profile, normalized_language) for profile in profiles]

        language_summary = {
            "source_count": len(source_results),
            "healthy": sum(1 for item in source_results if item["status"] == "healthy"),
            "degraded": sum(1 for item in source_results if item["status"] == "degraded"),
            "down": sum(1 for item in source_results if item["status"] == "down"),
            "empty": sum(1 for item in source_results if item["status"] == "empty"),
            "non_rss": sum(1 for item in source_results if item["status"] == "non_rss"),
        }

        report["languages"][normalized_language] = {
            "summary": language_summary,
            "sources": source_results,
        }

        total_sources += len(source_results)
        aggregate_status["healthy"] += language_summary["healthy"]
        aggregate_status["degraded"] += language_summary["degraded"]
        aggregate_status["down"] += language_summary["down"]
        aggregate_status["empty"] += language_summary["empty"]
        aggregate_status["non_rss"] += language_summary["non_rss"]

    report["summary"] = {
        "total_sources": total_sources,
        "healthy": aggregate_status["healthy"],
        "degraded": aggregate_status["degraded"],
        "down": aggregate_status["down"],
        "empty": aggregate_status["empty"],
        "non_rss": aggregate_status["non_rss"],
        "healthy_ratio": (
            float(aggregate_status["healthy"]) / float(total_sources) if total_sources else 0.0
        ),
        "runtime_seconds": round(time.time() - started_at, 2),
    }
    return report


def main():
    parser = argparse.ArgumentParser(description="Run NewsNerd source health checks.")
    parser.add_argument(
        "--languages",
        nargs="*",
        default=SUPPORTED_LANGUAGES,
        help="Source languages to check (default: all supported languages).",
    )
    parser.add_argument(
        "--factuality",
        default=FACTUALITY_DEFAULT,
        help="Factuality tier to test (default: high_or_very_high).",
    )
    parser.add_argument(
        "--out",
        default="source_health_report.json",
        help="Output JSON file path.",
    )
    args = parser.parse_args()

    report = run_health_check(args.languages, args.factuality)

    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)

    summary = report["summary"]
    print(
        "Health check complete | "
        f"sources={summary['total_sources']} "
        f"healthy={summary['healthy']} "
        f"down={summary['down']} "
        f"degraded={summary['degraded']} "
        f"empty={summary['empty']} "
        f"non_rss={summary['non_rss']} "
        f"healthy_ratio={summary['healthy_ratio']:.2f} "
        f"runtime={summary['runtime_seconds']}s"
    )
    print(f"Report written to: {args.out}")


if __name__ == "__main__":
    main()
