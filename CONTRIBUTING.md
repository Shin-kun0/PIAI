# Contributing to Prompt Improver (`PIAI`)

## Branch Rules

1. **Branch from `dev`**: Always create feature/fix branches from an up-to-date `dev` branch (e.g., `feat/<short-topic>` or `fix/<short-topic>`).
2. **PR into `dev`**: All Pull Requests must target `dev` (never `main` directly).
3. **Small PRs**: Keep each PR tightly scoped to a single task or feature so reviews stay fast and clear.
4. **No direct pushes to `main` or `dev`**: Both `main` and `dev` are protected branches; all changes enter via reviewed PRs.
5. **Merge `dev` daily**: Pull and merge the latest `dev` into your active working branch at least once per day to prevent drift and large merge conflicts.

## Folder Ownership

Each contributor owns specific folders and reviews changes touching them.

| Folder | Scope | Owner |
| --- | --- | --- |
| `app/` | UI | TODO: assign |
| `src/ingest/` | Extraction, chunking, index | TODO: assign |
| `src/retrieval/` | Embeddings, hybrid search, rerank | TODO: assign |
| `src/rag/` | Rewrite, routing, evidence pack, generation | TODO: assign |
| `src/prompts/` | Prompt configs A/B | TODO: assign |
| `src/safety/` | Injection defense, validation | TODO: assign |
| `src/sources/` | SQLite access, GitHub client | TODO: assign |
| `src/llm/` | OpenAI-compatible client | TODO: assign |
| `finetune/` | Dataset, training, export | TODO: assign |
| `eval/cases/` | Questions, gold answers, labels | TODO: assign |
| `eval/runner/` | Metrics scripts, result tables | TODO: assign |
| `data/` | Docs and seed data | TODO: assign |
| `tests/` | Automated test suite | TODO: assign |
| `docs/` | `interfaces.md`, report notes | TODO: assign |

## Shared Files Policy

The following files are shared across the team:

- `src/types.py`
- `docs/interfaces.md`
- `requirements.txt`
- `.env.example`
- `.gitignore`
- `README.md`
- `CONTRIBUTING.md`
- `.github/pull_request_template.md`

**Rule:** Shared files may only be changed via a PR explicitly reviewed and approved by the **project lead**. Do not bundle unrelated shared-file edits inside feature PRs.

## Local Checks Before Opening a PR

- Confirm no secrets or `.env` files are staged (`git status`).
- Run tests in a clean virtual environment (`pytest`).
- Complete every item in `.github/pull_request_template.md`.
