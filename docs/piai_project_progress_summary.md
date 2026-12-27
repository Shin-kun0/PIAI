# PIAI (Prompt Improver) — Project Progress Summary

**Date:** December 23, 2026  
**Submission Deadline:** December 27, 2026  
**Live Presentations:** December 29–30, 2026  
**Estimated Overall Completion:** **~45–50%** *(will reach ~55–60% once the currently running Colab training and Prompt 3 indexing finish)*

---

## 1. What We Accomplished Today

### A. Repo Audit & Data Integration (Prompt 1 — Completed)
* Audited the `PIAI` repository structure, shared contracts (`src/types.py`, `docs/interfaces.md`), and course rubric requirements.
* Integrated teammates' deliverables:
  * Placed the 42-page English corpus at `data/corpus/PIAI_corpus_fixed.pdf`.
  * Extracted SFT splits into `finetune/dataset/raw/` (`sft_train.jsonl`: 320 rows, `sft_val.jsonl`: 40 rows, `sft_test.jsonl`: 40 rows) and `eval/cases/eval_cases.csv` (25 rows).
* Created and executed `finetune/dataset/prepare_sft.py`:
  * Converted all splits into clean Unsloth/Qwen chat JSONL under `finetune/dataset/ready/{train,val,test}.jsonl`.
  * Verified **0 exact duplicates** and **0 overlap** with `eval_cases.csv`.
  * Measured token lengths (max **602 tokens**), confirming `MAX_SEQ_LENGTH = 1024` fits 100% of examples with zero truncation.

### B. Production Fine-Tuning Pipeline (Prompt 2 — Running on Colab T4)
* Upgraded `finetune/smoke_test.ipynb` into `finetune/train.ipynb` while preserving all working T4 FP16 guards (`unsloth/Qwen3.5-4B`, `load_in_4bit=False`, `dtype=torch.float16`, `UNSLOTH_FP16_INIT_SCALE=8192`, `enable_thinking=False`).
* Configured 3-epoch LoRA training (`r=16`, `alpha=16`, `lr=2e-4`, effective batch size `4`, `seed=3407`) with periodic validation (`eval_steps=20`), best-checkpoint loading, `loss_log.csv` + `loss_curve.png` generation, private Hugging Face backup (`piai-qwen35-4b-lora`), `q8_0` GGUF export, Google Drive artifact backup, and a 40-row **Base vs. Tuned** held-out evaluation cell.
* Uploaded `finetune/train.ipynb` to Google Colab and started the T4 training run *(currently in progress)*.

### C. PDF Ingestion, Dual Chunking & Indexing (Prompt 3 — Running in Antigravity)
* Reviewed and approved Antigravity's implementation plan for `src/ingest/`:
  * `loader.py`: 42-page `pypdf` extraction with footer stripping and 1-based page/title preservation.
  * `chunkers.py`: Two comparable strategies — **Fixed-token window** (`400` tokens, `80` overlap) and **Section/page-aware** (`512` max tokens, `50` overlap) — emitting contract-compliant `Chunk` objects and `manifest.json`.
  * `indexer.py`: Multilingual embeddings (`intfloat/multilingual-e5-base`, `"passage: "` prefix, L2-normalized) + **FAISS** (`IndexFlatIP`) + **BM25** (`BM25Okapi`) with a shared `tokenize_for_bm25` helper that preserves code identifiers (`query_patterns`, `D1`, `DB1`, `API1`).
  * `tests/test_ingest.py`: Offline unit tests + live index build for both strategies under `data/indexes/`.
* Currently executing in Antigravity *(no errors reported so far)*.

### D. Team Coordination & Git Fix
* Fixed local Git commit attribution in `PIAI` (`user.name = "Shin-kun0"` and GitHub noreply email `167022624+Shin-kun0@users.noreply.github.com`) and resolved the `GH007` private-email push block.
* Created a 1-page **Turkish Data Handoff Brief** PDF (`piai_turkish_data_handoff.html`) for the data teammate detailing the exact JSONL schema, row counts (60–100 train, 10–15 val/test), and leakage rules needed for bilingual Turkish + English fine-tuning.

---

## 2. Project Status by Rubric Component

| Component | Status | Est. Progress |
| :--- | :--- | :---: |
| **Data Sources** (42-page PDF, SQLite pattern DB, GitHub API) | PDF & SQLite DB integrated; GitHub API client pending | ~75% |
| **Chunking & Indexing** (2 strategies + embeddings + FAISS/BM25) | Prompt 3 running in Antigravity | ~85% *(100% on completion)* |
| **Fine-Tuning** (LoRA training, curves, GGUF export, base-vs-tuned eval) | `train.ipynb` running on Colab T4 | ~70% *(100% on completion)* |
| **Retrieval, Reranking & 2 Advanced RAG Techniques** | Deferred to **Prompt 4** (Hybrid RRF + Reranker + EN/TR Query Rewriting) | ~10% |
| **Prompt Engineering (Prompt A vs. B) & `pipeline.py` Wiring** | Pending (`src/prompts/` and `src/rag/pipeline.py` still stubs) | ~15% |
| **Evaluation Suite, UI Integration & 5–8 Page Report** | `eval_cases.csv` ready; retrieval/end-to-end runners & report pending | ~20% |

---

## 3. Next Steps When You Resume

1. **Collect Colab `train.ipynb` Outputs:** Save `loss_log.csv`, `loss_curve.png`, `eval_base_vs_tuned.jsonl`, the private HF adapter link, and the `.gguf` file.
2. **Verify Prompt 3 Completion:** Confirm `pytest tests/test_ingest.py` passed and both `data/indexes/fixed_token/` and `data/indexes/section_aware/` were built.
3. **Execute Prompt 4 (Plan-First in Antigravity):** Implement Dense baseline, Hybrid Search (Dense + BM25 RRF), Cross-Encoder Reranking (`BAAI/bge-reranker-v2-m3`), EN/TR Query Rewriting, and `eval/runner/eval_retrieval.py`.
4. **Optional Bilingual Retrain:** Once your teammate sends the Turkish SFT rows, append them to `finetune/dataset/ready/` and re-run `train.ipynb` on Colab.
5. **Final Wiring & Report:** Wire `src/prompts/` (Prompt A vs. Prompt B) + `src/rag/pipeline.py`, connect with your teammates' UI, and compile the 5–8 page technical report with all ablation tables and loss curves before **December 27**.