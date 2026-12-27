# PIAI agent reference (27 Dec 2026)

## Rules for agents
- Check the code and `git status` / `git branch -a` before trusting this file.
- Don't change the model, retrieval or prompt template unless the task says so.
- Commit each change separately. Run `pytest -v` and report every failure.
- Never mark something passed if you didn't run it. Never commit tokens or the database.
- Don't invent numbers; use the tables below as written.

## Project
| Item | Value |
|---|---|
| Product | PIAI: turns a request into an agent-ready prompt (EN and TR) |
| Course | University Generative AI final project, group of 5 |
| Submission / demo | 27 Dec / 29-30 Dec |
| Cost limit | Free only, no billing |
| Repo | `PIAI` on GitHub (public) |
| Branches | Other branches were deleted on 27 Dec; verify which branch holds the latest work |
| Output sections | Role, Context, Task, Constraints, Output format, Acceptance criteria, Assumptions / Open questions |

## Stack
| Layer | Technology |
|---|---|
| UI | Streamlit 1.68.0, `app/main.py`, port 8501 |
| Runtime | Python 3.11, Windows, PowerShell |
| Model | Qwen3.5-4B + LoRA v2, `Q8_0` GGUF, Ollama name `piai-v2` |
| Model file | HF `ShinKun0/piai-qwen3.5-4b-gguf` / `piai-qwen3.5-4b-v2-q8_0.gguf` |
| Modelfile | `TEMPLATE {{ .Prompt }}`, `RENDERER qwen3.5`, `PARSER qwen3.5` |
| Retrieval | E5-base embeddings, FAISS + BM25, BGE reranker, semantic chunking |
| Speech | Web Speech API, `faster-whisper` fallback (small, CPU, int8, `models/faster-whisper-small`) |
| Storage | SQLite; passwords hashed with scrypt |
| External | GitHub API, `ddgs` web search |

## App features (as of 26 Dec, late evening)
| Feature | Status |
|---|---|
| Accounts, chat history, cookie login | Verified |
| Thinking toggle, web search, GitHub client | Verified |
| Mic | Verified in Chrome; local fallback implemented |
| Greeting replies without the model | Verified in Chrome |
| Clean chat, alert-icon modal, model defaults | Implemented |
| Loading indicator | 3-dot CSS loader |
| Custom 404 | Not supported by Streamlit |

## Data and training
| Item | Value |
|---|---|
| Corpus | Licensed EN and TR sets: DAIR.AI, Google Engineering Practices, OWASP |
| Turkish corpus | Machine-translated |
| v2 training / validation rows | 218 / 18 |
| Teacher model | `qwen3.5:9b` |
| Teacher trial (10 scenarios) | 8/10 pass at 27.45 s each; after prompt fixes 10/10 at 19.51 s |
| v1 training rows | 320 (community prompts, different template) |

## Retrieval: MRR, EN and TR combined
| Config | Fixed chunks | Semantic chunks |
|---|---:|---:|
| Dense | 0.564 | 0.562 |
| Hybrid | 0.674 | 0.657 |
| Hybrid + rerank | 0.671 | **0.772** |

Query rewrite did not change the scores.

## Held-out benchmark: 30 cases, Q8_0
| Arm | All checks passed | Cases with citations | ROUGE-L | Token-F1 |
|---|---:|---:|---:|---:|
| Base | 90.0% | 28/30 | 0.251 | 0.446 |
| v1 | 33.3% | 3/30 | 0.174 | 0.308 |
| v2, Prompt A | 100% | 0/30 | 0.291 | 0.484 |
| v2, Prompt B (chosen) | 93.3% | 18/30 | 0.297 | 0.481 |

Pass rates are after the citation validator fix.

## AI blind review: 10 cases
| Arm | Best | Weakest |
|---|---:|---:|
| v2, Prompt A | 6 | 1 |
| v2, Prompt B | 2 | 0 |
| Base | 2 | 1 |
| v1 | 0 | 8 |

## Tests (last reported, 26 Dec)
| Passed | Skipped | Failed |
|---:|---:|---:|
| 80 | 1 (`test_improve_prompt_real_integration`) | 0 |

## Limitations
- ROUGE-L and Token-F1 use 25 references written by the teacher model, which favors v2.
- v2 cites evidence less often than the base model.
- Some outputs have irrelevant evidence, leaked word limits or invented details.
- Some outputs call the shipment notice EDI X12 850; it is 856.
- Passing the validator checks format, not content.
- The blind review was by AI and not perfectly blind.
- Narrow scope: general questions can be turned into prompts.

## Open work (confirm each in the code)
| Priority | Task |
|---|---|
| 1 | README and final report (no course template for the report) |
| 2 | "How can you help me" returns a Python example; answer identity/help questions with a fixed EN/TR introduction |
| 3 | Background generation, light-mode text, left/right chat alignment |
| 4 | Sidebar: dot per chat, collapsible Pinned/Chats, name search, newest/oldest sort |
| 5 | Share chat as Markdown, smoother theme switch, contrast check |
| 6 | Live GitHub repo URL test |
| 7 | Set up the new laptop (Ollama not yet found on PATH) |
| 8 | Demo and Colab fallback |
