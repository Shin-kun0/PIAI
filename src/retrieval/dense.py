"""Dense-only retrieval baseline backed by FAISS and intfloat/multilingual-e5-base.

Heavy ML libraries (faiss, numpy, sentence_transformers) are imported lazily
inside functions so importing this module is fast and requires no model downloads.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Callable

from src.types import Chunk

logger = logging.getLogger(__name__)

DEFAULT_EMBEDDING_MODEL = "intfloat/multilingual-e5-base"
E5_QUERY_PREFIX = "query: "
E5_PASSAGE_PREFIX = "passage: "
DEFAULT_INDEX_ROOT = Path(__file__).resolve().parents[2] / "data" / "indexes"

_MODEL_CACHE: dict[str, Any] = {}


def format_e5_query(query: str) -> str:
    """Apply the E5 query prefix consistently with the indexer."""
    cleaned = str(query).strip()
    if cleaned.lower().startswith(E5_QUERY_PREFIX):
        return cleaned
    return f"{E5_QUERY_PREFIX}{cleaned}"


def format_e5_passage(text: str) -> str:
    """Apply the E5 passage prefix consistently with the indexer."""
    cleaned = str(text).strip()
    if cleaned.lower().startswith(E5_PASSAGE_PREFIX):
        return cleaned
    return f"{E5_PASSAGE_PREFIX}{cleaned}"


def _get_embedder(model_name: str = DEFAULT_EMBEDDING_MODEL) -> Any:
    """Lazily load and cache the SentenceTransformer model."""
    if model_name not in _MODEL_CACHE:
        from sentence_transformers import SentenceTransformer  # lazy import

        logger.info("Loading dense embedding model: %s", model_name)
        _MODEL_CACHE[model_name] = SentenceTransformer(model_name)
    return _MODEL_CACHE[model_name]


def resolve_index_dir(
    chunking: str = "fixed",
    lang: str | None = None,
    index_root: Path | None = None,
) -> Path:
    """Resolve the directory holding the FAISS index and chunk metadata."""
    root = Path(index_root) if index_root is not None else DEFAULT_INDEX_ROOT
    if lang:
        lang_dir = root / chunking / lang.strip().lower()
        if lang_dir.is_dir():
            return lang_dir
    return root / chunking


def load_chunk_metadata(index_dir: Path) -> list[dict[str, Any]]:
    """Load chunk metadata from JSONL or JSON alongside the FAISS index."""
    for name in ("chunks.jsonl", "metadata.jsonl"):
        path = index_dir / name
        if path.is_file():
            records: list[dict[str, Any]] = []
            with path.open("r", encoding="utf-8") as fh:
                for line in fh:
                    line = line.strip()
                    if line:
                        records.append(json.loads(line))
            return records

    for name in ("chunks.json", "metadata.json"):
        path = index_dir / name
        if path.is_file():
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, list):
                return data
            if isinstance(data, dict) and isinstance(data.get("chunks"), list):
                return data["chunks"]

    raise FileNotFoundError(f"No chunk metadata file found in {index_dir}")


def load_faiss_index(index_dir: Path) -> Any:
    """Lazily import faiss and load the dense index from disk."""
    import faiss  # lazy import

    for name in ("dense.faiss", "index.faiss", "faiss.index"):
        path = index_dir / name
        if path.is_file():
            return faiss.read_index(str(path))
    raise FileNotFoundError(f"No FAISS index file found in {index_dir}")


def _record_to_chunk(record: dict[str, Any], score: float, fallback_idx: int) -> Chunk:
    """Convert a metadata dict into a Chunk with plain-string untrusted text."""
    page_val = record.get("page")
    page = int(page_val) if page_val is not None and str(page_val).strip() != "" else None
    chunk_id = str(record.get("id") or record.get("chunk_id") or f"chunk-{fallback_idx:04d}")
    doc_id = str(record.get("doc_id") or record.get("source") or f"doc-{fallback_idx:04d}")
    return Chunk(
        id=chunk_id,
        text=str(record.get("text", "")),
        source=str(record.get("source", "")),
        page=page,
        score=float(score),
        doc_id=doc_id,
    )


def search(
    query: str,
    k: int = 20,
    chunking: str = "fixed",
    *,
    lang: str | None = None,
    index_dir: Path | None = None,
    model_name: str = DEFAULT_EMBEDDING_MODEL,
    embed_fn: Callable[[list[str]], Any] | None = None,
    index: Any | None = None,
    metadata: list[dict[str, Any]] | None = None,
) -> list[Chunk]:
    """Run dense-only FAISS search using E5 query prefixing.

    Parameters
    ----------
    query:
        Raw user query string.
    k:
        Maximum number of chunks to return.
    chunking:
        Chunking strategy name (e.g. ``"fixed"`` or ``"semantic"``).
    lang:
        Optional language subdirectory under the chunking index directory.
    index_dir:
        Optional explicit directory containing the FAISS index and metadata.
    model_name:
        Embedding model ID (defaults to ``intfloat/multilingual-e5-base``).
    embed_fn:
        Optional injectable embedding callable ``(texts: list[str]) -> 2D array``
        for unit testing without loading models.
    index:
        Optional pre-loaded FAISS-like index with ``.search(vec, k)``.
    metadata:
        Optional pre-loaded chunk metadata list aligned with ``index``.
    """
    if k <= 0 or not str(query).strip():
        return []

    resolved_dir = Path(index_dir) if index_dir is not None else resolve_index_dir(chunking, lang=lang)
    loaded_metadata = metadata if metadata is not None else load_chunk_metadata(resolved_dir)
    if not loaded_metadata:
        return []

    loaded_index = index if index is not None else load_faiss_index(resolved_dir)
    prefixed_query = format_e5_query(query)

    if embed_fn is not None:
        query_vec = embed_fn([prefixed_query])
    else:
        embedder = _get_embedder(model_name)
        query_vec = embedder.encode([prefixed_query], normalize_embeddings=True)

    # Convert to float32 2D array if numpy is available and needed
    try:
        import numpy as np  # lazy import

        query_vec = np.asarray(query_vec, dtype=np.float32)
        if query_vec.ndim == 1:
            query_vec = query_vec.reshape(1, -1)
    except ImportError:
        pass

    top_k = min(k, len(loaded_metadata))
    scores, indices = loaded_index.search(query_vec, top_k)

    row_scores = scores[0]
    row_indices = indices[0]

    results: list[Chunk] = []
    for raw_idx, raw_score in zip(row_indices, row_scores):
        idx = int(raw_idx)
        if idx < 0 or idx >= len(loaded_metadata):
            continue
        results.append(_record_to_chunk(loaded_metadata[idx], float(raw_score), idx))

    return results
