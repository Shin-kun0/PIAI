"""Prompt-pattern source backed by data/patterns.db (built by scripts/seed_db.py)."""
from __future__ import annotations

import os
import sqlite3
from dataclasses import dataclass
from pathlib import Path

SUPPORTED_LANGS = ("en", "tr")
DEFAULT_DB = Path(__file__).resolve().parents[2] / "data" / "patterns.db"


@dataclass(frozen=True)
class PatternRecord:
    """One prompt pattern in a single language.

    `id` is stable (e.g. "PAT-BUG-01") and is used as the citation key: `citation` is "DB#PAT-BUG-01".
    """

    id: str
    task_type: str
    lang: str
    title: str
    template: str
    constraints: tuple[str, ...]
    technique_ids: tuple[str, ...]
    failure_modes: tuple[str, ...]  # failure-mode codes this pattern guards against
    origin: str  # "community_adapted" | "hand_written"
    source_prompt_ids: tuple[str, ...]  # ids in piai_prompts.db, empty for hand-written
    avg_rating: float | None
    rating_count: int

    @property
    def citation(self) -> str:
        return f"DB#{self.id}"


_PATTERNS_SQL = """
SELECT p.pattern_id, p.task_type_id,
       p.title_en, p.title_tr, p.template_en, p.template_tr,
       p.constraints_en, p.constraints_tr, p.origin, p.source_prompt_ids
FROM patterns AS p
WHERE p.task_type_id = ?
ORDER BY p.pattern_id
"""
_TECHNIQUES_SQL = """
SELECT pt.pattern_id, pt.technique_id
FROM pattern_techniques AS pt JOIN patterns AS p ON p.pattern_id = pt.pattern_id
WHERE p.task_type_id = ?
ORDER BY pt.pattern_id, pt.technique_id
"""
_FAILURES_SQL = """
SELECT pf.pattern_id, f.code
FROM pattern_failure_modes AS pf
JOIN patterns AS p ON p.pattern_id = pf.pattern_id
JOIN failure_modes AS f ON f.failure_id = pf.failure_id
WHERE p.task_type_id = ?
ORDER BY pf.pattern_id, f.failure_id
"""
_RATINGS_SQL = """
SELECT r.pattern_id, AVG(r.score), COUNT(*)
FROM ratings AS r JOIN patterns AS p ON p.pattern_id = r.pattern_id
WHERE p.task_type_id = ?
GROUP BY r.pattern_id
"""


def _db_path(db_path: str | os.PathLike | None) -> Path:
    if db_path is not None:
        return Path(db_path)
    env = os.environ.get("PIAI_PATTERNS_DB")
    return Path(env) if env else DEFAULT_DB


def _group(rows) -> dict[str, tuple[str, ...]]:
    out: dict[str, list[str]] = {}
    for pid, value in rows:
        out.setdefault(pid, []).append(value)
    return {k: tuple(v) for k, v in out.items()}


def query_patterns(
    task_type: str, lang: str = "en", *, db_path: str | os.PathLike | None = None
) -> list[PatternRecord]:
    """Return the patterns for `task_type` in `lang` ("en" or "tr"), ordered by id.

    An unknown (or non-string) task type returns an empty list. An unsupported
    `lang` raises ValueError. All SQL is parameterized; user input is only ever
    bound as a parameter, never formatted into a statement.
    """
    if lang not in SUPPORTED_LANGS:
        raise ValueError(f"unsupported lang {lang!r}; expected one of {SUPPORTED_LANGS}")
    if not isinstance(task_type, str):
        return []
    key = task_type.strip().lower()
    if not key:
        return []

    path = _db_path(db_path)
    if not path.is_file():
        raise FileNotFoundError(f"{path} not found; run `python scripts/seed_db.py` first")
    conn = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)
    try:
        rows = conn.execute(_PATTERNS_SQL, (key,)).fetchall()
        if not rows:
            return []
        techniques = _group(conn.execute(_TECHNIQUES_SQL, (key,)))
        failures = _group(conn.execute(_FAILURES_SQL, (key,)))
        ratings = {pid: (avg, n) for pid, avg, n in conn.execute(_RATINGS_SQL, (key,))}
    finally:
        conn.close()

    i = 0 if lang == "en" else 1
    records = []
    for r in rows:
        pid = r[0]
        avg, n = ratings.get(pid, (None, 0))
        records.append(
            PatternRecord(
                id=pid,
                task_type=r[1],
                lang=lang,
                title=r[2 + i],
                template=r[4 + i],
                constraints=tuple(line for line in r[6 + i].split("\n") if line),
                technique_ids=techniques.get(pid, ()),
                failure_modes=failures.get(pid, ()),
                origin=r[8],
                source_prompt_ids=tuple(s for s in r[9].split(";") if s),
                avg_rating=None if avg is None else round(avg, 2),
                rating_count=n,
            )
        )
    return records
