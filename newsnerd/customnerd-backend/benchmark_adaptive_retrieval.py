import argparse
import json
import os
import time
import uuid
import logging
from statistics import mean

from main import safe_process_detailed_combined_logic, normalize_source_languages


logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("openai").setLevel(logging.WARNING)


def _configure_mode_env(mode):
    mode_key = str(mode or "").strip().lower()
    if mode_key == "legacy":
        os.environ["NEWSNERD_ADAPTIVE_OPTIMIZATION"] = "0"
        os.environ["ENABLE_PRETRANSLATION_FILTER"] = "0"
        return
    if mode_key == "adaptive_no_gate":
        os.environ["NEWSNERD_ADAPTIVE_OPTIMIZATION"] = "1"
        os.environ["ENABLE_PRETRANSLATION_FILTER"] = "0"
        return
    if mode_key in {"adaptive", "adaptive_with_gate"}:
        os.environ["NEWSNERD_ADAPTIVE_OPTIMIZATION"] = "1"
        os.environ["ENABLE_PRETRANSLATION_FILTER"] = "1"
        return
    raise ValueError(f"Unsupported benchmark mode: {mode}")


def run_once(mode, query, source_languages, factuality, recency_days):
    _configure_mode_env(mode)
    unique_id = f"bench-{mode}-{uuid.uuid4()}"
    start = time.perf_counter()
    result = safe_process_detailed_combined_logic(
        input_text=query,
        search_db=True,
        search_id=False,
        id_list=[],
        search_doc=False,
        source_languages=source_languages,
        factuality=factuality,
        presentation_language="default",
        recency_days=recency_days,
        readership_min_daily=50000,
        readership_max_daily=20000000,
        file_metadata_list=[],
        unique_id=unique_id,
    )
    wall_seconds = round(max(0.0, time.perf_counter() - start), 3)

    timing = (result or {}).get("timing_metrics", {}) or {}
    adaptive = timing.get("adaptive_retrieval", {}) or {}
    stages = timing.get("stages_seconds", {}) or {}
    pipeline_counts = timing.get("pipeline_counts", {}) or {}
    translation_estimates = timing.get("translation_estimates", {}) or {}

    citations = (result or {}).get("citations_obj", []) or []
    if citations == ["Not Found"]:
        citations = []

    return {
        "mode": mode,
        "query": query,
        "wall_seconds": wall_seconds,
        "total_runtime_seconds": float(timing.get("total_seconds") or 0.0),
        "collect_articles_multilanguage": float(stages.get("collect_articles_multilanguage") or 0.0),
        "database_retrieval_total": float(stages.get("database_retrieval_total") or 0.0),
        "prefilter_articles": float(stages.get("prefilter_articles") or 0.0),
        "translation_total": float(stages.get("translation_total") or 0.0),
        "organize_database_articles": float(stages.get("organize_database_articles") or 0.0),
        "organize_parse": float(stages.get("organize_parse") or 0.0),
        "organize_clean": float(stages.get("organize_clean") or 0.0),
        "organize_summarize": float(stages.get("organize_summarize") or 0.0),
        "organize_merge_dedup": float(stages.get("organize_merge_dedup") or 0.0),
        "generate_final_response": float(stages.get("generate_final_response") or 0.0),
        "article_collect_cap_per_language": adaptive.get("collect_per_language"),
        "organize_input_count": adaptive.get("organize_input_count"),
        "prefilter_stats": adaptive.get("prefilter", {}),
        "retrieved_count": int(pipeline_counts.get("retrieved_count", 0) or 0),
        "kept_after_prefilter_count": int(pipeline_counts.get("kept_after_prefilter_count", 0) or 0),
        "dropped_after_prefilter_count": int(pipeline_counts.get("dropped_after_prefilter_count", 0) or 0),
        "translated_count": int(pipeline_counts.get("translated_count", 0) or 0),
        "summarized_count": int(pipeline_counts.get("summarized_count", 0) or 0),
        "saved_translation_seconds_est": float(translation_estimates.get("estimated_saved_translation_seconds", 0.0) or 0.0),
        "saved_translation_calls_est": int(translation_estimates.get("estimated_saved_translation_calls", 0) or 0),
        "citation_count": len(citations),
        "answer_chars": len(str((result or {}).get("end_output") or "")),
    }


def summarize(results):
    by_mode = {"legacy": [], "adaptive": []}
    for row in results:
        by_mode.setdefault(row["mode"], []).append(row)

    summary = {}
    for mode, rows in by_mode.items():
        if not rows:
            continue
        summary[mode] = {
            "runs": len(rows),
            "avg_total_runtime_seconds": round(mean([r["total_runtime_seconds"] for r in rows]), 3),
            "avg_wall_seconds": round(mean([r["wall_seconds"] for r in rows]), 3),
            "avg_translation_total_seconds": round(mean([r["translation_total"] for r in rows]), 3),
            "avg_organize_database_articles": round(mean([r["organize_database_articles"] for r in rows]), 3),
            "avg_generate_final_response": round(mean([r["generate_final_response"] for r in rows]), 3),
            "avg_retrieved_count": round(mean([r["retrieved_count"] for r in rows]), 2),
            "avg_kept_after_prefilter_count": round(mean([r["kept_after_prefilter_count"] for r in rows]), 2),
            "avg_translated_count": round(mean([r["translated_count"] for r in rows]), 2),
            "avg_saved_translation_seconds_est": round(mean([r["saved_translation_seconds_est"] for r in rows]), 3),
            "avg_citation_count": round(mean([r["citation_count"] for r in rows]), 2),
            "avg_answer_chars": round(mean([r["answer_chars"] for r in rows]), 1),
        }

    if "legacy" in summary and "adaptive" in summary:
        legacy = summary["legacy"]
        adaptive = summary["adaptive"]
        baseline = max(legacy["avg_total_runtime_seconds"], 0.001)
        speedup_pct = ((legacy["avg_total_runtime_seconds"] - adaptive["avg_total_runtime_seconds"]) / baseline) * 100.0
        summary["comparison"] = {
            "runtime_speedup_percent": round(speedup_pct, 2),
            "legacy_avg_total_seconds": legacy["avg_total_runtime_seconds"],
            "adaptive_avg_total_seconds": adaptive["avg_total_runtime_seconds"],
        }
    if "adaptive_no_gate" in summary and "adaptive_with_gate" in summary:
        off = summary["adaptive_no_gate"]
        on = summary["adaptive_with_gate"]
        baseline = max(off["avg_total_runtime_seconds"], 0.001)
        speedup_pct = ((off["avg_total_runtime_seconds"] - on["avg_total_runtime_seconds"]) / baseline) * 100.0
        baseline_translation = max(off.get("avg_translation_total_seconds", 0.001), 0.001)
        translation_reduction_pct = (
            (off.get("avg_translation_total_seconds", 0.0) - on.get("avg_translation_total_seconds", 0.0))
            / baseline_translation
        ) * 100.0
        summary["comparison_adaptive_gate"] = {
            "runtime_speedup_percent": round(speedup_pct, 2),
            "translation_reduction_percent": round(translation_reduction_pct, 2),
            "adaptive_no_gate_avg_total_seconds": off["avg_total_runtime_seconds"],
            "adaptive_with_gate_avg_total_seconds": on["avg_total_runtime_seconds"],
            "adaptive_no_gate_avg_translation_seconds": off.get("avg_translation_total_seconds", 0.0),
            "adaptive_with_gate_avg_translation_seconds": on.get("avg_translation_total_seconds", 0.0),
        }

    return summary


def main():
    parser = argparse.ArgumentParser(description="Benchmark legacy vs adaptive NewsNerd retrieval pipeline.")
    parser.add_argument("--queries", nargs="+", required=True, help="One or more queries.")
    parser.add_argument("--source-languages", default="english,spanish", help="Comma-separated languages.")
    parser.add_argument("--factuality", default="high_or_very_high", help="Factuality tier.")
    parser.add_argument("--recency-days", type=int, default=7, help="Recency window in days.")
    parser.add_argument("--output", default="benchmark_adaptive_retrieval_results.json", help="Output JSON path.")
    parser.add_argument(
        "--modes",
        default="legacy,adaptive",
        help="Comma-separated modes: legacy, adaptive, adaptive_no_gate, adaptive_with_gate",
    )
    args = parser.parse_args()

    source_languages = normalize_source_languages(args.source_languages)
    mode_list = [m.strip() for m in str(args.modes or "").split(",") if m.strip()]
    if not mode_list:
        mode_list = ["legacy", "adaptive"]
    all_rows = []

    for query in args.queries:
        for mode in mode_list:
            print(f"Running {mode} mode for query: {query}")
            row = run_once(mode, query, source_languages, args.factuality, args.recency_days)
            all_rows.append(row)
            print(
                f"  total={row['total_runtime_seconds']}s | collect_cap/lang={row['article_collect_cap_per_language']} "
                f"| organize_input={row['organize_input_count']} | translated={row['translated_count']} "
                f"| citations={row['citation_count']}"
            )

    report = {
        "generated_at_epoch": time.time(),
        "source_languages": source_languages,
        "factuality": args.factuality,
        "recency_days": args.recency_days,
        "results": all_rows,
        "summary": summarize(all_rows),
    }

    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    print("\nSummary:")
    print(json.dumps(report["summary"], indent=2))
    print(f"\nSaved report: {args.output}")


if __name__ == "__main__":
    main()
