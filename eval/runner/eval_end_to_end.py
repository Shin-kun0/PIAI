"""End-to-end evaluation runner comparing Config A vs Config B and base vs tuned models.

Reads held-out cases (CSV or JSONL), runs each (prompt_config, model) combination,
and records header compliance, citation validity, unknown-handling, and latency
(mean & p95 ms) to ``eval/results/`` as CSV and Markdown.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import statistics
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.safety.validator import CITED_ID_RE
from src.types import ImprovedPrompt

DEFAULT_CASES_PATH = REPO_ROOT / "eval" / "cases" / "eval_cases.csv"
DEFAULT_RESULTS_DIR = REPO_ROOT / "eval" / "results"


@dataclass(frozen=True)
class E2EConfig:
    """Single end-to-end evaluation matrix cell."""

    name: str
    prompt_config: str
    model_key: str
    model_name: str


def _load_env_models() -> tuple[str, str]:
    """Resolve base and tuned model names from .env / environment with safe defaults."""
    env_path = REPO_ROOT / ".env"
    if env_path.is_file():
        for raw_line in env_path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))

    base_model = os.environ.get("LLM_BASE_MODEL") or os.environ.get("LLM_MODEL") or "base"
    tuned_model = os.environ.get("LLM_TUNED_MODEL") or "tuned"
    return base_model.strip(), tuned_model.strip()


def build_e2e_configs() -> list[E2EConfig]:
    """Build the 2x2 evaluation matrix: (Config A, Config B) x (base, tuned)."""
    base_model, tuned_model = _load_env_models()
    return [
        E2EConfig(name="config_a / base", prompt_config="a", model_key="base", model_name=base_model),
        E2EConfig(name="config_b / base", prompt_config="b", model_key="base", model_name=base_model),
        E2EConfig(name="config_a / tuned", prompt_config="a", model_key="tuned", model_name=tuned_model),
        E2EConfig(name="config_b / tuned", prompt_config="b", model_key="tuned", model_name=tuned_model),
    ]


def load_heldout_cases(path: Path) -> list[dict[str, Any]]:
    """Load held-out cases from JSONL or CSV."""
    cases: list[dict[str, Any]] = []
    if not path.is_file():
        return cases

    if path.suffix.lower() == ".jsonl":
        with path.open("r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                rec = json.loads(line)
                cases.append(
                    {
                        "id": str(rec.get("id") or rec.get("scenario_id") or ""),
                        "request": str(rec.get("request") or rec.get("input") or ""),
                        "lang": str(rec.get("lang") or "en").strip().lower(),
                        "answerable": str(rec.get("answerable", "true")).strip().lower() != "false",
                    }
                )
        return cases

    with path.open("r", encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            cases.append(
                {
                    "id": (row.get("id") or "").strip(),
                    "request": (row.get("input") or row.get("request") or "").strip(),
                    "lang": (row.get("lang") or "en").strip().lower(),
                    "answerable": (row.get("answerable") or "true").strip().lower() != "false",
                }
            )
    return cases


def _percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = (len(ordered) - 1) * (p / 100.0)
    lo, hi = math.floor(idx), math.ceil(idx)
    if lo == hi:
        return float(ordered[int(idx)])
    return ordered[lo] * (hi - idx) + ordered[hi] * (idx - lo)


def score_improved_prompt(result: ImprovedPrompt, answerable: bool) -> dict[str, bool]:
    """Compute header compliance, citation validity, and unknown-handling flags."""
    header_ok = bool(
        result.role
        and result.context
        and result.task
        and result.constraints
        and result.output_format
        and result.acceptance_criteria
        and result.assumptions
    )

    combined = "\n".join(
        [result.role, result.context, result.task, result.output_format]
        + list(result.constraints)
        + list(result.acceptance_criteria)
        + list(result.assumptions)
    )
    cited = set(CITED_ID_RE.findall(combined))
    allowed = set(result.evidence.keys())
    citation_ok = cited.issubset(allowed)

    # For unanswerable/unknown cases, check that gaps/limitations are explicitly noted
    unknown_ok = True
    if not answerable:
        unknown_ok = bool(result.assumptions or result.limitations)

    return {
        "header_ok": header_ok,
        "citation_ok": citation_ok,
        "unknown_ok": unknown_ok,
    }


def evaluate_e2e_config(
    cfg: E2EConfig,
    cases: list[dict[str, Any]],
    improve_fn: Callable[..., ImprovedPrompt],
) -> dict[str, Any]:
    """Evaluate one (prompt_config, model) configuration across all cases."""
    header_hits = 0
    citation_hits = 0
    unknown_total = 0
    unknown_hits = 0
    latencies_ms: list[float] = []

    for case in cases:
        t0 = time.perf_counter()
        result = improve_fn(
            request=case["request"],
            lang=case["lang"],
            model=cfg.model_name,
            prompt_config=cfg.prompt_config,
        )
        latencies_ms.append((time.perf_counter() - t0) * 1000.0)

        scores = score_improved_prompt(result, answerable=case["answerable"])
        header_hits += int(scores["header_ok"])
        citation_hits += int(scores["citation_ok"])
        if not case["answerable"]:
            unknown_total += 1
            unknown_hits += int(scores["unknown_ok"])

    n = len(cases)
    return {
        "config": cfg.name,
        "prompt_config": cfg.prompt_config,
        "model": cfg.model_name,
        "cases": n,
        "header_compliance": round(header_hits / n, 4) if n else 0.0,
        "citation_validity": round(citation_hits / n, 4) if n else 0.0,
        "unknown_handling": round(unknown_hits / unknown_total, 4) if unknown_total else 1.0,
        "mean_latency_ms": round(statistics.mean(latencies_ms), 2) if latencies_ms else 0.0,
        "p95_latency_ms": round(_percentile(latencies_ms, 95.0), 2) if latencies_ms else 0.0,
    }


def write_results(rows: list[dict[str, Any]], results_dir: Path) -> tuple[Path, Path]:
    """Write end-to-end evaluation results as CSV and Markdown."""
    results_dir.mkdir(parents=True, exist_ok=True)
    csv_path = results_dir / "end_to_end_eval.csv"
    md_path = results_dir / "end_to_end_eval.md"

    columns = [
        "config",
        "prompt_config",
        "model",
        "cases",
        "header_compliance",
        "citation_validity",
        "unknown_handling",
        "mean_latency_ms",
        "p95_latency_ms",
    ]
    with csv_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)

    md_lines = [
        "# End-to-End Evaluation Results",
        "",
        "| Config | Prompt | Model | Cases | Header % | Citation % | Unknown % | Mean ms | P95 ms |",
        "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for r in rows:
        md_lines.append(
            f"| {r['config']} | {r['prompt_config']} | {r['model']} | {r['cases']} "
            f"| {r['header_compliance']:.4f} | {r['citation_validity']:.4f} | {r['unknown_handling']:.4f} "
            f"| {r['mean_latency_ms']:.2f} | {r['p95_latency_ms']:.2f} |"
        )
    md_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    return csv_path, md_path


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Evaluate PIAI end-to-end pipeline.")
    parser.add_argument("--cases", type=Path, default=DEFAULT_CASES_PATH, help="Held-out cases CSV/JSONL")
    parser.add_argument("--results-dir", type=Path, default=DEFAULT_RESULTS_DIR, help="Output directory")
    parser.add_argument("--dry-run", action="store_true", help="Print planned configs without calling LLMs.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    configs = build_e2e_configs()
    cases = load_heldout_cases(args.cases)

    if args.dry_run:
        print(f"Planned end-to-end configurations ({len(configs)} total):")
        for idx, cfg in enumerate(configs, start=1):
            print(f"  {idx}. {cfg.name:<20s} (prompt_config={cfg.prompt_config}, model={cfg.model_name})")
        print(f"\nCases file: {args.cases} ({len(cases)} cases)")
        return 0

    from src.rag.pipeline import improve_prompt  # lazy import

    rows = [evaluate_e2e_config(cfg, cases, improve_fn=improve_prompt) for cfg in configs]
    csv_path, md_path = write_results(rows, args.results_dir)
    print(f"Wrote {csv_path} and {md_path} ({len(rows)} configs).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
