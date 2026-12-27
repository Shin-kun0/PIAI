"""Retrieval evaluation runner for Prompt Improver (PIAI).

Reads ``eval/cases/eval_cases.csv``, evaluates each retrieval configuration
one change at a time (dense, hybrid, hybrid+rerank, hybrid+rerank+rewrite)
across both chunking strategies (fixed, semantic), and writes Precision@K,
Recall@K, MRR, mean latency, and p95 latency to ``eval/results/`` as CSV
and Markdown. Cases with no gold chunks are counted as "unknown" and reported
separately.
"""

from __future__ import annotations

import argparse
import csv
import math
import statistics
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

DEFAULT_CASES_PATH = REPO_ROOT / "eval" / "cases" / "eval_cases.csv"
DEFAULT_RESULTS_DIR = REPO_ROOT / "eval" / "results"
CHUNKING_STRATEGIES: tuple[str, ...] = ("fixed", "semantic")


@dataclass(frozen=True)
class EvalConfig:
    """Single retrieval ablation configuration."""

    name: str
    mode: str
    rerank: bool
    rewrite: bool
    chunking: str


def build_planned_configs(
    chunking_strategies: tuple[str, ...] = CHUNKING_STRATEGIES,
) -> list[EvalConfig]:
    """Build the ordered list of one-change-at-a-time retrieval configurations."""
    base_steps = [
        ("dense", "dense", False, False),
        ("hybrid", "hybrid", False, False),
        ("hybrid+rerank", "hybrid", True, False),
        ("hybrid+rerank+rewrite", "hybrid", True, True),
    ]
    configs: list[EvalConfig] = []
    for chunking in chunking_strategies:
        for label, mode, rerank, rewrite in base_steps:
            configs.append(
                EvalConfig(
                    name=f"{label} [{chunking}]",
                    mode=mode,
                    rerank=rerank,
                    rewrite=rewrite,
                    chunking=chunking,
                )
            )
    return configs


def parse_gold_chunks(row: dict[str, str]) -> set[str]:
    """Extract gold chunk IDs from an eval_cases.csv row.

    Returns an empty set when no gold chunk IDs are specified (marking the case
    as an "unknown" case for separate reporting).
    """
    raw = (row.get("gold_chunks") or row.get("gold_chunk_ids") or "").strip()
    if not raw:
        return set()
    return {item.strip() for item in raw.replace(";", ",").split(",") if item.strip()}


def load_eval_cases(cases_path: Path) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Load eval cases and partition into (scored_cases, unknown_cases)."""
    scored: list[dict[str, Any]] = []
    unknown: list[dict[str, Any]] = []

    with cases_path.open("r", encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            gold = parse_gold_chunks(row)
            entry = {
                "id": (row.get("id") or "").strip(),
                "query": (row.get("input") or row.get("query") or "").strip(),
                "lang": (row.get("lang") or "en").strip().lower(),
                "gold_chunks": gold,
            }
            if not gold:
                unknown.append(entry)
            else:
                scored.append(entry)

    return scored, unknown


def compute_metrics(retrieved_ids: list[str], gold_ids: set[str], k: int) -> tuple[float, float, float]:
    """Compute (Precision@K, Recall@K, MRR) for a single query."""
    top_k = retrieved_ids[:k]
    if not top_k or not gold_ids:
        return 0.0, 0.0, 0.0

    hits = sum(1 for cid in top_k if cid in gold_ids)
    precision = hits / len(top_k)
    recall = hits / len(gold_ids)

    mrr = 0.0
    for rank, cid in enumerate(top_k, start=1):
        if cid in gold_ids:
            mrr = 1.0 / rank
            break

    return precision, recall, mrr


def percentile(values: list[float], p: float) -> float:
    """Compute the p-th percentile (0..100) using linear interpolation."""
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = (len(ordered) - 1) * (p / 100.0)
    lo = math.floor(idx)
    hi = math.ceil(idx)
    if lo == hi:
        return float(ordered[int(idx)])
    return ordered[lo] * (hi - idx) + ordered[hi] * (idx - lo)


def evaluate_config(
    config: EvalConfig,
    scored_cases: list[dict[str, Any]],
    unknown_cases: list[dict[str, Any]],
    k: int,
    retrieve_fn: Callable[..., list[Any]],
) -> dict[str, Any]:
    """Evaluate a single EvalConfig across scored and unknown cases."""
    precisions: list[float] = []
    recalls: list[float] = []
    mrrs: list[float] = []
    latencies_ms: list[float] = []

    for case in scored_cases:
        t0 = time.perf_counter()
        chunks = retrieve_fn(
            query=case["query"],
            k=k,
            lang=case["lang"],
            mode=config.mode,
            rerank=config.rerank,
            rewrite=config.rewrite,
            chunking=config.chunking,
        )
        latencies_ms.append((time.perf_counter() - t0) * 1000.0)
        retrieved_ids = [str(ch.id) for ch in chunks]
        strategy_gold = {g for g in case["gold_chunks"] if f"-{config.chunking}-" in g}
        effective_gold = strategy_gold if strategy_gold else case["gold_chunks"]
        p, r, m = compute_metrics(retrieved_ids, effective_gold, k=k)
        precisions.append(p)
        recalls.append(r)
        mrrs.append(m)

    return {
        "config": config.name,
        "mode": config.mode,
        "rerank": config.rerank,
        "rewrite": config.rewrite,
        "chunking": config.chunking,
        "k": k,
        "scored_cases": len(scored_cases),
        "unknown_cases": len(unknown_cases),
        "precision_at_k": round(statistics.mean(precisions), 4) if precisions else 0.0,
        "recall_at_k": round(statistics.mean(recalls), 4) if recalls else 0.0,
        "mrr": round(statistics.mean(mrrs), 4) if mrrs else 0.0,
        "mean_latency_ms": round(statistics.mean(latencies_ms), 2) if latencies_ms else 0.0,
        "p95_latency_ms": round(percentile(latencies_ms, 95.0), 2) if latencies_ms else 0.0,
    }


def write_results(rows: list[dict[str, Any]], results_dir: Path, unknown_count: int) -> tuple[Path, Path]:
    """Write evaluation results table as CSV and Markdown."""
    results_dir.mkdir(parents=True, exist_ok=True)
    csv_path = results_dir / "retrieval_eval.csv"
    md_path = results_dir / "retrieval_eval.md"

    columns = [
        "config",
        "mode",
        "rerank",
        "rewrite",
        "chunking",
        "k",
        "scored_cases",
        "unknown_cases",
        "precision_at_k",
        "recall_at_k",
        "mrr",
        "mean_latency_ms",
        "p95_latency_ms",
    ]

    with csv_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)

    md_lines = [
        "# Retrieval Evaluation Results",
        "",
        f"- **Unknown cases (no gold chunks, reported separately):** {unknown_count}",
        "",
        "| Config | Mode | Rerank | Rewrite | Chunking | P@K | R@K | MRR | Mean ms | P95 ms |",
        "| --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for r in rows:
        md_lines.append(
            f"| {r['config']} | {r['mode']} | {r['rerank']} | {r['rewrite']} | {r['chunking']} "
            f"| {r['precision_at_k']:.4f} | {r['recall_at_k']:.4f} | {r['mrr']:.4f} "
            f"| {r['mean_latency_ms']:.2f} | {r['p95_latency_ms']:.2f} |"
        )
    md_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    return csv_path, md_path


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Evaluate PIAI retrieval configurations.")
    parser.add_argument("--cases", type=Path, default=DEFAULT_CASES_PATH, help="Path to eval_cases.csv")
    parser.add_argument("--results-dir", type=Path, default=DEFAULT_RESULTS_DIR, help="Directory for CSV/MD output")
    parser.add_argument("--k", type=int, default=5, help="Top-K cutoff for Precision@K and Recall@K")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print planned configurations and case counts without running models or writing files.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    configs = build_planned_configs()

    scored_cases: list[dict[str, Any]] = []
    unknown_cases: list[dict[str, Any]] = []
    if args.cases.is_file():
        scored_cases, unknown_cases = load_eval_cases(args.cases)

    if args.dry_run:
        print(f"Planned retrieval evaluation configurations ({len(configs)} total, K={args.k}):")
        for idx, cfg in enumerate(configs, start=1):
            print(
                f"  {idx}. {cfg.name:<32s} "
                f"(mode={cfg.mode}, rerank={cfg.rerank}, rewrite={cfg.rewrite}, chunking={cfg.chunking})"
            )
        print(
            f"\nCases file: {args.cases} "
            f"(scored={len(scored_cases)}, unknown={len(unknown_cases)})"
        )
        print(f"Output dir: {args.results_dir} (retrieval_eval.csv, retrieval_eval.md)")
        return 0

    from src.retrieval.retrieve import retrieve  # lazy import

    rows = [
        evaluate_config(cfg, scored_cases, unknown_cases, k=args.k, retrieve_fn=retrieve)
        for cfg in configs
    ]
    csv_path, md_path = write_results(rows, args.results_dir, unknown_count=len(unknown_cases))
    print(f"Wrote {csv_path} and {md_path} ({len(rows)} configs; unknown cases={len(unknown_cases)}).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
