"""Hybrid retrieval combining FAISS dense search and BM25 via Reciprocal Rank Fusion (RRF)."""

from __future__ import annotations

import math
import pickle
import re
from collections import Counter
from pathlib import Path
from typing import Any, Callable

from src.retrieval import dense as dense_mod
from src.types import Chunk

RRF_K = 60
DEFAULT_CANDIDATE_K = 20

_TOKEN_RE = re.compile(r"[a-zA-Z0-9çğıöşüÇĞİÖŞÜ]+", re.UNICODE)


def tokenize(text: str) -> list[str]:
    """Simple multilingual alphanumeric tokenizer (English + Turkish safe)."""
    return _TOKEN_RE.findall(str(text).lower())


class _SimpleBM25:
    """Lightweight pure-Python BM25Okapi fallback when rank_bm25 is unavailable."""

    def __init__(self, corpus: list[list[str]], k1: float = 1.5, b: float = 0.75) -> None:
        self.corpus = corpus
        self.k1 = k1
        self.b = b
        self.n_docs = len(corpus)
        self.doc_lens = [len(doc) for doc in corpus]
        self.avgdl = (sum(self.doc_lens) / self.n_docs) if self.n_docs else 0.0
        self.doc_freqs: list[Counter[str]] = [Counter(doc) for doc in corpus]
        df: Counter[str] = Counter()
        for counts in self.doc_freqs:
            for term in counts:
                df[term] += 1
        self.idf: dict[str, float] = {
            term: math.log((self.n_docs - freq + 0.5) / (freq + 0.5) + 1.0)
            for term, freq in df.items()
        }

    def get_scores(self, query_tokens: list[str]) -> list[float]:
        scores: list[float] = []
        for idx, counts in enumerate(self.doc_freqs):
            dl = self.doc_lens[idx]
            score = 0.0
            for term in query_tokens:
                tf = counts.get(term, 0)
                if tf == 0:
                    continue
                idf = self.idf.get(term, 0.0)
                denom = tf + self.k1 * (1.0 - self.b + self.b * (dl / (self.avgdl or 1.0)))
                score += idf * (tf * (self.k1 + 1.0)) / denom
            scores.append(score)
        return scores


def load_bm25_index(index_dir: Path, metadata: list[dict[str, Any]]) -> Any:
    """Load a persisted BM25 index if present, else build one from metadata."""
    for name in ("bm25.pkl", "bm25_index.pkl"):
        path = index_dir / name
        if path.is_file():
            with path.open("rb") as fh:
                return pickle.load(fh)

    tokenized_corpus = [tokenize(str(rec.get("text", ""))) for rec in metadata]
    try:
        from rank_bm25 import BM25Okapi  # lazy import

        return BM25Okapi(tokenized_corpus)
    except ImportError:
        return _SimpleBM25(tokenized_corpus)


def bm25_search(
    query: str,
    k: int = DEFAULT_CANDIDATE_K,
    chunking: str = "fixed",
    *,
    lang: str | None = None,
    index_dir: Path | None = None,
    bm25_index: Any | None = None,
    metadata: list[dict[str, Any]] | None = None,
) -> list[Chunk]:
    """Run BM25 lexical search and return up to ``k`` ranked Chunk objects."""
    if k <= 0 or not str(query).strip():
        return []

    resolved_dir = Path(index_dir) if index_dir is not None else dense_mod.resolve_index_dir(chunking, lang=lang)
    loaded_metadata = metadata if metadata is not None else dense_mod.load_chunk_metadata(resolved_dir)
    if not loaded_metadata:
        return []

    loaded_bm25 = bm25_index if bm25_index is not None else load_bm25_index(resolved_dir, loaded_metadata)
    query_tokens = tokenize(query)
    if not query_tokens:
        return []

    raw_scores = loaded_bm25.get_scores(query_tokens)
    scored_indices = sorted(
        ((idx, float(sc)) for idx, sc in enumerate(raw_scores)),
        key=lambda item: item[1],
        reverse=True,
    )

    results: list[Chunk] = []
    for idx, score in scored_indices[:k]:
        if score <= 0.0:
            continue
        results.append(dense_mod._record_to_chunk(loaded_metadata[idx], score, idx))
    return results


def rrf_fuse(
    dense_results: list[Chunk],
    bm25_results: list[Chunk],
    *,
    rrf_k: int = RRF_K,
    top_k: int = DEFAULT_CANDIDATE_K,
) -> list[Chunk]:
    """Fuse dense and BM25 ranked lists using Reciprocal Rank Fusion (k=60)."""
    fused_scores: dict[str, float] = {}
    chunk_by_id: dict[str, Chunk] = {}

    for ranked_list in (dense_results, bm25_results):
        for rank, chunk in enumerate(ranked_list, start=1):
            fused_scores[chunk.id] = fused_scores.get(chunk.id, 0.0) + 1.0 / (rrf_k + rank)
            if chunk.id not in chunk_by_id:
                chunk_by_id[chunk.id] = chunk

    ordered_ids = sorted(fused_scores, key=lambda cid: fused_scores[cid], reverse=True)[:top_k]

    fused: list[Chunk] = []
    for cid in ordered_ids:
        orig = chunk_by_id[cid]
        fused.append(
            Chunk(
                id=orig.id,
                text=str(orig.text),
                source=orig.source,
                page=orig.page,
                score=float(fused_scores[cid]),
                doc_id=orig.doc_id,
            )
        )
    return fused


def search(
    query: str,
    k: int = DEFAULT_CANDIDATE_K,
    chunking: str = "fixed",
    *,
    lang: str | None = None,
    index_dir: Path | None = None,
    rrf_k: int = RRF_K,
    dense_search_fn: Callable[..., list[Chunk]] | None = None,
    bm25_search_fn: Callable[..., list[Chunk]] | None = None,
    embed_fn: Callable[[list[str]], Any] | None = None,
    faiss_index: Any | None = None,
    bm25_index: Any | None = None,
    metadata: list[dict[str, Any]] | None = None,
) -> list[Chunk]:
    """Run dense + BM25 hybrid retrieval fused with RRF (k=60), returning top ``k`` candidates."""
    if k <= 0 or not str(query).strip():
        return []

    fetch_k = max(k, DEFAULT_CANDIDATE_K)

    if dense_search_fn is not None:
        dense_hits = dense_search_fn(query, fetch_k, chunking)
    else:
        dense_hits = dense_mod.search(
            query,
            k=fetch_k,
            chunking=chunking,
            lang=lang,
            index_dir=index_dir,
            embed_fn=embed_fn,
            index=faiss_index,
            metadata=metadata,
        )

    if bm25_search_fn is not None:
        bm25_hits = bm25_search_fn(query, fetch_k, chunking)
    else:
        bm25_hits = bm25_search(
            query,
            k=fetch_k,
            chunking=chunking,
            lang=lang,
            index_dir=index_dir,
            bm25_index=bm25_index,
            metadata=metadata,
        )

    return rrf_fuse(dense_hits, bm25_hits, rrf_k=rrf_k, top_k=k)
