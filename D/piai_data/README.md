# PIAI data pack (data owner's guide)

Project: PIAI, an agent that turns a developer's rough idea into an improved prompt.
Brief requires 3 sources (30-40 pages PDF/Word, structured DB, external data API), a fine-tuning set, and 20+ eval cases.

## What is in this folder
| File | Covers requirement | Status |
|---|---|---|
| `piai_prompts.db` | Structured DB (raw community prompts, input only) | DONE (1,715 prompts + 12 techniques + 12 issue codes, FTS5 index) |
| `data/seed/*.csv`, `scripts/seed_db.py` | Structured DB (patterns, EN + TR) | DONE, see Step 2b |
| `sft_train/val/test.jsonl` | Fine-tuning data (320/40/40) | DONE (bootstrap set, see caveat) |
| `eval_cases.csv` | 20+ evaluation cases (25) | DRAFTED, fill expected spans after you pick PDFs |
| `fetch_model_catalog.py` | External data API | READY, you must run it (needs internet) |
| PDFs | 30-40 pages of documents | YOU collect (Step 1) |

## Step 1 - PDF/Word corpus (30-40 pages total)
Goal: ~5-8 short documents about writing good prompts, totalling 30-40 pages (the brief's range; recount at the end).
1. Pick sources (all free to read; check each one's terms, keep them for academic use only):
   - Google "Prompt Engineering" whitepaper (Lee Boonstra, 2024) - take selected chapters, not all 60+ pages.
   - Anthropic prompt-engineering docs and OpenAI prompt-engineering guide - open the page, Print > Save as PDF.
   - arXiv: "Principled Instructions Are All You Need..." (2312.16171), "Chain-of-Thought Prompting Elicits Reasoning..." (2201.11903), optionally sections of "The Prompt Report" (2406.06608).
   Verify each URL/title yourself; I could not open them from my environment.
2. Save into `data/docs/`. To trim a big PDF to chosen pages: `pip install pypdf` then
   `python -c "from pypdf import PdfReader,PdfWriter as W;r=PdfReader('in.pdf');w=W();[w.add_page(r.pages[i]) for i in range(2,12)];w.write(open('out.pdf','wb'))"`
3. Count pages: `python -c "import glob;from pypdf import PdfReader;print(sum(len(PdfReader(f).pages) for f in glob.glob('data/docs/*.pdf')))"` -> must land in 30-40.
4. Write `data/docs/sources.csv`: file, title, URL, date accessed, license/terms, pages used. (Source-integrity requirement.)
5. Prefer text-based PDFs (selectable text). Avoid scanned images.

## Step 2 - Structured DB (done)
`sqlite3 piai_prompts.db`
- `prompt_library` (id, title, prompt, category, word_count, has_role/has_format/..., quality_score 0-5). Source: open "awesome-chatgpt-prompts" collection (CC0), filtered: English, 150-1800 chars, jailbreak/explicit prompts removed, contributor names dropped.
- `techniques` (T01-T12) and `prompt_issues` (I01-I12): written by me as a synthesis, label them "authored by team" in the report.
- `model_catalog`: created when you run the API script (Step 3).
Parameterized examples (use `?` placeholders, read-only connection):
```sql
SELECT id,title,quality_score FROM prompt_library WHERE category=? AND quality_score>=? ORDER BY quality_score DESC LIMIT 3;
SELECT id,title,bm25(prompt_fts) s FROM prompt_fts WHERE prompt_fts MATCH ? ORDER BY s LIMIT 5;   -- BM25 lexical side for hybrid search
SELECT * FROM prompt_issues WHERE code=?;
```
Note `prompt_fts` gives you BM25 for the hybrid-retrieval advanced-RAG technique for free.

## Step 2b - Patterns DB (`data/patterns.db`, built from CSVs)
`data/patterns.db` is **not committed**. Rebuild it from scratch (deterministic, stdlib only):
```
python scripts/seed_db.py          # writes data/patterns.db
pytest tests/test_patterns.py
```
Seed files in `data/seed/`: `task_types` (10: bugfix, feature, refactor, testing, docs, security, review, migration, performance, devops),
`patterns` (62: 35 adapted from coding prompts with quality_score >= 3 via `source_prompt_ids`, 27 hand-written; each with template and constraints in `en` and `tr`),
`failure_modes` (14: adapted from issue codes I01-I12 plus 2 new), `pattern_failure_modes`, `pattern_techniques`, `ratings`,
and `techniques` / `prompt_issues` (kept, now with `*_tr` Turkish columns).
`ratings` is seeded only with the real source quality scores of the community prompts (rater `community_quality_score`); hand-written patterns are unrated until a human rates them.
Placeholders like `{code}` are identical in `en` and `tr`.

```python
from src.sources.patterns import query_patterns
recs = query_patterns("bugfix", "tr")   # [] for an unknown task type; ValueError for a lang other than en/tr
recs[0].id, recs[0].citation           # "PAT-BUG-01", "DB#PAT-BUG-01"
```

## Step 3 - External data API (you run it)
`python fetch_model_catalog.py openai/gpt-4o-mini`
- Calls the public OpenRouter model catalog (no key). It is a data API, not an LLM generation API, so it satisfies the brief's rule.
- Writes `model_catalog_snapshot.json` (timestamped) and fills `model_catalog` in the DB; `get_model_info()` is the live call with 8 s timeout and cached fallback; it returns `status` = live / cached / not_found / unavailable so the agent can say "unconfirmed" instead of guessing.
- I wrote this against the documented response shape but could not run it here. If a field is missing, adjust the `.get()` keys.
- Alternative: Hugging Face Hub API (`https://huggingface.co/api/models?search=...`).

## Step 4 - Fine-tuning data (done, with a caveat)
Format: chat JSONL `{"id","category","messages":[system,user,assistant]}`, ready for TRL/SFTTrainer with LoRA.
Pair = short rough idea ("prompt idea: angular directive generator") -> full community prompt. Seeded split (320/40/40) at the prompt level, no overlap.
Caveat: targets are human-written community prompts, not all with identical structure, and inputs are templated from titles. It is a valid bootstrap set. To raise quality: (a) keep only `quality_score>=4` rows, (b) hand-fix ~30-50 pairs into your exact output format (role / task / context / constraints / format), and (c) optionally have a strong LLM rewrite targets into that format and spot-check them. Record the data source, counts and seed in the report.

## Step 5 - Eval cases
`eval_cases.csv`: 25 cases (direct 6, paraphrase 6, multi-source 7, edge 6). After fixing your PDFs, fill in exact page/span in `relevant_sources`, check each `expected_answer` against your documents, and add 5-10 more. Do not reuse eval inputs in SFT or prompt tuning (keep them held out).

## Step 6 - Hand-off checklist
- [ ] PDFs 30-40 pages, `sources.csv` done
- [ ] API script ran, snapshot + timestamp saved
- [ ] DB opens, model_catalog populated
- [ ] Report data section: sources, licenses, filtering, split sizes, seed
- [ ] Tell the retrieval teammate the chunk IDs plan (stable doc/page IDs)
