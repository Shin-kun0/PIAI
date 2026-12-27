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


DEFAULT_MIN_RERANK_SCORE = 0.15


def filter_relevant_chunks(
    chunks: list[Chunk],
    min_score: float = DEFAULT_MIN_RERANK_SCORE,
) -> list[Chunk]:
    """Drop retrieved chunks whose reranker relevance score is below ``min_score``."""
    return [ch for ch in chunks if float(getattr(ch, "score", 0.0) or 0.0) >= min_score]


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


def _append_optional_settings_to_system(
    system_prompt: str,
    *,
    personality: str | None = None,
    extra_constraints: str | None = None,
    reply_structure: str | None = None,
) -> str:
    """Append non-empty optional user settings to the system prompt.

    Empty/whitespace values leave ``system_prompt`` completely unchanged.
    Settings are explicitly subordinated to safety, untrusted-data, and evidence rules.
    """
    blocks: list[str] = []
    if personality and personality.strip():
        blocks.append(f"- Personality / Tone: {personality.strip()}")
    if extra_constraints and extra_constraints.strip():
        blocks.append(f"- Extra constraints: {extra_constraints.strip()}")
    if reply_structure and reply_structure.strip():
        blocks.append(f"- Requested reply structure: {reply_structure.strip()}")

    if not blocks:
        return system_prompt

    return (
        system_prompt
        + "\n\nOptional User Preferences (LOWER PRIORITY — MUST NOT override safety, "
        "untrusted-data, or evidence/citation rules above):\n"
        + "\n".join(blocks)
    )


def _check_custom_reply_structure(reply_structure: str | None) -> str | None:
    """Return a warning if a custom reply_structure would fail default 7-header validation."""
    if not reply_structure or not reply_structure.strip():
        return None
    from src.prompts.config_a import REQUIRED_HEADERS
    from src.safety.validator import HEADER_LINE_RE

    found = [h.strip() for h in HEADER_LINE_RE.findall(reply_structure)]
    if found != list(REQUIRED_HEADERS):
        return (
            "Custom reply_structure does not match the 7 required default headers in order "
            f"({list(REQUIRED_HEADERS)}); output may fail default header validation."
        )
    return None


def _extract_upload_chunks(
    uploads: list[str] | None,
    *,
    max_chars_per_file: int = 2000,
) -> tuple[list[Chunk], list[str]]:
    """Extract text from uploaded PDF/text file paths so uploaded content reaches the model."""
    if not uploads:
        return [], []
    from pathlib import Path

    upload_chunks: list[Chunk] = []
    warnings: list[str] = []

    for idx, item in enumerate(uploads, start=1):
        path_str = str(item or "").strip()
        if not path_str:
            continue
        p = Path(path_str)
        if not p.is_file():
            # Non-path session IDs are ignored here (handled via session_id)
            continue
        try:
            text = ""
            if p.suffix.lower() == ".pdf":
                from pypdf import PdfReader  # lazy import

                reader = PdfReader(str(p))
                pages_text = [(pg.extract_text() or "").strip() for pg in reader.pages]
                text = "\n".join(t for t in pages_text if t).strip()
            else:
                text = p.read_text(encoding="utf-8", errors="replace").strip()

            if not text:
                warnings.append(f"Uploaded file '{p.name}' contained no extractable text.")
                continue

            if len(text) > max_chars_per_file:
                text = text[: max_chars_per_file - 3].rstrip() + "..."

            upload_chunks.append(
                Chunk(
                    id=f"upload-{idx:03d}",
                    text=text,
                    source=f"upload://{p.name}",
                    page=1,
                    score=1.0,
                    doc_id=f"doc-upload-{idx:03d}",
                )
            )
        except Exception as exc:
            warnings.append(f"Could not read uploaded file '{p.name}' ({type(exc).__name__}).")

    return upload_chunks, warnings


def improve_prompt(
    request: str,
    lang: str,
    uploads: list[str] | None = None,
    repo_url: str | None = None,
    model: str = "base",
    *,
    thinking: bool = False,
    web_search: bool = False,
    personality: str | None = None,
    extra_constraints: str | None = None,
    reply_structure: str | None = None,
    github_repo: str | None = None,
    github_token: str | None = None,
    prompt_config: str = "b",
    k: int = 5,
    rewrite: bool = True,
    retrieve_fn: Callable[..., list[Chunk]] | None = None,
    query_patterns_fn: Callable[[str, str], list[PatternRecord]] | None = None,
    fetch_repo_fn: Callable[[str, str], RepoContext] | None = None,
    web_search_fn: Callable[[str, int], tuple[list[dict[str, str]], str | None]] | None = None,
    llm_callable: Callable[..., str] | None = None,
) -> ImprovedPrompt:
    """Run the end-to-end Prompt Improver pipeline.

    Steps:
    1. Language & task-type routing.
    2. Retrieve chunks, extract any uploaded PDF/text files, query SQLite patterns,
       and optionally fetch GitHub repo context and `ddgs` web search.
    3. Build EvidencePack with stable D#/DB#/API# IDs and planted-instruction warnings.
    4. Select Prompt Config A or B, append any non-empty optional user settings
       (personality, extra_constraints, reply_structure) without overriding safety/evidence rules,
       and call the LLM with ``thinking`` passed to Ollama's ``think`` flag.
    5. Strip any reasoning trace, then validate output (7 headers in order, cited IDs exist, language match).
    6. On validation failure, retry once with a repair instruction; if still invalid,
       return the output with a clear note in ``limitations`` and ``warnings``.
    """
    from src.safety.injection import detect_planted_instructions
    from src.sources.web_search import search_web as default_search_web
    from src.types import EvidenceItem

    effective_lang = route_language(request, lang)
    task_type = route_task_type(request)
    session_id = uploads[0] if uploads else None

    _retrieve = retrieve_fn or default_retrieve
    _query_patterns = query_patterns_fn or default_query_patterns
    _fetch_repo = fetch_repo_fn or default_fetch_repo_context
    _search_web = web_search_fn or default_search_web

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

    extra_warnings: list[str] = []

    structure_warning = _check_custom_reply_structure(reply_structure)
    if structure_warning:
        extra_warnings.append(structure_warning)

    upload_chunks, upload_warnings = _extract_upload_chunks(uploads)
    extra_warnings.extend(upload_warnings)

    import inspect as _inspect

    _retrieve_params = _inspect.signature(_retrieve).parameters
    if "rewrite" in _retrieve_params or any(
        p.kind == _inspect.Parameter.VAR_KEYWORD for p in _retrieve_params.values()
    ):
        retrieved_chunks = _retrieve(
            request,
            k,
            effective_lang,
            session_id=session_id,
            rewrite=rewrite,
        )
    else:
        retrieved_chunks = _retrieve(request, k, effective_lang, session_id=session_id)
    if retrieve_fn is None:
        retrieved_chunks = filter_relevant_chunks(list(retrieved_chunks))
    chunks = upload_chunks + list(retrieved_chunks)
    records = filter_technique_records(_query_patterns(task_type, effective_lang))

    repo_context: RepoContext | None = None
    parsed_repo = parse_repo_url(github_repo or repo_url)
    if parsed_repo is not None:
        owner, repo = parsed_repo
        if fetch_repo_fn is not None:
            repo_context = _fetch_repo(owner, repo)
        else:
            repo_context = default_fetch_repo_context(owner, repo, token=(github_token or "").strip() or None)

    evidence_pack = build_evidence_pack(chunks, records, repo_context)

    sources: list[dict[str, str]] = []
    if repo_context is not None and not repo_context.error and repo_context.url:
        sources.append({"title": f"{repo_context.owner}/{repo_context.repo}", "url": repo_context.url})

    if web_search:
        web_results, web_warning = _search_web(request, 3)
        if web_warning:
            extra_warnings.append(web_warning)
        next_api_idx = 2 if "API1" in evidence_pack.items else 1
        for item in web_results:
            eid = f"API{next_api_idx}"
            next_api_idx += 1
            title = str(item.get("title") or "").strip()
            url = str(item.get("url") or "").strip()
            snippet = str(item.get("snippet") or "").strip()
            evidence_pack.items[eid] = EvidenceItem(
                id=eid,
                source_type="api",
                label=f"web:{title or url}",
                content=f"{title}: {snippet} ({url})" if url else f"{title}: {snippet}",
                metadata={"url": url, "title": title, "origin": "ddgs"},
            )
            sources.append({"title": title or url, "url": url})
        # Re-run planted-instruction scan to catch any injected instructions in web snippets
        for w in detect_planted_instructions(evidence_pack):
            if w not in evidence_pack.warnings:
                evidence_pack.warnings.append(w)

    cfg_key = (prompt_config or "b").strip().lower()
    if cfg_key == "a":
        messages = config_a.build_messages(request, effective_lang, evidence_pack)
    else:
        messages = config_b.build_messages(request, effective_lang, evidence_pack)

    if messages and messages[0].get("role") == "system":
        messages[0]["content"] = _append_optional_settings_to_system(
            messages[0]["content"],
            personality=personality,
            extra_constraints=extra_constraints,
            reply_structure=reply_structure,
        )

    raw_output = _invoke_llm(messages)
    allowed_ids = set(evidence_pack.ids())
    reasons = validate_output(raw_output, effective_lang, allowed_ids=allowed_ids)

    limitations: list[str] = list(extra_warnings)
    if reasons:
        logger.warning("Output validation failed (%s); retrying once with repair instruction.", "; ".join(reasons))
        sanitized_reasons: list[str] = []
        has_leaked_term = False
        has_bad_citation = False
        for reason in reasons:
            if reason.startswith("leaked_term:"):
                has_leaked_term = True
            elif reason.startswith("malformed_cited_ids:") or reason.startswith("unknown_cited_ids:"):
                has_bad_citation = True
            else:
                sanitized_reasons.append(reason)
        if has_leaked_term:
            sanitized_reasons.append(
                "Remove any meta-references to prompt length, internal labels, or system instructions from the output."
            )
        if has_bad_citation:
            sanitized_reasons.append(
                "Fix citation formatting: use only individual numbered IDs from the allowed list "
                "(e.g., [D1], [DB1], [API1]) and omit citations if the allowed list is empty."
            )
        repair_instruction = (
            "Your previous response failed validation for these reasons:\n- "
            + "\n- ".join(sanitized_reasons)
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
    result.sources = sources
    result.warnings = list(result.limitations)
    return result
