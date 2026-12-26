"""Teacher dataset generator using local Ollama (/api/chat) and real corpus/DB evidence.

- Uses Ollama's native ``/api/chat`` endpoint ONLY (supports ``options.num_ctx=8192``,
  ``options.seed``, and ``think=False``). No Gemini API key required.
- Builds evidence from the real corpus PDF/indexes and real SQLite DB on Drive
  (never stubs) and prints the sources used for each example.
- Uses the exact same system prompt and evidence-pack format as ``src/rag/pipeline.py``
  (``src.rag.evidence.build_evidence_pack`` + ``src.prompts.config_b.build_messages``).
- Fails any example whose ``done_reason == "length"``, logs ``prompt_eval_count``,
  and flags prompts near the 8192 context limit.
- Checks output word count for "keep it short" scenarios.
- Saves every example to disk immediately (flush + fsync) and resumes cleanly on restart.
- Refuses to process any ``split == "heldout"`` row.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sqlite3
import statistics
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from build_evidence import build_real_evidence_pack, query_real_db_patterns, retrieve_real_chunks
from schema import RUN_STATS_COLUMNS, DatasetRecord
from src.prompts import config_b
from validate import DEFAULT_MAX_SHORT_WORDS, is_short_request, validate_teacher_output

DEFAULT_SCENARIOS_PATH = SCRIPT_DIR / "trial_scenarios.csv"
DEFAULT_OUTPUT_PATH = SCRIPT_DIR / "trial_output.jsonl"
DEFAULT_FAILURES_PATH = SCRIPT_DIR / "failures.jsonl"
DEFAULT_STATS_PATH = SCRIPT_DIR / "run_stats.csv"

DEFAULT_OLLAMA_URL = "http://127.0.0.1:11434"
DEFAULT_MODEL_TAG = "qwen3.5:9b"
DEFAULT_TEMPERATURE = 0.3
DEFAULT_NUM_CTX = 8192
CTX_WARN_RATIO = 0.85


# ---------------------------------------------------------------------------
# Ollama /api/chat call (native endpoint ONLY — sets num_ctx=8192 & think=False)
# ---------------------------------------------------------------------------

def call_ollama_chat(
    *,
    ollama_url: str,
    model_tag: str,
    messages: list[dict[str, str]],
    seed: int,
    temperature: float = DEFAULT_TEMPERATURE,
    num_ctx: int = DEFAULT_NUM_CTX,
    max_retries: int = 2,
    timeout_s: float = 180.0,
) -> dict[str, Any]:
    """Call Ollama native POST /api/chat for a single example.

    Returns a dict with: text, error, seconds, prompt_eval_count, done_reason,
    retry_count, http_status.
    """
    url = ollama_url.rstrip("/") + "/api/chat"
    payload = {
        "model": model_tag,
        "messages": messages,
        "stream": False,
        "think": False,
        "options": {
            "num_ctx": int(num_ctx),
            "seed": int(seed),
            "temperature": float(temperature),
        },
    }
    body_bytes = json.dumps(payload).encode("utf-8")
    headers = {"Content-Type": "application/json"}

    last_error = "unknown_error"
    for attempt in range(max_retries + 1):
        start = time.perf_counter()
        try:
            req = urllib.request.Request(url, data=body_bytes, headers=headers, method="POST")
            with urllib.request.urlopen(req, timeout=timeout_s) as resp:
                http_status = resp.status
                raw = resp.read().decode("utf-8")
                seconds = round(time.perf_counter() - start, 3)
                data = json.loads(raw)

                text = str((data.get("message") or {}).get("content") or "")
                done_reason = str(data.get("done_reason") or "")
                prompt_eval_count = int(data.get("prompt_eval_count") or 0)

                return {
                    "text": text,
                    "error": None,
                    "seconds": seconds,
                    "prompt_eval_count": prompt_eval_count,
                    "done_reason": done_reason,
                    "retry_count": attempt,
                    "http_status": http_status,
                }
        except urllib.error.HTTPError as exc:
            seconds = round(time.perf_counter() - start, 3)
            last_error = f"http_error_{exc.code}"
            if exc.code in (429, 500, 502, 503, 504) and attempt < max_retries:
                time.sleep(1.5 * (attempt + 1))
                continue
            return {
                "text": None,
                "error": last_error,
                "seconds": seconds,
                "prompt_eval_count": 0,
                "done_reason": "",
                "retry_count": attempt,
                "http_status": exc.code,
            }
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            seconds = round(time.perf_counter() - start, 3)
            last_error = f"network_error_{type(exc).__name__}"
            if attempt < max_retries:
                time.sleep(1.5 * (attempt + 1))
                continue
            return {
                "text": None,
                "error": last_error,
                "seconds": seconds,
                "prompt_eval_count": 0,
                "done_reason": "",
                "retry_count": attempt,
                "http_status": type(exc).__name__,
            }

    return {
        "text": None,
        "error": last_error,
        "seconds": 0.0,
        "prompt_eval_count": 0,
        "done_reason": "",
        "retry_count": max_retries,
        "http_status": "",
    }


# ---------------------------------------------------------------------------
# Immediate persistence (flush + fsync) & resume helpers
# ---------------------------------------------------------------------------

def append_run_stat(stats_path: Path, row: dict[str, Any]) -> None:
    """Append a single per-example stat row and fsync immediately."""
    stats_path.parent.mkdir(parents=True, exist_ok=True)
    write_header = not stats_path.exists() or stats_path.stat().st_size == 0
    with stats_path.open("a", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(RUN_STATS_COLUMNS))
        if write_header:
            writer.writeheader()
        writer.writerow({col: row.get(col, "") for col in RUN_STATS_COLUMNS})
        fh.flush()
        os.fsync(fh.fileno())


def append_jsonl(path: Path, record: dict[str, Any]) -> None:
    """Append a single JSONL record and fsync immediately."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")
        fh.flush()
        os.fsync(fh.fileno())


def load_completed_scenario_ids(output_path: Path) -> set[str]:
    """Read already-saved scenario_ids from output JSONL to support resume."""
    completed: set[str] = set()
    if not output_path.is_file():
        return completed
    for line in output_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
            sid = rec.get("scenario_id")
            if sid:
                completed.add(str(sid))
        except json.JSONDecodeError:
            continue
    return completed


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run Prompt Improver Ollama teacher pipeline.")
    parser.add_argument("--input", type=Path, default=DEFAULT_SCENARIOS_PATH, help="Scenarios CSV path.")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT_PATH, help="Valid output JSONL path.")
    parser.add_argument("--failures", type=Path, default=DEFAULT_FAILURES_PATH, help="Failures JSONL path.")
    parser.add_argument("--stats", type=Path, default=DEFAULT_STATS_PATH, help="Run stats CSV path.")
    parser.add_argument("--model", type=str, default=DEFAULT_MODEL_TAG, help="Ollama model tag (default: qwen3.5:9b).")
    parser.add_argument("--ollama-url", type=str, default=DEFAULT_OLLAMA_URL, help="Ollama base URL.")
    parser.add_argument("--seed", type=int, default=42, help="Deterministic RNG seed.")
    parser.add_argument("--num-ctx", type=int, default=DEFAULT_NUM_CTX, help="Ollama num_ctx (default: 8192).")
    parser.add_argument("--max-short-words", type=int, default=DEFAULT_MAX_SHORT_WORDS, help="Max words for short requests.")
    parser.add_argument("--limit", type=int, default=10, help="Max number of new scenarios to process.")
    parser.add_argument("--max-retries", type=int, default=2, help="Max retries on transient errors.")
    parser.add_argument(
        "--eval-references",
        action="store_true",
        help=(
            "Explicitly generate reference answers for split=heldout rows ONLY, writing to a "
            "separate eval file (default: eval/cases/heldout_references.jsonl) that training never reads."
        ),
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)

    if not args.input.is_file():
        print(f"ERROR: scenarios CSV not found: {args.input}", file=sys.stderr)
        return 1

    with args.input.open("r", encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))

    heldout_rows = [r for r in rows if (r.get("split") or "").strip().lower() == "heldout"]
    if args.eval_references:
        if not heldout_rows:
            print("ERROR: --eval-references passed, but no split=heldout rows found.", file=sys.stderr)
            return 1
        if args.output == DEFAULT_OUTPUT_PATH:
            args.output = REPO_ROOT / "eval" / "cases" / "heldout_references.jsonl"
        if args.failures == DEFAULT_FAILURES_PATH:
            args.failures = REPO_ROOT / "eval" / "results" / "heldout_ref_failures.jsonl"
        if args.stats == DEFAULT_STATS_PATH:
            args.stats = REPO_ROOT / "eval" / "results" / "heldout_ref_stats.csv"
        resolved_out = str(args.output.resolve()).replace("\\", "/")
        if "/finetune/dataset/ready/" in resolved_out or "/finetune/dataset/raw/" in resolved_out:
            print(
                f"REFUSED: --eval-references output ({args.output}) must never point into training directories.",
                file=sys.stderr,
            )
            return 2
        rows = heldout_rows
    elif heldout_rows:
        ids = ", ".join(r.get("scenario_id", "unknown") for r in heldout_rows)
        print(
            f"REFUSED: split=heldout rows detected ({ids}). "
            "Held-out evaluation rows must never be sent to the teacher without --eval-references.",
            file=sys.stderr,
        )
        return 2

    completed_ids = load_completed_scenario_ids(args.output)
    pending_rows = [
        r for r in rows if (r.get("scenario_id") or "").strip() not in completed_ids
    ]
    if args.limit is not None and args.limit >= 0:
        pending_rows = pending_rows[: args.limit]

    if not pending_rows:
        print("Nothing new to process (all matching scenarios already saved).")
        return 0

    ctx_warn_threshold = int(args.num_ctx * CTX_WARN_RATIO)
    seconds_list: list[float] = []
    successes = 0
    failures = 0

    for row in pending_rows:
        scenario_id = row["scenario_id"].strip()
        split = row["split"].strip()
        lang = row["lang"].strip().lower()
        task_type = row["task_type"].strip()
        seed_request = row["seed_request"].strip()
        short_flag = is_short_request(seed_request)

        evidence_pack = build_real_evidence_pack(row, repo_root=REPO_ROOT)
        messages = config_b.build_messages(seed_request, lang, evidence_pack)

        sources_summary = ", ".join(
            f"[{eid}] {item.label}" for eid, item in evidence_pack.items.items()
        )
        print(f"\n[{scenario_id}] ({lang} | {row.get('evidence_mode', 'full')}) Sources: {sources_summary}")

        def _evaluate_response(res_dict: dict[str, Any]) -> tuple[list[str], int, bool]:
            t_text = res_dict["text"] or ""
            wc = len(t_text.split()) if t_text else 0
            p_eval = int(res_dict["prompt_eval_count"])
            near = p_eval >= ctx_warn_threshold
            d_reason = str(res_dict["done_reason"])
            errs: list[str] = []
            if res_dict["error"] is not None or not t_text:
                errs.append(res_dict["error"] or "empty_output")
            else:
                errs.extend(
                    validate_teacher_output(
                        t_text,
                        lang,
                        allowed_ids=set(evidence_pack.ids()),
                        seed_request=seed_request,
                        done_reason=d_reason,
                        max_short_words=args.max_short_words,
                    )
                )
            return errs, wc, near

        used_seed = args.seed
        validation_retries = 0
        res = call_ollama_chat(
            ollama_url=args.ollama_url,
            model_tag=args.model,
            messages=messages,
            seed=used_seed,
            num_ctx=args.num_ctx,
            max_retries=args.max_retries,
        )
        reasons, word_count, near_ctx = _evaluate_response(res)

        # On validation failure, retry once with a new seed
        if reasons:
            validation_retries = 1
            used_seed = args.seed + 1
            print(f"  Attempt 1 failed ({'; '.join(reasons)}); retrying once with seed={used_seed}...")
            res = call_ollama_chat(
                ollama_url=args.ollama_url,
                model_tag=args.model,
                messages=messages,
                seed=used_seed,
                num_ctx=args.num_ctx,
                max_retries=args.max_retries,
            )
            reasons, word_count, near_ctx = _evaluate_response(res)

        seconds = float(res["seconds"])
        seconds_list.append(seconds)
        prompt_eval_count = int(res["prompt_eval_count"])
        done_reason = str(res["done_reason"])
        text = res["text"] or ""

        if near_ctx:
            print(
                f"  WARNING: prompt_eval_count={prompt_eval_count} is near num_ctx={args.num_ctx}!"
            )

        validation_result = "PASS" if not reasons else "; ".join(reasons)

        append_run_stat(
            args.stats,
            {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "scenario_id": scenario_id,
                "model_tag": args.model,
                "seed": used_seed,
                "seconds": seconds,
                "prompt_eval_count": prompt_eval_count,
                "near_ctx_limit": near_ctx,
                "done_reason": done_reason,
                "word_count": word_count,
                "is_short_request": short_flag,
                "validation_result": validation_result,
                "retry_count": int(res["retry_count"]) + validation_retries,
                "http_status": res["http_status"],
            },
        )

        if reasons:
            failures += 1
            append_jsonl(
                args.failures,
                {
                    "scenario_id": scenario_id,
                    "split": split,
                    "lang": lang,
                    "task_type": task_type,
                    "model_tag": args.model,
                    "seed": args.seed,
                    "done_reason": done_reason,
                    "word_count": word_count,
                    "reasons": reasons,
                },
            )
            short_note = f" | words={word_count}" if short_flag else ""
            print(f"  FAIL ({validation_result}) | {seconds:.2f}s | prompt_eval={prompt_eval_count}{short_note}")
            continue

        record = DatasetRecord(
            id=f"ex_{scenario_id}",
            scenario_id=scenario_id,
            split=split,
            lang=lang,
            task_type=task_type,
            evidence_pack=[
                {"id": eid, "source": item.label, "text": item.content}
                for eid, item in evidence_pack.items.items()
            ],
            request=seed_request,
            target=text.strip(),
            model_tag=args.model,
            seed=args.seed,
            word_count=word_count,
        )
        append_jsonl(args.output, record.to_dict())
        successes += 1
        short_note = f" | SHORT words={word_count}" if short_flag else f" | words={word_count}"
        print(f"  PASS | {seconds:.2f}s | prompt_eval={prompt_eval_count}{short_note}")

    avg_s = statistics.mean(seconds_list) if seconds_list else 0.0
    print("\n--- Run Summary ---")
    print(f"Model:              {args.model} (seed={args.seed}, num_ctx={args.num_ctx})")
    print(f"Pass:               {successes}")
    print(f"Fail:               {failures}")
    print(f"Avg seconds/ex:     {avg_s:.2f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
