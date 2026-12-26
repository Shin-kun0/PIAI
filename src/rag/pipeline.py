"""End-to-end Prompt Improver (PIAI) RAG pipeline."""

from __future__ import annotations

import logging
import re
from typing import Any, Callable

from src.prompts import config_a, config_b
from src.rag.evidence import build_evidence_pack
from src.retrieval.retrieve import retrieve as default_retrieve
from src.safety.validator import parse_improved_prompt, validate_output
from src.sources.github_client import (
    fetch_repo_context as default_fetch_repo_context,
    parse_github_repo,
)
from src.sources.sqlite_store import query_patterns as default_query_patterns
from src.types import Chunk, ImprovedPrompt, PatternRecord, RepoContext

logger = logging.getLogger(__name__)

_TR_HINT_RE = re.compile(r"[çğıöşüÇĞİÖŞÜ]")
_CODING_KEYWORDS = {
    "code", "python", "function", "class", "api", "bug", "test", "pytest", "sql",
    "refactor", "endpoint", "git", "repo", "kod", "fonksiyon", "hata", "testleri",
}
_ANALYSIS_KEYWORDS = {
    "analyze", "analysis", "compare", "evaluate", "summarize", "report",
    "analiz", "karşılaştır", "değerlendir", "özetle",
}


def filter_technique_records(records: list[PatternRecord]) -> list[PatternRecord]:
    """Exclude 'act as X' persona rows (lib-P*) from SQLite patterns; keep technique rows only."""
    filtered: list[PatternRecord] = []
    for rec in records:
        rec_id = str(rec.id or "").strip()
        if rec_id.lower().startswith("lib-p"):
            continue
        template_lower = str(rec.template or "").strip().lower()
        if template_lower.startswith("act as "):
            continue
        filtered.append(rec)
    return filtered


def route_language(request: str, lang: str | None) -> str:
    """Normalize or infer language ('en' or 'tr')."""
    cleaned = (lang or "").strip().lower()
    if cleaned in ("en", "tr"):
        return cleaned
    if _TR_HINT_RE.search(request or ""):
        return "tr"
    return "en"


def route_task_type(request: str) -> str:
    """Classify the user request into a task_type for pattern lookup."""
    tokens = set(re.findall(r"[a-zçğıöşü]+", (request or "").lower()))
    if tokens & _CODING_KEYWORDS:
        return "coding"
    if tokens & _ANALYSIS_KEYWORDS:
        return "analysis"
    return "general"


def parse_repo_url(repo_url: str | None) -> tuple[str, str] | None:
    """Extract (owner, repo) from a GitHub URL or 'owner/repo' string."""
    return parse_github_repo(repo_url)


_THINK_BLOCK_RE = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)


def strip_thinking_trace(text: str) -> str:
    """Remove any <think>...</think> reasoning blocks so they never reach validation or output."""
    if not text:
        return ""
    return _THINK_BLOCK_RE.sub("", text).strip()


def _call_llm_ollama(
    messages: list[dict[str, str]],
    model: str,
    *,
    thinking: bool = False,
) -> str:
    """Call Ollama native /api/chat with explicit ``think`` flag.

    Returns ONLY ``message.content`` (never ``message.thinking``) and strips any
    inline ``<think>...</think>`` tags so reasoning text stays out of the final
    output and validator.
    """
    import json
    import os
    import urllib.request

    try:
        from src.llm.client import load_llm_config, resolve_model_name  # lazy import

        cfg = load_llm_config()
        base = cfg.base_url.rstrip("/")
        timeout = cfg.timeout
        resolved_model = resolve_model_name(model)
    except ImportError:
        base = (os.getenv("LLM_BASE_URL") or "http://localhost:11434").rstrip("/")
        timeout = 60.0
        _map = {"base": "qwen3.5:4b", "tuned": "piai-tuned"}
        resolved_model = _map.get((model or "base").strip().lower(), (model or "qwen3.5:4b").strip())

    if base.endswith("/v1"):
        base = base[:-3]
    url = f"{base}/api/chat"

    payload = json.dumps(
        {
            "model": resolved_model,
            "messages": messages,
            "stream": False,
            "think": bool(thinking),
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    content = str((data.get("message") or {}).get("content") or "")
    return strip_thinking_trace(content)


def improve_prompt(
    request: str,
    lang: str,
    uploads: list[str] | None = None,
    repo_url: str | None = None,
    model: str = "base",
    *,
    thinking: bool = False,
    github_repo: str | None = None,
    prompt_config: str = "b",
    k: int = 5,
    retrieve_fn: Callable[..., list[Chunk]] | None = None,
    query_patterns_fn: Callable[[str, str], list[PatternRecord]] | None = None,
    fetch_repo_fn: Callable[[str, str], RepoContext] | None = None,
    llm_callable: Callable[..., str] | None = None,
) -> ImprovedPrompt:
    """Run the end-to-end Prompt Improver pipeline.

    Steps:
    1. Language & task-type routing.
    2. Retrieve chunks, query SQLite patterns, and optionally fetch GitHub repo context.
    3. Build EvidencePack with stable D#/DB#/API1 IDs and planted-instruction warnings.
    4. Select Prompt Config A or B and call the LLM with ``thinking`` passed to Ollama's ``think`` flag.
    5. Strip any reasoning trace, then validate output (7 headers in order, cited IDs exist, language match).
    6. On validation failure, retry once with a repair instruction; if still invalid,
       return the output with a clear note in ``limitations``.
    """
    effective_lang = route_language(request, lang)
    task_type = route_task_type(request)
    session_id = uploads[0] if uploads else None

    _retrieve = retrieve_fn or default_retrieve
    _query_patterns = query_patterns_fn or default_query_patterns
    _fetch_repo = fetch_repo_fn or default_fetch_repo_context

    def _invoke_llm(msgs: list[dict[str, str]]) -> str:
        if llm_callable is not None:
            import inspect

            sig = inspect.signature(llm_callable)
            if "thinking" in sig.parameters:
                raw = llm_callable(msgs, model, thinking=thinking)
            else:
                raw = llm_callable(msgs, model)
            return strip_thinking_trace(str(raw))
        return _call_llm_ollama(msgs, model, thinking=thinking)

    chunks = _retrieve(request, k, effective_lang, session_id=session_id)
    records = filter_technique_records(_query_patterns(task_type, effective_lang))

    repo_context: RepoContext | None = None
    parsed_repo = parse_repo_url(github_repo or repo_url)
    if parsed_repo is not None:
        owner, repo = parsed_repo
        repo_context = _fetch_repo(owner, repo)

    evidence_pack = build_evidence_pack(chunks, records, repo_context)

    cfg_key = (prompt_config or "b").strip().lower()
    if cfg_key == "a":
        messages = config_a.build_messages(request, effective_lang, evidence_pack)
    else:
        messages = config_b.build_messages(request, effective_lang, evidence_pack)

    raw_output = _invoke_llm(messages)
    allowed_ids = set(evidence_pack.ids())
    reasons = validate_output(raw_output, effective_lang, allowed_ids=allowed_ids)

    limitations: list[str] = []
    if reasons:
        logger.warning("Output validation failed (%s); retrying once with repair instruction.", "; ".join(reasons))
        repair_instruction = (
            "Your previous response failed validation for these reasons:\n- "
            + "\n- ".join(reasons)
            + "\n\nPlease rewrite the response fixing ALL issues. Include all 7 required markdown headers "
            "in exact order, cite ONLY valid evidence IDs from "
            f"{sorted(allowed_ids) if allowed_ids else '[]'}, and write in '{effective_lang}'."
        )
        repair_messages = list(messages) + [
            {"role": "assistant", "content": raw_output},
            {"role": "user", "content": repair_instruction},
        ]
        raw_output = _invoke_llm(repair_messages)
        reasons_after_retry = validate_output(raw_output, effective_lang, allowed_ids=allowed_ids)
        if reasons_after_retry:
            limitations.append(
                f"Output validation still reported issues after repair retry: {'; '.join(reasons_after_retry)}"
            )

    result = parse_improved_prompt(raw_output, evidence_pack, limitations=limitations)
    result.warnings = list(result.limitations)
    return result
