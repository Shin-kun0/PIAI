# Prompt Improver

Repository: `PIAI` | Target Environment: Python 3.11 on Windows (PowerShell)

## Setup

TODO: Document prerequisites (Python 3.11, PowerShell), virtual environment creation (`py -m venv .venv; .\.venv\Scripts\Activate.ps1`), dependency installation (`pip install -r requirements.txt`), and copying `.env.example` to `.env`.

## Run

TODO: Document how to invoke the full prompt improvement pipeline (`src/rag/`).

### Run the UI

1. Install dependencies in your virtual environment:
   ```powershell
   pip install -r requirements.txt
   ```
2. Make sure Ollama is running (`ollama serve`) with `qwen3.5:4b` (base) and `piai-tuned` (tuned) available (`ollama list`).
3. Optional: copy `.env.example` to `.env` to override `LLM_BASE_URL` (defaults to `http://localhost:11434/v1`), `LLM_API_KEY`, or `LLM_MODEL`.
4. Launch the Streamlit chat UI:
   ```powershell
   streamlit run app/main.py
   ```

## Rebuild DB and index

TODO: Document how to seed/rebuild the SQLite pattern database (`data/` + `src/sources/`) and re-run document ingestion and vector indexing (`src/ingest/`).

## LLM modes A/B/C

TODO: Document the three LLM execution modes (Mode A, Mode B, Mode C), how they map to `.env` settings and prompt configs (`src/prompts/`), and switching between base and fine-tuned models.

## Evaluation

TODO: Document how to run the evaluation suite (`eval/cases/`, `eval/runner/`), interpret metrics, and record result tables.

## Reproducibility

- **Model revisions**: TODO: Record exact base model IDs, fine-tuned checkpoint revisions, embedding model revisions, and reranker revisions.
- **Seeds**: TODO: Record deterministic RNG seeds used across sampling, splitting, training, and evaluation.
- **Dataset versions**: TODO: Record versions/hashes of prompt pattern seed data, ingested corpus documents, fine-tuning datasets, and evaluation case sets.
- **Index settings**: TODO: Record chunk size, chunk overlap, tokenizer, embedding dimension, distance metric, hybrid search weights, and reranker top-k settings..
