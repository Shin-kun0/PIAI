#!/usr/bin/env python3
"""Rebuild data/patterns.db from data/seed/*.csv, from scratch and deterministically.

    python scripts/seed_db.py [--seed-dir data/seed] [--out data/patterns.db]

Only the standard library is used. The output file is replaced atomically.
Same CSVs in -> byte-identical .db out (no timestamps, rows inserted in key order).
"""
from __future__ import annotations

import argparse
import csv
import os
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SEED = ROOT / "data" / "seed"
DEFAULT_OUT = ROOT / "data" / "patterns.db"
SCHEMA_VERSION = 1
NULLABLE_COLUMNS = {"issue_id"}  # only failure_modes.issue_id is nullable

# table -> (csv file, primary-key sort columns). Order matters for foreign keys.
TABLES = [
    ("techniques", "techniques.csv", ("technique_id",)),
    ("prompt_issues", "prompt_issues.csv", ("issue_id",)),
    ("task_types", "task_types.csv", ("task_type_id",)),
    ("failure_modes", "failure_modes.csv", ("failure_id",)),
    ("patterns", "patterns.csv", ("pattern_id",)),
    ("pattern_techniques", "pattern_techniques.csv", ("pattern_id", "technique_id")),
    ("pattern_failure_modes", "pattern_failure_modes.csv", ("pattern_id", "failure_id")),
    ("ratings", "ratings.csv", ("rating_id",)),
]

SCHEMA = """
CREATE TABLE techniques(
  technique_id TEXT PRIMARY KEY,
  name TEXT NOT NULL, name_tr TEXT NOT NULL,
  description TEXT NOT NULL, description_tr TEXT NOT NULL,
  when_to_use TEXT NOT NULL, when_to_use_tr TEXT NOT NULL,
  example_before TEXT NOT NULL, example_before_tr TEXT NOT NULL,
  example_after TEXT NOT NULL, example_after_tr TEXT NOT NULL
);
CREATE TABLE prompt_issues(
  issue_id TEXT PRIMARY KEY,
  code TEXT NOT NULL UNIQUE, name_tr TEXT NOT NULL,
  description TEXT NOT NULL, description_tr TEXT NOT NULL,
  detection_hint TEXT NOT NULL, detection_hint_tr TEXT NOT NULL,
  recommended_fix TEXT NOT NULL, recommended_fix_tr TEXT NOT NULL
);
CREATE TABLE task_types(
  task_type_id TEXT PRIMARY KEY CHECK (task_type_id GLOB '[a-z]*' AND task_type_id NOT GLOB '*[^a-z_]*'),
  name_en TEXT NOT NULL, name_tr TEXT NOT NULL,
  description_en TEXT NOT NULL, description_tr TEXT NOT NULL
);
CREATE TABLE failure_modes(
  failure_id TEXT PRIMARY KEY,
  issue_id TEXT REFERENCES prompt_issues(issue_id),
  code TEXT NOT NULL UNIQUE,
  name_en TEXT NOT NULL, name_tr TEXT NOT NULL,
  description_en TEXT NOT NULL, description_tr TEXT NOT NULL,
  detection_hint_en TEXT NOT NULL, detection_hint_tr TEXT NOT NULL,
  fix_en TEXT NOT NULL, fix_tr TEXT NOT NULL
);
CREATE TABLE patterns(
  pattern_id TEXT PRIMARY KEY CHECK (pattern_id NOT GLOB '*[^A-Za-z0-9-]*'),
  task_type_id TEXT NOT NULL REFERENCES task_types(task_type_id),
  title_en TEXT NOT NULL, title_tr TEXT NOT NULL,
  template_en TEXT NOT NULL CHECK (length(template_en) > 0),
  template_tr TEXT NOT NULL CHECK (length(template_tr) > 0),
  constraints_en TEXT NOT NULL CHECK (length(constraints_en) > 0),
  constraints_tr TEXT NOT NULL CHECK (length(constraints_tr) > 0),
  origin TEXT NOT NULL CHECK (origin IN ('community_adapted','hand_written')),
  source_prompt_ids TEXT NOT NULL DEFAULT ''
);
CREATE INDEX idx_patterns_task_type ON patterns(task_type_id, pattern_id);
CREATE TABLE pattern_techniques(
  pattern_id TEXT NOT NULL REFERENCES patterns(pattern_id),
  technique_id TEXT NOT NULL REFERENCES techniques(technique_id),
  PRIMARY KEY(pattern_id, technique_id)
) WITHOUT ROWID;
CREATE TABLE pattern_failure_modes(
  pattern_id TEXT NOT NULL REFERENCES patterns(pattern_id),
  failure_id TEXT NOT NULL REFERENCES failure_modes(failure_id),
  PRIMARY KEY(pattern_id, failure_id)
) WITHOUT ROWID;
CREATE INDEX idx_pfm_failure ON pattern_failure_modes(failure_id);
CREATE TABLE ratings(
  rating_id TEXT PRIMARY KEY,
  pattern_id TEXT NOT NULL REFERENCES patterns(pattern_id),
  rater TEXT NOT NULL,
  score INTEGER NOT NULL CHECK (score BETWEEN 1 AND 5),
  rated_on TEXT NOT NULL,
  comment TEXT NOT NULL DEFAULT ''
);
CREATE INDEX idx_ratings_pattern ON ratings(pattern_id);
"""


def read_csv(path: Path, sort_cols: tuple[str, ...]) -> tuple[list[str], list[list[str]]]:
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.reader(f)
        header = next(reader)
        rows = [r for r in reader if r]
    for i, r in enumerate(rows, start=2):
        if len(r) != len(header):
            raise ValueError(f"{path.name}:{i}: expected {len(header)} columns, got {len(r)}")
    idx = [header.index(c) for c in sort_cols]
    rows.sort(key=lambda r: tuple(r[i] for i in idx))
    return header, rows


def build_db(seed_dir: Path = DEFAULT_SEED, out: Path = DEFAULT_OUT) -> Path:
    seed_dir, out = Path(seed_dir), Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(out.name + ".tmp")
    for p in (tmp, out.with_name(out.name + ".tmp-journal")):
        if p.exists():
            p.unlink()
    conn = sqlite3.connect(tmp)
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.executescript(SCHEMA)
        for table, fname, sort_cols in TABLES:
            header, rows = read_csv(seed_dir / fname, sort_cols)
            cols = ", ".join(header)  # header names come from our own CSVs, validated by the INSERT itself
            marks = ", ".join("?" for _ in header)
            null_cols = [i for i, c in enumerate(header) if c in NULLABLE_COLUMNS]
            if null_cols:  # empty CSV cell -> SQL NULL (e.g. failure modes with no matching prompt issue)
                rows = [[None if i in null_cols and v == "" else v for i, v in enumerate(r)] for r in rows]
            conn.executemany(f"INSERT INTO {table}({cols}) VALUES ({marks})", rows)
        bad = conn.execute("PRAGMA foreign_key_check").fetchall()
        if bad:
            raise ValueError(f"foreign key violations: {bad[:5]}")
        conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
        conn.commit()
        conn.execute("VACUUM")
    except BaseException:
        conn.close()
        tmp.unlink(missing_ok=True)
        raise
    conn.close()
    os.replace(tmp, out)
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--seed-dir", type=Path, default=DEFAULT_SEED)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args(argv)
    out = build_db(args.seed_dir, args.out)
    conn = sqlite3.connect(out)
    try:
        counts = {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t, _, _ in TABLES}
    finally:
        conn.close()
    print(f"wrote {out}")
    print(", ".join(f"{t}={n}" for t, n in counts.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
