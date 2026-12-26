"""Corpus ingestion pipeline: PDF extraction, fixed & semantic chunking, FAISS + BM25 indexing.

Supports strict language separation (`en` and `tr`) under:
    data/indexes/<chunking>/<lang>/
"""

from __future__ import annotations

import json
import logging
import pickle
import re
import shutil
from pathlib import Path
from typing import Any

from src.retrieval.dense import DEFAULT_EMBEDDING_MODEL, DEFAULT_INDEX_ROOT, format_e5_passage
from src.retrieval.hybrid import tokenize

logger = logging.getLogger(__name__)

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")


def extract_pdf_pages(pdf_path: Path) -> list[dict[str, Any]]:
    """Extract clean UTF-8 text per 1-based page from a PDF using PyMuPDF (fallback pypdf)."""
    pdf_path = Path(pdf_path)
    if not pdf_path.is_file():
        raise FileNotFoundError(f"PDF not found: {pdf_path}")

    pages: list[dict[str, Any]] = []
    try:
        import fitz  # PyMuPDF

        with fitz.open(str(pdf_path)) as doc:
            for idx, page in enumerate(doc, start=1):
                text = page.get_text("text") or ""
                pages.append({"page": idx, "text": text.strip()})
        return pages
    except ImportError:
        from pypdf import PdfReader

        reader = PdfReader(str(pdf_path))
        for idx, page in enumerate(reader.pages, start=1):
            text = page.extract_text() or ""
            pages.append({"page": idx, "text": text.strip()})
        return pages


def chunk_fixed(
    pages: list[dict[str, Any]],
    *,
    source: str,
    doc_id: str,
    lang: str,
    chunk_size: int = 200,
    overlap: int = 40,
) -> list[dict[str, Any]]:
    """Fixed-size word-window chunking with overlap, preserving 1-based page numbers."""
    chunks: list[dict[str, Any]] = []
    step = max(1, chunk_size - overlap)
    counter = 1

    for page_obj in pages:
        page_num = int(page_obj["page"])
        words = str(page_obj["text"]).split()
        if not words:
            continue
        start = 0
        while start < len(words):
            window = words[start : start + chunk_size]
            text = " ".join(window).strip()
            if text:
                chunks.append(
                    {
                        "id": f"{lang}-fixed-{counter:04d}",
                        "text": text,
                        "source": source,
                        "page": page_num,
                        "doc_id": doc_id,
                        "lang": lang,
                        "chunking": "fixed",
                    }
                )
                counter += 1
            if start + chunk_size >= len(words):
                break
            start += step

    return chunks


def chunk_semantic(
    pages: list[dict[str, Any]],
    *,
    source: str,
    doc_id: str,
    lang: str,
    max_words: int = 240,
    min_words: int = 45,
) -> list[dict[str, Any]]:
    """Paragraph- and sentence-boundary-aware semantic chunking per page."""
    chunks: list[dict[str, Any]] = []
    counter = 1

    def emit(text: str, page_num: int) -> None:
        nonlocal counter
        cleaned = re.sub(r"\s+", " ", text).strip()
        if not cleaned:
            return
        chunks.append(
            {
                "id": f"{lang}-semantic-{counter:04d}",
                "text": cleaned,
                "source": source,
                "page": page_num,
                "doc_id": doc_id,
                "lang": lang,
                "chunking": "semantic",
            }
        )
        counter += 1

    for page_obj in pages:
        page_num = int(page_obj["page"])
        raw_text = str(page_obj["text"]).strip()
        if not raw_text:
            continue

        # Split into logical paragraphs (double newline or heading-like lines)
        paragraphs = [p.strip() for p in re.split(r"\n{2,}", raw_text) if p.strip()]
        if len(paragraphs) == 1:
            # Fallback to single-newline blocks if PDF extraction collapsed double newlines
            paragraphs = [p.strip() for p in raw_text.split("\n") if p.strip()]

        buf: list[str] = []
        buf_words = 0

        for para in paragraphs:
            p_words = len(para.split())
            if p_words > max_words:
                if buf:
                    emit(" ".join(buf), page_num)
                    buf.clear()
                    buf_words = 0
                # Split oversized paragraph on sentence boundaries
                sentences = _SENTENCE_SPLIT_RE.split(para)
                s_buf: list[str] = []
                s_words = 0
                for sent in sentences:
                    sw = len(sent.split())
                    if s_buf and s_words + sw > max_words:
                        emit(" ".join(s_buf), page_num)
                        s_buf = [sent]
                        s_words = sw
                    else:
                        s_buf.append(sent)
                        s_words += sw
                if s_buf:
                    emit(" ".join(s_buf), page_num)
                continue

            if buf and buf_words + p_words > max_words:
                emit(" ".join(buf), page_num)
                buf = [para]
                buf_words = p_words
            else:
                buf.append(para)
                buf_words += p_words

        if buf:
            if buf_words < min_words and chunks and chunks[-1]["page"] == page_num:
                chunks[-1]["text"] = f"{chunks[-1]['text']} {' '.join(buf)}".strip()
            else:
                emit(" ".join(buf), page_num)

    return chunks


def build_index_dir(
    chunks: list[dict[str, Any]],
    out_dir: Path,
    *,
    embedder: Any,
) -> dict[str, Any]:
    """Write chunks.jsonl, dense.faiss, and bm25.pkl into out_dir."""
    import faiss
    import numpy as np
    from rank_bm25 import BM25Okapi

    out_dir = Path(out_dir)
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1. Write chunks.jsonl
    chunks_path = out_dir / "chunks.jsonl"
    with chunks_path.open("w", encoding="utf-8") as fh:
        for rec in chunks:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")

    # 2. Build FAISS dense index using E5 passage prefix
    passages = [format_e5_passage(rec["text"]) for rec in chunks]
    embeddings = embedder.encode(
        passages,
        batch_size=32,
        normalize_embeddings=True,
        show_progress_bar=False,
    )
    embeddings = np.asarray(embeddings, dtype=np.float32)
    dim = int(embeddings.shape[1])
    index = faiss.IndexFlatIP(dim)
    index.add(embeddings)
    faiss.write_index(index, str(out_dir / "dense.faiss"))

    # 3. Build BM25 index
    tokenized_corpus = [tokenize(rec["text"]) for rec in chunks]
    bm25 = BM25Okapi(tokenized_corpus)
    with (out_dir / "bm25.pkl").open("wb") as fh:
        pickle.dump(bm25, fh)

    return {
        "out_dir": str(out_dir),
        "num_chunks": len(chunks),
        "embedding_dim": dim,
    }


def rebuild_all_indexes(
    corpus_dir: Path | None = None,
    index_root: Path | None = None,
    model_name: str = DEFAULT_EMBEDDING_MODEL,
) -> dict[str, Any]:
    """Rebuild fixed and semantic indexes separately for `en` and `tr`."""
    from sentence_transformers import SentenceTransformer

    repo_root = Path(__file__).resolve().parents[2]
    corpus_dir = Path(corpus_dir) if corpus_dir is not None else repo_root / "data" / "corpus"
    index_root = Path(index_root) if index_root is not None else DEFAULT_INDEX_ROOT

    # Clear old indexes completely (removes any PIAI_corpus_fixed.pdf artifacts)
    if index_root.exists():
        shutil.rmtree(index_root)
    index_root.mkdir(parents=True, exist_ok=True)

    embedder = SentenceTransformer(model_name)

    corpora = {
        "en": corpus_dir / "corpus_en.pdf",
        "tr": corpus_dir / "corpus_tr.pdf",
    }

    summary: dict[str, Any] = {}
    for lang, pdf_path in corpora.items():
        pages = extract_pdf_pages(pdf_path)
        source_name = pdf_path.name
        doc_id = f"corpus_{lang}"

        fixed_chunks = chunk_fixed(pages, source=source_name, doc_id=doc_id, lang=lang)
        semantic_chunks = chunk_semantic(pages, source=source_name, doc_id=doc_id, lang=lang)

        summary[f"fixed/{lang}"] = build_index_dir(
            fixed_chunks,
            index_root / "fixed" / lang,
            embedder=embedder,
        )
        summary[f"semantic/{lang}"] = build_index_dir(
            semantic_chunks,
            index_root / "semantic" / lang,
            embedder=embedder,
        )

    return summary


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    res = rebuild_all_indexes()
    print(json.dumps(res, indent=2))
