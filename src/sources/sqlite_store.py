"""SQLite-backed prompt-technique pattern store."""

from __future__ import annotations

import json
import os
from pathlib import Path
import sqlite3

from src.types import PatternRecord

DEFAULT_DB_PATH = Path(__file__).resolve().parents[2] / "data" / "prompt_techniques.db"

_QUERY_SQL = """
SELECT id, name, task_type, lang, template, description, example, tags
FROM prompt_techniques
WHERE task_type = ? AND lang = ?
ORDER BY id ASC
"""


def _resolve_db_path(db_path: str | os.PathLike[str] | None) -> Path:
    if db_path is not None:
        return Path(db_path)
    env_path = (os.getenv("PIAI_TECHNIQUES_DB") or "").strip()
    if env_path:
        return Path(env_path)
    return DEFAULT_DB_PATH


def _rows_to_records(rows: list[tuple[object, ...]]) -> list[PatternRecord]:
    records: list[PatternRecord] = []
    for row in rows:
        raw_tags = row[7]
        try:
            parsed_tags = json.loads(str(raw_tags)) if raw_tags else []
            tags = [str(t) for t in parsed_tags] if isinstance(parsed_tags, list) else []
        except (ValueError, TypeError):
            tags = []
        records.append(
            PatternRecord(
                id=str(row[0]),
                name=str(row[1]),
                task_type=str(row[2]),
                lang=str(row[3]),
                template=str(row[4]),
                description=str(row[5]),
                example=str(row[6]),
                tags=tags,
            )
        )
    return records


def query_patterns(
    task_type: str,
    lang: str = "en",
    *,
    db_path: str | os.PathLike[str] | None = None,
) -> list[PatternRecord]:
    """Query prompt-engineering technique records from SQLite filtered by ``task_type`` and ``lang``.

    Falls back to ``task_type='general'`` if the requested task type has no rows, and
    falls back to ``lang='en'`` if the requested language has no rows.
    """
    norm_type = (task_type or "general").strip().lower() or "general"
    norm_lang = (lang or "en").strip().lower() or "en"
    if norm_lang not in ("en", "tr"):
        norm_lang = "en"

    resolved_path = _resolve_db_path(db_path)
    if not resolved_path.is_file():
        if db_path is not None:
            raise FileNotFoundError(
                f"SQLite prompt_techniques DB not found at {resolved_path}; "
                "run `python scripts/seed_techniques_db.py` first."
            )
        from scripts.seed_techniques_db import seed_database

        seed_database(resolved_path)

    conn = sqlite3.connect(f"{resolved_path.resolve().as_uri()}?mode=ro", uri=True)
    try:
        rows = conn.execute(_QUERY_SQL, (norm_type, norm_lang)).fetchall()
        if not rows and norm_type != "general":
            rows = conn.execute(_QUERY_SQL, ("general", norm_lang)).fetchall()
        if not rows and norm_lang != "en":
            rows = conn.execute(_QUERY_SQL, (norm_type, "en")).fetchall()
        if not rows:
            rows = conn.execute(_QUERY_SQL, ("general", "en")).fetchall()
    finally:
        conn.close()

    return _rows_to_records(rows)
