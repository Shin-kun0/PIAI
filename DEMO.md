# PIAI — Prompt Improver Demo Guide (`DEMO.md`)

## 1. Prerequisites & Setup

1. **Python environment & dependencies:**
   ```bash
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   ```
2. **Seed the SQLite `prompt_techniques` database:**
   ```bash
   python scripts/seed_techniques_db.py
   ```
   This deterministically creates `data/prompt_techniques.db` with 12 EN/TR prompt-engineering technique records across `coding`, `analysis`, and `general` task types.
3. **Ensure Ollama is running with `piai-v2`:**
   ```bash
   ollama list   # expects piai-v2:latest
   ```
4. **Launch the Streamlit app:**
   ```bash
   streamlit run app/main.py
   ```
5. **Run the test suite:**
   ```bash
   pytest -v
   ```

---

## 2. Live Demo Walkthrough

1. **Sign in / Sign up** — Per-user SQLite account isolation (`app/.accounts/accounts.db`, `scrypt` password hashing).
2. **Small-talk bypass** — Send `"tthanks man"`, `"good job"`, or `"teşekkürler iyi günler"`. PIAI replies immediately by type and language without calling Ollama or overwriting the Generated Prompt.
3. **Real prompt improvement (EN & TR)** — Send a rough coding or analysis request (e.g. `"Write a Python function to parse CSV logs and detect anomalies."`). PIAI runs:
   - Query rewriting (`rewrite=True` in `src/rag/pipeline.py`)
   - Hybrid retrieval (`intfloat/multilingual-e5-base` + BM25) + cross-encoder reranking (`BAAI/bge-reranker-v2-m3`) → `[D#]`
   - SQLite `prompt_techniques` lookup filtered by `(task_type, lang)` → `[DB#]`
   - Optional GitHub repo metadata (`src/sources/github_client.py`) and DuckDuckGo web search → `[API#]`
   - Prompt-injection scan (`src/safety/injection.py`) + 7-header output validation (`src/safety/validator.py`) with 1-time repair retry.
4. **Copy & Edit** — Click **Copy prompt** directly under any agent response in chat, or click the header **Generated Prompt** icon to edit the full prompt in place and download as `.md` or `.txt`.

---

## 3. Verified Evidence & Evaluation Artifacts

All artifacts below were generated from real runs (no fabricated numbers):

- **Top-5 Before vs. After Reranking:** [`eval/results/rerank_before_after.md`](eval/results/rerank_before_after.md)
  - Query: `"How to prevent prompt injection in RAG systems?"` (`hybrid`, `fixed`, `en`).
  - Reranking with `BAAI/bge-reranker-v2-m3` promoted OWASP and defense chunks (`en-fixed-0054` @ `0.5847`, `en-fixed-0102` @ `0.3473`, `en-fixed-0120` @ `0.3329`).
- **Query Rewriting Before vs. After:** [`eval/results/rewrite_before_after.md`](eval/results/rewrite_before_after.md)
  - Original: `"make my prompt safer against untrusted retrieved docs"` (top-1 BM25: `en-fixed-0120`, `9.4534`).
  - Rewritten by `piai-v2`: `"Restrict retrieval to trusted sources and validate all extracted content before processing."` (top-1 BM25: `en-fixed-0116`, `22.3898`).
- **Good vs. Failed Real Outputs (`piai-v2:q8_0`, held-out eval):** [`eval/results/good_and_failed_outputs.md`](eval/results/good_and_failed_outputs.md)
  - Good: `sc2_281` (`all_valid=True`, `errors=[]`).
  - Failed: `sc2_294` (`all_valid=False`, recorded validation errors from `eval/results/heldout_e2e_runs.jsonl`).
- **Multi-Source Citation Demo (`[D#]`, `[DB#]`, `[API#]`):** [`eval/results/demo_all_citations.md`](eval/results/demo_all_citations.md)
  - Evidence pack populated with `['D1'..'D5', 'DB1', 'DB2', 'API1']` (`tiangolo/fastapi`).
- **5-Request Real Latency Benchmark (`piai-v2`):** [`eval/results/latency_5_requests.md`](eval/results/latency_5_requests.md)
  - Latencies: `22.01s`, `21.13s`, `39.72s`, `30.53s`, `69.43s` → **Median: `30.53s`**.
- **Held-out End-to-End Summary (`N=30`):** [`eval/results/heldout_e2e_summary.md`](eval/results/heldout_e2e_summary.md)
  - `v2_prompt_b` (`piai-v2:q8_0`): `96.67%` all-valid (`29/30`), `100%` headers, `100%` citations, `100%` language.
