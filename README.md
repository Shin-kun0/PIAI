# PIAI — Prompt Improver

PIAI turns a rough user request into a structured, agent-ready prompt in **English (`en`)** and **Turkish (`tr`)**. Built as a university Generative AI final project, it combines hybrid retrieval-augmented generation (RAG), a fine-tuned local Qwen3.5-4B model served via Ollama, output validation, and a Streamlit chat interface.

Every generated prompt is structured into seven sections:

- `Role`
- `Context`
- `Task`
- `Constraints`
- `Output format`
- `Acceptance criteria`
- `Assumptions / Open questions`

---

## 1. Main Features

- **Bilingual prompt improvement (EN & TR):** Detects or lets you select English or Turkish and generates structured agent-ready prompts in the target language.
- **Accounts, chat history, and cookie login:** Local SQLite user accounts with `scrypt` password hashing, persistent chat history, pinned chats, rename/delete, and session-token cookie login (`app/accounts_db.py`, `app/main.py`).
- **Thinking toggle:** Optional model reasoning mode via Ollama's native `/api/chat` `think` flag; reasoning traces (`<think>...</think>`) are stripped before validation and display (`src/rag/pipeline.py`).
- **Web search & GitHub repository context:** Optional web search via `ddgs` (`src/sources/web_search.py`) and GitHub REST API repository context fetching for public repos (`src/sources/github_client.py`).
- **Voice input (mic):** Browser Web Speech API with a local `faster-whisper` fallback (`small`, CPU, `int8`) when needed (`app/whisper_stt.py`).
- **Greeting fast-path:** Pure EN/TR greetings are answered directly without invoking the LLM.
- **UI polish:** Clean chat layout, alert-icon disclaimer modal, 3-dot CSS loading indicator, dark/light/system theme toggle, and file upload context extraction.

---

## 2. Architecture

| Layer | Implementation | Key Paths |
|---|---|---|
| **UI** | Streamlit chat app (port `8501`) with custom CSS theme, sidebar chat manager, composer, and speech-to-text fallback | `app/main.py`, `app/backend.py`, `app/theme.py`, `app/chat_composer.py`, `app/sidebar_chats.py`, `app/whisper_stt.py`, `.streamlit/config.toml` |
| **Retrieval** | Language-separated (`en` / `tr`) semantic and fixed chunking; `intfloat/multilingual-e5-base` dense FAISS (`IndexFlatIP`) + `rank-bm25` (`BM25Okapi`) hybrid retrieval + `BAAI/bge-reranker-v2-m3` cross-encoder reranking | `src/ingest/pipeline.py`, `src/retrieval/dense.py`, `src/retrieval/hybrid.py`, `src/retrieval/rerank.py`, `src/retrieval/retrieve.py` |
| **External Sources** | Optional GitHub REST API client (`https://api.github.com`), `ddgs` web search, and pattern store | `src/sources/github_client.py`, `src/sources/web_search.py`, `src/sources/sqlite_store.py` |
| **Model** | Qwen3.5-4B + LoRA v2 quantized to `Q8_0` GGUF, served locally via Ollama as `piai-v2` (OpenAI-compatible client in `src/llm/client.py` + native `/api/chat` in `src/rag/pipeline.py`) | `Modelfile`, `src/llm/client.py`, `src/rag/pipeline.py`, `src/prompts/config_a.py`, `src/prompts/config_b.py` |
| **Validator & Safety** | Checks required headers, citation validity/coverage (`[D#]`, `[DB#]`, `[API#]`), language match, leaked internal meta-terms, and prompt-injection handling | `src/safety/validator.py`, `src/safety/injection.py`, `src/rag/evidence.py` |
| **Storage** | Local SQLite database (`app/.accounts/accounts.db`) for users, settings, chats, and messages; passwords hashed with `hashlib.scrypt` + random 16-byte salt | `app/accounts_db.py`, `app/history_store.py`, `app/ui_prefs.py` |

---

## 3. Setup on Windows (PowerShell)

Target environment: **Python 3.11** on **Windows (PowerShell)** with **Ollama** installed locally.

### 3.1 Clone and create a virtual environment

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 3.2 Configure environment variables (optional)

Copy `.env.example` to `.env` if you want to override defaults (`LLM_BASE_URL` defaults to `http://localhost:11434/v1`, `LLM_MODEL` defaults to `piai-v2` in `app/backend.py`, `GITHUB_TOKEN` is optional for higher GitHub API rate limits):

```powershell
Copy-Item .env.example .env
```

Never commit `.env`, tokens, or `app/.accounts/accounts.db`.

### 3.3 Install Ollama and download the fine-tuned model

1. Install Ollama for Windows and ensure `ollama` is on your `PATH`, then start the server (if not already running):
   ```powershell
   ollama serve
   ```
2. Download the `Q8_0` GGUF model from Hugging Face repository `ShinKun0/piai-qwen3.5-4b-gguf` (`piai-qwen3.5-4b-v2-q8_0.gguf`) into `./models/` (matching `FROM ./models/piai-qwen3.5-4b-v2-q8_0.gguf` in `Modelfile`):
   ```powershell
   hf download ShinKun0/piai-qwen3.5-4b-gguf piai-qwen3.5-4b-v2-q8_0.gguf --local-dir models
   ```
3. Verify the root `Modelfile` contains:
   ```text
   FROM ./models/piai-qwen3.5-4b-v2-q8_0.gguf
   TEMPLATE {{ .Prompt }}
   RENDERER qwen3.5
   PARSER qwen3.5
   ```
4. Register the model in Ollama as `piai-v2`:
   ```powershell
   ollama create piai-v2 -f Modelfile
   ollama list
   ```

### 3.4 Build or rebuild retrieval indexes

Pre-built index directories live under `data/indexes/{fixed,semantic}/{en,tr}/`. To rebuild all FAISS and BM25 indexes from `data/corpus/corpus_en.pdf` and `data/corpus/corpus_tr.pdf` using `intfloat/multilingual-e5-base`:

```powershell
python -m src.ingest.pipeline
```

### 3.5 Local speech-to-text fallback model (optional)

`app/whisper_stt.py` uses `faster-whisper` (`small`, CPU, `int8`).
- If `models/faster-whisper-small/model.bin` exists locally, it loads offline with `local_files_only=True`.
- Otherwise, `faster-whisper` downloads the `small` model automatically on first fallback use.

---

## 4. Running the App and Tests

### Run the Streamlit app

With your virtual environment activated and Ollama serving `piai-v2`:

```powershell
streamlit run app/main.py
```

By default, Streamlit serves the UI on `http://localhost:8501`.

### Run the test suite

```powershell
pytest -v
```

- `pytest.ini` configures `testpaths = tests` and `pythonpath = .`.
- Integration tests marked `@pytest.mark.integration` (such as `test_improve_prompt_real_integration`) require real indexes and a live LLM endpoint and are skipped by default when not configured.
- Last reported full test run (26 Dec 2026): **80 passed, 1 skipped (`test_improve_prompt_real_integration`), 0 failed**.

---

## 5. Data Sources, Fine-Tuning, and Evaluation

### 5.1 Corpus and Licenses

The retrieval corpus (`data/corpus/corpus_en.pdf`, `data/corpus/corpus_tr.pdf`, tracked in `data/corpus/sources.csv`) is built from three open-licensed sources:

| Source | License | Pinned Commit |
|---|---|---|
| [DAIR.AI Prompt Engineering Guide](https://github.com/dair-ai/Prompt-Engineering-Guide) | MIT | `57673726396dd94acb23bdb1e67f27c78ee85a8e` |
| [Google Engineering Practices](https://github.com/google/eng-practices) | CC BY 3.0 | `3bb3ec25b3b0199f4940b1aa75f0ac5c5753301c` |
| [OWASP LLM Prompt Injection Prevention Cheat Sheet](https://github.com/OWASP/CheatSheetSeries) | CC BY-SA 4.0 | `d815ee3f4a366c384fc1eea0d0cc4871e68a18d4` |

The Turkish corpus (`corpus_tr.pdf`) is machine-translated from the English corpus.

### 5.2 Fine-Tuning

- **Base model:** `Qwen3.5-4B` (16-bit LoRA via Unsloth; notebooks in `finetune/train.ipynb`, `finetune/dataset_factory.ipynb`, `finetune/smoke_test.ipynb`).
- **v2 dataset:** 218 training rows / 18 validation rows (`finetune/dataset/ready/`).
- **Teacher model:** `qwen3.5:9b` (10-scenario teacher trial: 8/10 pass at 27.45 s each; after prompt fixes, 10/10 at 19.51 s).
- **v1 dataset (earlier iteration):** 320 training rows from community prompts with a different template.

### 5.3 Evaluation Results

#### Retrieval: MRR (EN and TR combined)

| Config | Fixed chunks | Semantic chunks |
|---|---:|---:|
| Dense | 0.564 | 0.562 |
| Hybrid | 0.674 | 0.657 |
| Hybrid + rerank | 0.671 | **0.772** |

Query rewrite did not change the scores.

#### Held-out Benchmark: 30 cases, `Q8_0`

| Arm | All checks passed | Cases with citations | ROUGE-L | Token-F1 |
|---|---:|---:|---:|---:|
| Base | 90.0% | 28/30 | 0.251 | 0.446 |
| v1 | 33.3% | 3/30 | 0.174 | 0.308 |
| v2, Prompt A | 100% | 0/30 | 0.291 | 0.484 |
| v2, Prompt B (chosen) | 93.3% | 18/30 | 0.297 | 0.481 |

Pass rates are after the citation validator fix.

#### AI Blind Review: 10 cases

| Arm | Best | Weakest |
|---|---:|---:|
| v2, Prompt A | 6 | 1 |
| v2, Prompt B | 2 | 0 |
| Base | 2 | 1 |
| v1 | 0 | 8 |

---

## 6. Limitations

- **Teacher-biased reference metrics:** ROUGE-L and Token-F1 use 25 references written by the teacher model (`qwen3.5:9b`), which favors v2.
- **Lower citation rate in v2:** v2 cites retrieved evidence less often than the base model (18/30 vs. 28/30 on the held-out benchmark).
- **Content quality artifacts:** Some outputs include irrelevant evidence, leaked word limits, or invented details.
- **Domain terminology error:** Some outputs refer to the shipment notice as EDI X12 `850`; the correct code is `856`.
- **Format vs. content validation:** Passing the validator verifies structure and formatting rules, not factual accuracy or content quality.
- **AI blind review limits:** The 10-case blind review was conducted by AI and was not perfectly blind.
- **Narrow scope:** PIAI is designed to rewrite requests into structured prompts; general conversational questions can still be turned into prompts rather than answered directly.
- **Custom 404 pages:** Not supported by Streamlit.

---

## 7. Project Structure

```text
PIAI/
├── .streamlit/
│   └── config.toml                # Streamlit dark theme and client config
├── app/
│   ├── main.py                    # Streamlit chat UI entry point
│   ├── backend.py                 # Bridge between UI and src/rag/pipeline.py
│   ├── accounts_db.py             # SQLite accounts, sessions, settings, chats
│   ├── history_store.py           # Chat history persistence helpers
│   ├── chat_composer.py           # Chat input composer component
│   ├── sidebar_chats.py           # Sidebar chat list component
│   ├── theme.py                   # Dark/light/system theme CSS
│   ├── ui_prefs.py                # Local UI preference persistence
│   ├── lang_detect.py             # EN/TR language detection
│   ├── whisper_stt.py             # faster-whisper local speech-to-text fallback
│   ├── dot_grid.py                # Background dot-grid component
│   └── assets/                    # UI SVG assets
├── data/
│   ├── corpus/                    # corpus_en.pdf, corpus_tr.pdf, sources.csv
│   └── indexes/                   # FAISS + BM25 indexes (fixed/semantic × en/tr)
├── docs/                          # Interface specs and project notes
├── eval/
│   ├── cases/                     # eval_cases.csv, heldout_references.jsonl
│   ├── results/                   # Benchmark summaries and blind review files
│   └── runner/                    # eval_retrieval.py, eval_end_to_end.py
├── finetune/
│   ├── dataset/                   # Scenario generation, validation, SFT splits
│   ├── dataset_factory.ipynb      # Synthetic dataset generation notebook
│   ├── train.ipynb                # LoRA fine-tuning notebook
│   ├── smoke_test.ipynb           # T4 smoke test notebook
│   └── README.md                  # Fine-tuning T4 notes
├── src/
│   ├── ingest/pipeline.py         # PDF extraction, chunking, FAISS + BM25 build
│   ├── llm/client.py              # OpenAI-compatible Ollama LLM client
│   ├── prompts/                   # Prompt templates (config_a.py, config_b.py)
│   ├── rag/                       # End-to-end RAG pipeline and evidence builder
│   ├── retrieval/                 # Dense, hybrid, rerank, rewrite, retrieve
│   ├── safety/                    # Output validator and injection handling
│   ├── sources/                   # GitHub API, ddgs web search, SQLite store
│   └── types.py                   # Shared dataclasses
├── tests/                         # Pytest unit and UI test suite
├── Modelfile                      # Ollama Modelfile for piai-v2
├── pytest.ini                     # Pytest configuration
├── requirements.txt               # Python dependencies
├── .env.example                   # Example environment variables
└── README.md
```
