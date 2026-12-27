"""Tests for the SQLite-backed prompt_techniques store and seed script."""

from __future__ import annotations

from pathlib import Path
import sqlite3

import pytest

from scripts.seed_techniques_db import SEED_RECORDS, seed_database
from src.rag.evidence import build_evidence_pack
from src.sources.sqlite_store import query_patterns


def test_seed_script_creates_prompt_techniques_table(tmp_path: Path) -> None:
    db_file = tmp_path / "prompt_techniques.db"
    out = seed_database(db_file)
    assert out == db_file
    assert db_file.is_file()

    conn = sqlite3.connect(str(db_file))
    try:
        count = conn.execute("SELECT COUNT(*) FROM prompt_techniques").fetchone()[0]
    finally:
        conn.close()
    assert count == len(SEED_RECORDS)


def test_query_patterns_filters_by_task_type_and_lang(tmp_path: Path) -> None:
    db_file = seed_database(tmp_path / "prompt_techniques.db")

    en_coding = query_patterns("coding", "en", db_path=db_file)
    assert en_coding
    assert all(r.task_type == "coding" and r.lang == "en" for r in en_coding)

    tr_coding = query_patterns("coding", "tr", db_path=db_file)
    assert tr_coding
    assert all(r.task_type == "coding" and r.lang == "tr" for r in tr_coding)

    en_analysis = query_patterns("analysis", "en", db_path=db_file)
    assert en_analysis
    assert all(r.task_type == "analysis" and r.lang == "en" for r in en_analysis)

    tr_general = query_patterns("general", "tr", db_path=db_file)
    assert tr_general
    assert all(r.task_type == "general" and r.lang == "tr" for r in tr_general)

    # Unknown task_type falls back to general in the requested language
    fallback = query_patterns("unknown_task", "tr", db_path=db_file)
    assert fallback
    assert all(r.task_type == "general" and r.lang == "tr" for r in fallback)


def test_sqlite_records_produce_db_citations_in_evidence_pack(tmp_path: Path) -> None:
    db_file = seed_database(tmp_path / "prompt_techniques.db")
    records = query_patterns("coding", "en", db_path=db_file)
    pack = build_evidence_pack([], records, None)
    db_ids = [eid for eid in pack.ids() if eid.startswith("DB")]
    assert len(db_ids) == len(records)
    assert db_ids[0] == "DB1"


def test_missing_explicit_db_raises_file_not_found(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        query_patterns("coding", "en", db_path=tmp_path / "missing.db")
