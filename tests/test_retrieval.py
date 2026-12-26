"""Unit tests for src/retrieval/* and eval/runner/eval_retrieval.py.

Uses tiny in-memory fixtures and mocks — no model downloads and no network calls.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import pytest

from eval.runner import eval_retrieval
from src.retrieval import dense, hybrid, rerank, retrieve, rewrite
from src.types import Chunk


class _FakeFaissIndex:
    """Minimal FAISS-like index returning deterministic (scores, indices)."""

    def __init__(self, scores: list[float], indices: list[int]) -> None:
        self._scores = scores
        self._indices = indices

    def search(self, query_vec: Any, k: int) -> tuple[list[list[float]], list[list[int]]]:
        return [self._scores[:k]], [self._indices[:k]]


class _FakeCrossEncoder:
    """Minimal CrossEncoder mock recording batch_size and scoring by keyword match."""

    def __init__(self) -> None:
        self.last_batch_size: int | None = None

    def predict(self, pairs: list[tuple[str, str]], batch_size: int = 16) -> list[float]:
        self.last_batch_size = batch_size
        return [10.0 if "few-shot" in text.lower() else 1.0 / (idx + 1) for idx, (_, text) in enumerate(pairs)]


@pytest.fixture()
def sample_metadata() -> list[dict[str, Any]]:
    return [
        {
            "id": "chunk-001",
            "text": "Few-shot prompting provides input/output examples to guide format.",
            "source": "data/corpus/prompt_guide.md",
            "page": 1,
            "doc_id": "doc-guide",
        },
        {
            "id": "chunk-002",
            "text": "Delimiters separate instructions from untrusted user data.",
            "source": "data/corpus/safety.md",
            "page": 2,
            "doc_id": "doc-safety",
        },
        {
            "id": "chunk-003",
            "text": "Chain-of-thought prompting encourages step-by-step reasoning.",
            "source": "data/corpus/cot.md",
            "page": 3,
            "doc_id": "doc-cot",
        },
    ]


# ---------------------------------------------------------------------------
# 1. dense.py
# ---------------------------------------------------------------------------

def test_dense_e5_prefixes_and_search(sample_metadata: list[dict[str, Any]]) -> None:
    seen_texts: list[str] = []

    def fake_embed(texts: list[str]) -> list[list[float]]:
        seen_texts.extend(texts)
        return [[0.1, 0.2, 0.3]]

    assert dense.format_e5_query("few-shot") == "query: few-shot"
    assert dense.format_e5_query("query: already prefixed") == "query: already prefixed"
    assert dense.format_e5_passage("example text") == "passage: example text"

    fake_index = _FakeFaissIndex(scores=[0.95, 0.80, 0.50], indices=[0, 2, 1])
    hits = dense.search(
        "few-shot prompting",
        k=2,
        chunking="fixed",
        embed_fn=fake_embed,
        index=fake_index,
        metadata=sample_metadata,
    )

    assert seen_texts == ["query: few-shot prompting"]
    assert [h.id for h in hits] == ["chunk-001", "chunk-003"]
    assert all(isinstance(h.text, str) for h in hits)
    assert hits[0].score == pytest.approx(0.95)


# ---------------------------------------------------------------------------
# 2. hybrid.py
# ---------------------------------------------------------------------------

def test_hybrid_rrf_fusion_and_top_20_cap(sample_metadata: list[dict[str, Any]]) -> None:
    dense_hits = [
        Chunk(id="chunk-002", text=sample_metadata[1]["text"], source="s", page=2, score=0.9, doc_id="d2"),
        Chunk(id="chunk-001", text=sample_metadata[0]["text"], source="s", page=1, score=0.8, doc_id="d1"),
    ]
    bm25_hits = [
        Chunk(id="chunk-001", text=sample_metadata[0]["text"], source="s", page=1, score=5.0, doc_id="d1"),
        Chunk(id="chunk-003", text=sample_metadata[2]["text"], source="s", page=3, score=2.0, doc_id="d3"),
    ]

    fused = hybrid.rrf_fuse(dense_hits, bm25_hits, rrf_k=60, top_k=20)
    # chunk-001 appears in both lists (rank 2 + rank 1) so it must rank first
    assert fused[0].id == "chunk-001"
    expected_score = (1.0 / (60 + 2)) + (1.0 / (60 + 1))
    assert fused[0].score == pytest.approx(expected_score)
    assert len(fused) == 3

    # Verify top_k=20 cap with 25 synthetic candidates
    many_dense = [
        Chunk(id=f"c-{i}", text=f"text {i}", source="s", page=1, score=1.0 / (i + 1), doc_id="d")
        for i in range(25)
    ]
    capped = hybrid.rrf_fuse(many_dense, [], rrf_k=60, top_k=20)
    assert len(capped) == 20


# ---------------------------------------------------------------------------
# 3. rerank.py
# ---------------------------------------------------------------------------

def test_rerank_20_to_5_with_batch_scoring() -> None:
    candidates = [
        Chunk(
            id=f"c-{i:02d}",
            text="Few-shot prompting guide" if i == 17 else f"Generic chunk {i}",
            source="s",
            page=1,
            score=0.5,
            doc_id="d",
        )
        for i in range(20)
    ]
    mock_ce = _FakeCrossEncoder()
    top5 = rerank.rerank("few-shot", candidates, top_k=5, batch_size=8, model=mock_ce)

    assert len(top5) == 5
    assert top5[0].id == "c-17"
    assert mock_ce.last_batch_size == 8


# ---------------------------------------------------------------------------
# 4. rewrite.py
# ---------------------------------------------------------------------------

def test_rewrite_en_tr_disabled_and_fallback() -> None:
    calls: list[tuple[str, str]] = []

    def ok_llm(sys_prompt: str, user_query: str) -> str:
        calls.append((sys_prompt, user_query))
        return "rewritten query"

    # English
    assert rewrite.rewrite_query("raw query", lang="en", llm_callable=ok_llm) == "rewritten query"
    assert "English" in calls[-1][0]

    # Turkish
    assert rewrite.rewrite_query("ham sorgu", lang="tr", llm_callable=ok_llm) == "rewritten query"
    assert "Türkçe" in calls[-1][0]

    # Disabled flag
    assert rewrite.rewrite_query("keep me", lang="en", enabled=False, llm_callable=ok_llm) == "keep me"

    # Error / timeout fallback
    def failing_llm(_sys: str, _q: str) -> str:
        raise TimeoutError("simulated timeout")

    assert rewrite.rewrite_query("original", lang="en", llm_callable=failing_llm) == "original"


# ---------------------------------------------------------------------------
# 5. retrieve.py
# ---------------------------------------------------------------------------

def test_retrieve_switches_and_lang_fallback(
    tmp_path: Path,
    sample_metadata: list[dict[str, Any]],
    caplog: pytest.LogCaptureFixture,
) -> None:
    # Create an 'en' index directory only, then request lang='tr' to test fallback + logging
    en_dir = tmp_path / "fixed" / "en"
    en_dir.mkdir(parents=True)
    (en_dir / "chunks.jsonl").write_text(
        "\n".join(json.dumps(r) for r in sample_metadata) + "\n",
        encoding="utf-8",
    )

    fake_index = _FakeFaissIndex(scores=[0.9, 0.7, 0.5], indices=[1, 0, 2])
    mock_ce = _FakeCrossEncoder()

    with caplog.at_level(logging.WARNING):
        results = retrieve(
            query="few-shot examples",
            k=2,
            lang="tr",
            mode="hybrid",
            rerank=True,
            rewrite=True,
            chunking="fixed",
            index_root=tmp_path,
            llm_callable=lambda _s, q: f"{q} prompt",
            embed_fn=lambda _t: [[0.1, 0.2]],
            faiss_index=fake_index,
            reranker_model=mock_ce,
        )

    assert len(results) == 2
    assert results[0].id == "chunk-001"  # reranker promotes few-shot chunk
    assert all(isinstance(c.text, str) for c in results)
    assert any("falling back to 'en'" in rec.message for rec in caplog.records)


# ---------------------------------------------------------------------------
# 6. eval/runner/eval_retrieval.py
# ---------------------------------------------------------------------------

def test_eval_retrieval_metrics_and_dry_run(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    configs = eval_retrieval.build_planned_configs()
    assert len(configs) == 8  # 4 ablations x 2 chunking strategies

    p, r, mrr = eval_retrieval.compute_metrics(["c1", "c2", "c3"], {"c2", "c4"}, k=3)
    assert p == pytest.approx(1 / 3)
    assert r == pytest.approx(0.5)
    assert mrr == pytest.approx(0.5)

    # Dry run against a tiny CSV with 1 scored case and 1 unknown case
    csv_path = tmp_path / "cases.csv"
    csv_path.write_text(
        "id,input,lang,gold_chunks\n"
        "E01,What is few-shot?,en,chunk-001\n"
        "E02,Unanswerable query,en,\n",
        encoding="utf-8",
    )
    rc = eval_retrieval.main(["--cases", str(csv_path), "--dry-run"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "Planned retrieval evaluation configurations (8 total" in out
    assert "scored=1, unknown=1" in out
