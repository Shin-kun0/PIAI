## Part 3: Database — patterns, task types, failure modes, Turkish

Closes #<this issue>

### What was wrong with `piai_prompts.db`
1,715 community prompts, only 336 coding-related, 500 with quality score 0, many roleplay/image prompts, no task types, no per-task constraints, no Turkish.

### What this adds
- `data/seed/*.csv` — source of truth: `task_types` (10), `patterns` (62, EN + TR template and constraints), `failure_modes` (14) + `pattern_failure_modes`, `pattern_techniques`, `ratings`, `techniques` (12) and `prompt_issues` (12) with Turkish columns.
  - 35 patterns adapted from coding prompts with quality score >= 3 (`source_prompt_ids`); 27 hand-written.
  - Existing `techniques` / `prompt_issues` tables kept, original columns unchanged, `*_tr` columns added.
- `scripts/seed_db.py` — rebuilds `data/patterns.db` from scratch, deterministically (byte-identical on re-run), atomic replace, FK checked.
- `src/sources/patterns.py` — `query_patterns(task_type, lang) -> list[PatternRecord]`; parameterized SQL only, read-only connection; unknown task type returns `[]`; record IDs (`PAT-XXX-NN`) are citation-safe, `record.citation == "DB#PAT-XXX-NN"`.
- `tests/test_patterns.py` — 33 tests: known/unknown type, both languages, SQL-injection strings, EN/TR placeholder parity, determinism, FK rejection.
- `.gitignore` excludes `data/patterns.db`, `*.pyc`, `__pycache__`.

### Not included (by design)
SFT files and eval cases (separate work), `.pyc` files, the model-catalog script, the built `.db`.

### Not done here
The PDF items in "Done when" (text layer on every page, 35-50 pages per language, `sources.csv` with licenses) are not part of the database work and the pack contains no PDFs or `sources.csv`. They still need doing.

### Test
```
python scripts/seed_db.py && pytest tests/test_patterns.py
```
