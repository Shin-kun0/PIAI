"""Cross-encoder reranking (BAAI/bge-reranker-v2-m3) with lazy model loading and batch scoring."""

from __future__ import annotations

import logging
from typing import Any

from src.types import Chunk

logger = logging.getLogger(__name__)

DEFAULT_RERANKER_MODEL = "BAAI/bge-reranker-v2-m3"
DEFAULT_TOP_K = 5
DEFAULT_BATCH_SIZE = 16

_RERANKER_CACHE: dict[str, Any] = {}


def _get_cross_encoder(model_name: str = DEFAULT_RERANKER_MODEL) -> Any:
    """Lazily load and cache SentenceTransformers CrossEncoder."""
    if model_name not in _RERANKER_CACHE:
        from sentence_transformers import CrossEncoder  # lazy import

        logger.info("Loading cross-encoder reranker: %s", model_name)
        _RERANKER_CACHE[model_name] = CrossEncoder(model_name)
    return _RERANKER_CACHE[model_name]


def rerank(
    query: str,
    candidates: list[Chunk],
    top_k: int = DEFAULT_TOP_K,
    *,
    model_name: str = DEFAULT_RERANKER_MODEL,
    batch_size: int = DEFAULT_BATCH_SIZE,
    model: Any | None = None,
) -> list[Chunk]:
    """Rerank candidate chunks using a cross-encoder in batches, returning top ``top_k``.

    Parameters
    ----------
    query:
        Query string.
    candidates:
        Candidate chunks (typically top 20 from hybrid retrieval).
    top_k:
        Number of top chunks to keep after reranking (default 5).
    model_name:
        Hugging Face model ID (default ``BAAI/bge-reranker-v2-m3``).
    batch_size:
        Batch size for ``CrossEncoder.predict``.
    model:
        Optional injectable cross-encoder object with ``.predict(pairs, batch_size=...)``
        for unit testing without downloading weights.
    """
    if top_k <= 0 or not candidates:
        return []

    reranker = model if model is not None else _get_cross_encoder(model_name)
    pairs = [(str(query), str(chunk.text)) for chunk in candidates]

    scores = reranker.predict(pairs, batch_size=batch_size)

    scored_chunks = [
        Chunk(
            id=chunk.id,
            text=str(chunk.text),
            source=chunk.source,
            page=chunk.page,
            score=float(score),
            doc_id=chunk.doc_id,
        )
        for chunk, score in zip(candidates, scores)
    ]
    scored_chunks.sort(key=lambda ch: ch.score, reverse=True)
    return scored_chunks[:top_k]
