# Interfaces & Data Contracts

This document specifies the shared dataclasses in `src/types.py` and the core module function signatures used across **Prompt Improver** (`PIAI`).

> **Shared Contract Rule:** Changes to `src/types.py` or this file require a PR reviewed by the project lead (see `CONTRIBUTING.md`).

---

## Evidence ID Conventions

Every evidence source assembled into an `EvidencePack` is assigned a deterministic prefix-numbered ID for grounded citations:

| Prefix | Source | Origin Function | Example IDs |
| --- | --- | --- | --- |
| `D#` | Retrieved document chunks (corpus or user uploads) | `retrieve(...)` | `D1`, `D2`, `D3` |
| `DB#` | Prompt-engineering pattern records from SQLite | `query_patterns(...)` | `DB1`, `DB2` |
| `API#` | GitHub repository context fetched via API | `fetch_repo_context(...)` | `API1` |

---

## Dataclasses (`src/types.py`)

### `Chunk`

Represents a single retrieved text chunk from the indexed corpus or an uploaded session file.

| Field | Type | Description |
| --- | --- | --- |
| `id` | `str` | Unique chunk identifier in the index. |
| `text` | `str` | Extracted chunk text content. |
| `source` | `str` | File path, document title, or URI of the source document. |
| `page` | `int \| None` | 1-based page number if applicable, else `None`. |
| `score` | `float` | Retrieval or reranker relevance score. |
| `doc_id` | `str` | Parent document identifier. |

### `PatternRecord`

Represents a structured prompt-engineering pattern stored in the SQLite pattern database.

| Field | Type | Description |
| --- | --- | --- |
| `id` | `str` | Unique pattern identifier (e.g., `pat-001`). |
| `name` | `str` | Human-readable pattern name. |
| `task_type` | `str` | Task category (e.g., `general`, `coding`, `analysis`). |
| `lang` | `str` | ISO language code (e.g., `en`, `ar`). |
| `template` | `str` | Reusable prompt structure or instruction template. |
| `description` | `str` | Guidance on when and why to apply the pattern. |
| `example` | `str` | Optional short usage example (default `""`). |
| `tags` | `list[str]` | Optional searchable tags (default `[]`). |

### `RepoContext`

Represents repository metadata fetched from GitHub, including fetch timestamp and optional error state.

| Field | Type | Description |
| --- | --- | --- |
| `owner` | `str` | GitHub repository owner or organization (default `""`). |
| `repo` | `str` | GitHub repository name (default `""`). |
| `description` | `str` | Repository summary description (default `""`). |
| `default_branch` | `str` | Default branch name, e.g., `main` (default `""`). |
| `languages` | `list[str]` | Primary programming languages detected (default `[]`). |
| `readme_excerpt` | `str` | Truncated README excerpt for grounding (default `""`). |
| `key_files` | `list[str]` | Selected repository file paths (default `[]`). |
| `url` | `str` | Canonical repository URL (default `""`). |
| `fetched_at` | `str` | ISO-8601 UTC timestamp when the context was fetched (default `""`). |
| `error` | `str \| None` | Error description when fetching fails (e.g., private repo / 403 / 404); `None` on success. |

### `EvidenceItem`

Normalized single entry inside an `EvidencePack`.

| Field | Type | Description |
| --- | --- | --- |
| `id` | `str` | Assigned evidence ID (`D#`, `DB#`, or `API#`). |
| `source_type` | `str` | One of `"doc"`, `"db"`, or `"api"`. |
| `label` | `str` | Short human-readable citation label. |
| `content` | `str` | Grounding text excerpt used during prompt generation. |
| `metadata` | `dict[str, str]` | Auxiliary metadata (source, page, doc_id, URL, fetched_at, etc.). |

### `EvidencePack`

Aggregated, citation-indexed evidence bundle combining document chunks (`D#`), SQLite patterns (`DB#`), and GitHub context (`API#`).

| Field | Type | Description |
| --- | --- | --- |
| `items` | `dict[str, EvidenceItem]` | Ordered mapping from evidence ID (`D1`, `DB1`, `API1`, ...) to `EvidenceItem`. |
| `chunks` | `list[Chunk]` | Original `Chunk` objects included in the pack. |
| `records` | `list[PatternRecord]` | Original `PatternRecord` objects included in the pack. |
| `repo_context` | `RepoContext \| None` | Original `RepoContext` passed to the pack builder. |
| `warnings` | `list[str]` | Non-fatal issues (e.g., private-repo fetch errors) to surface as limitations. |

Helper methods:
- `ids() -> list[str]`: Returns ordered list of all assigned evidence IDs (`["D1", ..., "DB1", ..., "API1"]`).
- `citations() -> dict[str, str]`: Returns `{evidence_id: "<label> — <content>"}` for inclusion in `ImprovedPrompt.evidence`.

### `ImprovedPrompt`

Structured output returned by `improve_prompt(...)`.

| Field | Type | Description |
| --- | --- | --- |
| `role` | `str` | Recommended system persona and domain expertise. |
| `context` | `str` | Grounded background context referencing evidence IDs. |
| `task` | `str` | Clear, actionable task statement refined from the user request. |
| `constraints` | `list[str]` | Explicit guardrails, scope limits, and grounding rules. |
| `output_format` | `str` | Target structure/schema for the downstream LLM response. |
| `acceptance_criteria` | `list[str]` | Verifiable checklist defining a successful response. |
| `assumptions` | `list[str]` | Explicit assumptions filling ambiguities in the raw request. |
| `evidence` | `dict[str, str]` | Mapping from evidence ID (`D#`, `DB#`, `API#`) to source citation summary. |
| `limitations` | `list[str]` | Known caveats, missing information, stub notices, or source fetch errors. |

---

## Function Signatures

### 1. `retrieve`

- **Module:** `src/retrieval/retriever.py` (re-exported in `src/retrieval/__init__.py`)
- **Signature:**
  ```python
  def retrieve(
      query: str,
      k: int,
      lang: str,
      session_id: str | None = None,
  ) -> list[Chunk]: ...
  ```
- **Description:** Performs hybrid retrieval + reranking over the indexed knowledge base and optional user-uploaded session documents (`session_id`), returning up to `k` ranked `Chunk` objects.
- **Stub behavior:** Returns realistic static `Chunk` objects (and an extra mock upload chunk when `session_id` is supplied), sliced to `k`.

### 2. `query_patterns`

- **Module:** `src/sources/sqlite_store.py` (re-exported in `src/sources/__init__.py`)
- **Signature:**
  ```python
  def query_patterns(task_type: str, lang: str) -> list[PatternRecord]: ...
  ```
- **Description:** Queries the SQLite prompt-pattern store for reusable prompt engineering patterns matching `task_type` and `lang`.
- **Stub behavior:** Returns realistic fake `PatternRecord` objects matching `task_type` (with fallback to general patterns) tagged with `lang`.

### 3. `fetch_repo_context`

- **Module:** `src/sources/github_client.py` (re-exported in `src/sources/__init__.py`)
- **Signature:**
  ```python
  def fetch_repo_context(owner: str, repo: str) -> RepoContext: ...
  ```
- **Description:** Fetches repository metadata and README summary from GitHub for `owner/repo`. Always populates `fetched_at` (ISO-8601 UTC). On failure (private repository, missing token, 404/403), returns `RepoContext` with a descriptive `error` message instead of raising.
- **Stub behavior:**
  - **Private-repo error case:** If `"private"` appears in `owner` or `repo` (case-insensitive), returns `RepoContext` with `error` set to a realistic 403/404 private-repository error message.
  - **Normal case:** Returns a realistic `RepoContext` with `error=None`, languages, key files, and README excerpt.

### 4. `build_evidence_pack`

- **Module:** `src/rag/evidence.py` (re-exported in `src/rag/__init__.py`)
- **Signature:**
  ```python
  def build_evidence_pack(
      chunks: list[Chunk],
      records: list[PatternRecord],
      repo_context: RepoContext | None,
  ) -> EvidencePack: ...
  ```
- **Description:** Combines retrieved `Chunk`s (`D1..Dn`), SQLite `PatternRecord`s (`DB1..DBm`), and GitHub `RepoContext` (`API1`) into a unified `EvidencePack`. If `repo_context` has a non-empty `error`, `API1` is omitted and the error is recorded in `EvidencePack.warnings`.

### 5. `improve_prompt`

- **Module:** `src/rag/pipeline.py` (re-exported in `src/rag/__init__.py`)
- **Signature:**
  ```python
  def improve_prompt(
      request: str,
      lang: str,
      uploads: list[str] | None = None,
      repo_url: str | None = None,
      model: str = "base",
  ) -> ImprovedPrompt: ...
  ```
- **Description:** End-to-end orchestration entry point. Runs query routing/retrieval (`retrieve`), pattern lookup (`query_patterns`), repository context fetching (`fetch_repo_context`), evidence assembly (`build_evidence_pack`), and structured prompt generation (`ImprovedPrompt`).
- **Stub behavior:** Calls all four downstream stub functions end-to-end (falling back to a stub repository when `repo_url` is `None` so `API1` is exercised in smoke tests) and returns a fully populated `ImprovedPrompt` citing `D1`, `DB1`, and `API1` (or surfacing `repo_context.error` in `limitations` when the repo cannot be accessed).
