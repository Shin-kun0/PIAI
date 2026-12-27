"""Prepare PIAI SFT splits for Qwen3.5-4B / Unsloth fine-tuning.

Reads raw JSONL splits from ``finetune/dataset/raw/``, validates and converts
them into clean chat-format JSONL under ``finetune/dataset/ready/``, checks for
exact and near-duplicate leakage against val/test/eval_cases.csv, and reports
token-length statistics to help pick ``MAX_SEQ_LENGTH`` for Colab T4.
"""

from __future__ import annotations

import csv
import difflib
import json
import math
import re
from pathlib import Path
from typing import Any


REPO_ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = REPO_ROOT / "finetune" / "dataset" / "raw"
READY_DIR = REPO_ROOT / "finetune" / "dataset" / "ready"
EVAL_CASES_PATH = REPO_ROOT / "eval" / "cases" / "eval_cases.csv"

SPLITS: dict[str, tuple[str, str]] = {
    "train": ("sft_train.jsonl", "train.jsonl"),
    "val": ("sft_val.jsonl", "val.jsonl"),
    "test": ("sft_test.jsonl", "test.jsonl"),
}

EXPECTED_ROLES = ["system", "user", "assistant"]
JACCARD_THRESHOLD = 0.80
SEQ_RATIO_THRESHOLD = 0.85


def normalize_text(text: str) -> str:
    """Lowercase, strip punctuation, and collapse whitespace for matching."""
    text = text.lower().strip()
    text = re.sub(r"[^\w\s]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def token_set(text: str) -> set[str]:
    return set(normalize_text(text).split())


def jaccard_similarity(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def build_token_counter():
    """Return (count_fn, method_label) using tiktoken if available, else a BPE heuristic."""
    try:
        import tiktoken  # type: ignore

        enc = tiktoken.get_encoding("cl100k_base")

        def count_messages(messages: list[dict[str, str]]) -> int:
            # ~4 tokens overhead per message + 3 priming tokens for ChatML
            total = 3
            for m in messages:
                total += 4 + len(enc.encode(m["content"]))
            return total

        return count_messages, "tiktoken (cl100k_base + ChatML overhead)"
    except ImportError:
        pass

    def count_messages_heuristic(messages: list[dict[str, str]]) -> int:
        # Conservative BPE heuristic: ~3.5 chars/token (accounts for code/JSON/punctuation)
        # plus 6 tokens per message for <|im_start|>role\n...<|im_end|>\n
        total = 4
        for m in messages:
            chars = len(m["content"])
            words = len(m["content"].split())
            est = max(math.ceil(chars / 3.5), math.ceil(words * 1.35))
            total += 6 + est
        return total

    return count_messages_heuristic, "heuristic (max(chars/3.5, words*1.35) + ChatML overhead)"


def percentile(sorted_vals: list[int], p: float) -> float:
    if not sorted_vals:
        return 0.0
    k = (len(sorted_vals) - 1) * (p / 100.0)
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return float(sorted_vals[int(k)])
    return sorted_vals[f] * (c - k) + sorted_vals[c] * (k - f)


def load_and_convert_split(raw_path: Path, ready_path: Path) -> list[dict[str, Any]]:
    """Validate raw rows, write clean chat JSONL, and return metadata records."""
    records: list[dict[str, Any]] = []
    ready_path.parent.mkdir(parents=True, exist_ok=True)

    with raw_path.open("r", encoding="utf-8") as fin, ready_path.open(
        "w", encoding="utf-8", newline="\n"
    ) as fout:
        for line_num, raw_line in enumerate(fin, start=1):
            raw_line = raw_line.strip()
            if not raw_line:
                continue
            row = json.loads(raw_line)
            messages = row.get("messages")
            if not isinstance(messages, list):
                raise ValueError(f"{raw_path.name}:{line_num}: missing 'messages' list")

            roles = [m.get("role") for m in messages]
            if roles != EXPECTED_ROLES:
                raise ValueError(
                    f"{raw_path.name}:{line_num}: expected roles {EXPECTED_ROLES}, got {roles}"
                )

            clean_messages = []
            for m in messages:
                content = str(m.get("content", "")).strip()
                if not content:
                    raise ValueError(
                        f"{raw_path.name}:{line_num}: empty content for role '{m.get('role')}'"
                    )
                clean_messages.append({"role": m["role"], "content": content})

            fout.write(json.dumps({"messages": clean_messages}, ensure_ascii=False) + "\n")
            records.append(
                {
                    "id": row.get("id", f"row_{line_num}"),
                    "category": row.get("category", "unknown"),
                    "messages": clean_messages,
                    "user": clean_messages[1]["content"],
                    "assistant": clean_messages[2]["content"],
                    "user_norm": normalize_text(clean_messages[1]["content"]),
                    "assistant_norm": normalize_text(clean_messages[2]["content"]),
                    "user_tokens": token_set(clean_messages[1]["content"]),
                }
            )
    return records


def load_eval_cases(path: Path) -> list[dict[str, Any]]:
    cases: list[dict[str, Any]] = []
    if not path.exists():
        return cases
    with path.open("r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            inp = (row.get("input") or "").strip()
            cases.append(
                {
                    "id": row.get("id", ""),
                    "user": inp,
                    "user_norm": normalize_text(inp),
                    "user_tokens": token_set(inp),
                }
            )
    return cases


def check_leakage(
    train_records: list[dict[str, Any]],
    target_records: list[dict[str, Any]],
    target_name: str,
    check_assistant: bool = True,
) -> dict[str, Any]:
    """Check exact and near-duplicate overlap between train and a target split."""
    train_user_map: dict[str, list[str]] = {}
    train_asst_map: dict[str, list[str]] = {}
    for r in train_records:
        train_user_map.setdefault(r["user_norm"], []).append(r["id"])
        if check_assistant:
            train_asst_map.setdefault(r["assistant_norm"], []).append(r["id"])

    exact_user: list[tuple[str, list[str], str]] = []
    exact_asst: list[tuple[str, list[str]]] = []
    near_dups: list[tuple[str, str, float, float, str]] = []

    for tgt in target_records:
        if tgt["user_norm"] in train_user_map:
            exact_user.append((tgt["id"], train_user_map[tgt["user_norm"]], tgt["user"][:90]))
            continue

        if check_assistant and tgt.get("assistant_norm") in train_asst_map:
            exact_asst.append((tgt["id"], train_asst_map[tgt["assistant_norm"]]))

        # Near-duplicate check on user prompt
        best_match: tuple[str, float, float] | None = None
        for tr in train_records:
            jac = jaccard_similarity(tgt["user_tokens"], tr["user_tokens"])
            if jac >= 0.55:  # quick pre-filter before SequenceMatcher
                seq = difflib.SequenceMatcher(None, tgt["user_norm"], tr["user_norm"]).ratio()
                if jac >= JACCARD_THRESHOLD or seq >= SEQ_RATIO_THRESHOLD:
                    if best_match is None or max(jac, seq) > max(best_match[1], best_match[2]):
                        best_match = (tr["id"], jac, seq)
        if best_match is not None:
            near_dups.append(
                (tgt["id"], best_match[0], best_match[1], best_match[2], tgt["user"][:80])
            )

    return {
        "target": target_name,
        "exact_user": exact_user,
        "exact_assistant": exact_asst,
        "near_user": near_dups,
    }


def recommend_max_seq_length(max_tokens: int, p95_tokens: float) -> int:
    for candidate in (512, 1024, 2048, 4096):
        if max_tokens <= candidate:
            return candidate
    return 4096


def main() -> None:
    print("=" * 70)
    print("PIAI SFT Dataset Preparation (Qwen3.5-4B / Unsloth Chat JSONL)")
    print("=" * 70)

    loaded: dict[str, list[dict[str, Any]]] = {}
    for split_name, (raw_name, ready_name) in SPLITS.items():
        raw_path = RAW_DIR / raw_name
        ready_path = READY_DIR / ready_name
        records = load_and_convert_split(raw_path, ready_path)
        loaded[split_name] = records
        print(f"Converted {raw_path.relative_to(REPO_ROOT)} -> {ready_path.relative_to(REPO_ROOT)} ({len(records)} rows)")

    # Leakage checks
    print("\n--- Leakage Check (train vs val / test / eval_cases.csv) ---")
    eval_cases = load_eval_cases(EVAL_CASES_PATH)
    checks = [
        check_leakage(loaded["train"], loaded["val"], "val.jsonl", check_assistant=True),
        check_leakage(loaded["train"], loaded["test"], "test.jsonl", check_assistant=True),
        check_leakage(loaded["train"], eval_cases, "eval_cases.csv", check_assistant=False),
    ]
    for res in checks:
        print(
            f"  vs {res['target']:15s}: "
            f"exact_user={len(res['exact_user'])}, "
            f"exact_assistant={len(res['exact_assistant'])}, "
            f"near_user={len(res['near_user'])}"
        )
        for tid, tr_ids, snippet in res["exact_user"][:5]:
            print(f"    [EXACT USER] {tid} == {tr_ids}: {snippet!r}")
        for tid, tr_ids in res["exact_assistant"][:5]:
            print(f"    [EXACT ASST] {tid} == {tr_ids}")
        for tid, tr_id, jac, seq, snippet in res["near_user"][:5]:
            print(f"    [NEAR  USER] {tid} ~ {tr_id} (jaccard={jac:.2f}, seq={seq:.2f}): {snippet!r}")

    # Token-length statistics
    count_fn, method_label = build_token_counter()
    print(f"\n--- Token-Length Statistics ({method_label}) ---")
    all_lengths: list[int] = []
    for split_name in ("train", "val", "test"):
        lengths = sorted(count_fn(r["messages"]) for r in loaded[split_name])
        all_lengths.extend(lengths)
        print(
            f"  {split_name:5s} (n={len(lengths):3d}): "
            f"min={lengths[0]:4d} | median={percentile(lengths, 50):6.1f} | "
            f"p95={percentile(lengths, 95):6.1f} | max={lengths[-1]:4d}"
        )

    all_lengths.sort()
    overall_p95 = percentile(all_lengths, 95)
    overall_max = all_lengths[-1]
    rec_seq = recommend_max_seq_length(overall_max, overall_p95)
    print(
        f"  {'ALL':5s} (n={len(all_lengths):3d}): "
        f"min={all_lengths[0]:4d} | median={percentile(all_lengths, 50):6.1f} | "
        f"p95={overall_p95:6.1f} | max={overall_max:4d}"
    )
    print(f"\nRecommended MAX_SEQ_LENGTH for Colab T4: {rec_seq} (covers 100% of examples with headroom)")
    print("=" * 70)


if __name__ == "__main__":
    main()
