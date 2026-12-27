"""Unified retrieval entrypoint matching docs/interfaces.md.

Supports switches for mode ('dense', 'hybrid'), rerank, rewrite, and chunking,
stable chunk IDs usable as D#, and language fallback with logging.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Callable

from src.retrieval import dense as dense_mod
from src.retrieval import hybrid as hybrid_mod
from src.retrieval import rerank as rerank_mod
from src.retrieval import rewrite as rewrite_mod
from src.types import Chunk

logger = logging.getLogger(__name__)


def _resolve_lang_index_dir(
    chunking: str,
    lang: str,
    index_root: Path | None = None,
) -> tuple[Path, str]:
    """Resolve index directory for ``lang``, falling back to an available set if missing."""
    root = Path(index_root) if index_root is not None else dense_mod.DEFAULT_INDEX_ROOT
    base_dir = root / chunking
    norm_lang = (lang or "en").strip().lower()

    lang_dir = base_dir / norm_lang
    if lang_dir.is_dir():
        return lang_dir, norm_lang

    # Check if base_dir itself directly contains the index (single-corpus / multilingual index)
    if any((base_dir / name).is_file() for name in ("chunks.jsonl", "metadata.jsonl", "chunks.json", "metadata.json")):
        logger.info(
            "No language-specific document set for lang='%s' under '%s'; using shared index at '%s'.",
            norm_lang,
            chunking,
            base_dir,
        )
        return base_dir, norm_lang

    # Otherwise fall back to any available language subdirectory
    if base_dir.is_dir():
        subdirs = sorted(p for p in base_dir.iterdir() if p.is_dir())
        if subdirs:
            fallback_dir = subdirs[0]
            logger.warning(
                "No document set exists for lang='%s' (chunking='%s'); falling back to '%s'.",
                norm_lang,
                chunking,
                fallback_dir.name,
            )
            return fallback_dir, fallback_dir.name

    return base_dir, norm_lang


def retrieve(
    query: str,
    k: int = 5,
    lang: str = "en",
    session_id: str | None = None,
    *,
    mode: str = "hybrid",
    rerank: bool = True,
    rewrite: bool = False,
    chunking: str = "fixed",
    index_root: Path | None = None,
    index_dir: Path | None = None,
    candidate_k: int = hybrid_mod.DEFAULT_CANDIDATE_K,
    llm_callable: Callable[[str, str], str] | None = None,
    embed_fn: Callable[[list[str]], Any] | None = None,
    faiss_index: Any | None = None,
    bm25_index: Any | None = None,
    metadata: list[dict[str, Any]] | None = None,
    reranker_model: Any | None = None,
) -> list[Chunk]:
    """Retrieve up to ``k`` ranked Chunk objects for ``query``.

    All retrieved text is untrusted data and is returned as plain strings.
    Chunk IDs are preserved deterministically so downstream evidence builders
    can map them to ``D1..Dn``.
    """
    if k <= 0 or not str(query).strip():
        return []

    norm_mode = mode.strip().lower()
    if norm_mode not in ("dense", "hybrid"):
        raise ValueError(f"Unsupported retrieval mode '{mode}'. Expected 'dense' or 'hybrid'.")

    effective_query = rewrite_mod.rewrite_query(
        query,
        lang=lang,
        enabled=rewrite,
        llm_callable=llm_callable,
    )

    if index_dir is not None:
        resolved_dir = Path(index_dir)
    elif metadata is None:
        resolved_dir, _ = _resolve_lang_index_dir(chunking, lang=lang, index_root=index_root)
    else:
        resolved_dir = None

    fetch_k = max(k, candidate_k) if rerank else k

    if norm_mode == "dense":
        candidates = dense_mod.search(
            effective_query,
            k=fetch_k,
            chunking=chunking,
            index_dir=resolved_dir,
            embed_fn=embed_fn,
            index=faiss_index,
            metadata=metadata,
        )
    else:
        candidates = hybrid_mod.search(
            effective_query,
            k=fetch_k,
            chunking=chunking,
            index_dir=resolved_dir,
            embed_fn=embed_fn,
            faiss_index=faiss_index,
            bm25_index=bm25_index,
            metadata=metadata,
        )

    if rerank and candidates:
        results = rerank_mod.rerank(
            effective_query,
            candidates,
            top_k=k,
            model=reranker_model,
        )
    else:
        results = candidates[:k]

    # Ensure untrusted text is always a plain string and IDs are stable
    return [
        Chunk(
            id=str(ch.id),
            text=str(ch.text),
            source=str(ch.source),
            page=ch.page,
            score=float(ch.score),
            doc_id=str(ch.doc_id),
        )
        for ch in results
    ]
