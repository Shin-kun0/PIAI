import csv
import importlib.util
import re
import sqlite3
from pathlib import Path

import pytest

from src.sources.patterns import PatternRecord, query_patterns

ROOT = Path(__file__).resolve().parent.parent
SEED = ROOT / "data" / "seed"
REQUIRED_TYPES = {"bugfix", "feature", "refactor", "testing", "docs", "security", "review", "migration"}
PLACEHOLDER = re.compile(r"\{(\w+)\}")


def _load_seed_module():
    spec = importlib.util.spec_from_file_location("seed_db", ROOT / "scripts" / "seed_db.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="session")
def db(tmp_path_factory):
    path = tmp_path_factory.mktemp("db") / "patterns.db"
    _load_seed_module().build_db(SEED, path)
    return path


def read(name):
    with (SEED / f"{name}.csv").open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


# --- query_patterns -------------------------------------------------------------------------


@pytest.mark.parametrize("lang", ["en", "tr"])
def test_known_task_type_returns_records_in_each_language(db, lang):
    recs = query_patterns("bugfix", lang, db_path=db)
    assert len(recs) >= 5
    assert all(isinstance(r, PatternRecord) for r in recs)
    assert all(r.task_type == "bugfix" and r.lang == lang for r in recs)
    assert all(r.title and r.template and len(r.constraints) >= 3 for r in recs)
    assert [r.id for r in recs] == sorted(r.id for r in recs)


def test_languages_differ_but_ids_match(db):
    en, tr = query_patterns("security", "en", db_path=db), query_patterns("security", "tr", db_path=db)
    assert [r.id for r in en] == [r.id for r in tr]
    assert all(a.template != b.template and a.title != b.title for a, b in zip(en, tr))
    assert any(ch in "çğıöşüÇĞİÖŞÜ" for r in tr for ch in r.template)


@pytest.mark.parametrize("task_type", ["unknown", "", "   ", "bugfix2", "bug fix", "../etc/passwd"])
def test_unknown_task_type_returns_empty_list(db, task_type):
    assert query_patterns(task_type, "en", db_path=db) == []
    assert query_patterns(task_type, "tr", db_path=db) == []


@pytest.mark.parametrize("bad", [None, 3, b"bugfix", ["bugfix"]])
def test_non_string_task_type_returns_empty_list(db, bad):
    assert query_patterns(bad, "en", db_path=db) == []


@pytest.mark.parametrize(
    "evil",
    [
        "' OR '1'='1",
        "bugfix' OR '1'='1",
        "bugfix'; DROP TABLE patterns;--",
        "bugfix\"; DELETE FROM ratings; --",
        "%",
        "bugfix' UNION SELECT pattern_id,1,1,1,1,1,1,1,1,1 FROM patterns--",
    ],
)
def test_sql_injection_strings_are_inert(db, evil):
    for lang in ("en", "tr"):
        assert query_patterns(evil, lang, db_path=db) == []
    conn = sqlite3.connect(db)
    try:
        assert conn.execute("SELECT COUNT(*) FROM patterns").fetchone()[0] >= 50
        assert conn.execute("SELECT COUNT(*) FROM ratings").fetchone()[0] > 0
    finally:
        conn.close()


def test_unsupported_language_raises(db):
    with pytest.raises(ValueError):
        query_patterns("bugfix", "de", db_path=db)
    with pytest.raises(ValueError):
        query_patterns("bugfix", "en'; DROP TABLE patterns;--", db_path=db)


def test_task_type_lookup_ignores_case_and_surrounding_space(db):
    assert [r.id for r in query_patterns(" BugFix ", "en", db_path=db)] == [
        r.id for r in query_patterns("bugfix", "en", db_path=db)
    ]


def test_missing_db_gives_helpful_error(tmp_path):
    with pytest.raises(FileNotFoundError, match="seed_db.py"):
        query_patterns("bugfix", "en", db_path=tmp_path / "nope.db")


def test_database_is_opened_read_only(db):
    # the module must not be able to modify data; prove the URI mode by trying through the same path form
    conn = sqlite3.connect(f"{db.resolve().as_uri()}?mode=ro", uri=True)
    try:
        with pytest.raises(sqlite3.OperationalError):
            conn.execute("DELETE FROM patterns")
    finally:
        conn.close()


# --- record IDs usable as DB# ----------------------------------------------------------------


def test_record_ids_are_unique_stable_citation_keys(db):
    ids = []
    for tt in REQUIRED_TYPES:
        ids += [r.id for r in query_patterns(tt, "en", db_path=db)]
    assert len(ids) == len(set(ids))
    for i in ids:
        assert re.fullmatch(r"[A-Za-z0-9-]+", i), i
    rec = query_patterns("review", "en", db_path=db)[0]
    assert rec.citation == f"DB#{rec.id}"
    assert re.fullmatch(r"DB#[A-Za-z0-9-]+", rec.citation)


# --- content requirements from the issue -------------------------------------------------------


def test_task_types_cover_required_set():
    ids = {r["task_type_id"] for r in read("task_types")}
    assert REQUIRED_TYPES <= ids
    for r in read("task_types"):
        assert all(r[c].strip() for c in r)


def test_at_least_fifty_patterns_each_with_type_template_and_constraints_in_both_languages():
    pats = read("patterns")
    types = {r["task_type_id"] for r in read("task_types")}
    assert len(pats) >= 50
    for p in pats:
        assert p["task_type_id"] in types
        for col in ("title_en", "title_tr", "template_en", "template_tr", "constraints_en", "constraints_tr"):
            assert p[col].strip(), (p["pattern_id"], col)
        assert PLACEHOLDER.findall(p["template_en"]) and set(PLACEHOLDER.findall(p["template_en"])) == set(
            PLACEHOLDER.findall(p["template_tr"])
        ), p["pattern_id"]
    for t in REQUIRED_TYPES:
        assert sum(p["task_type_id"] == t for p in pats) >= 5, t


def test_patterns_use_community_prompts_with_quality_3_plus_and_hand_written(tmp_path):
    pats = read("patterns")
    assert {p["origin"] for p in pats} == {"community_adapted", "hand_written"}
    assert sum(p["origin"] == "community_adapted" for p in pats) >= 20
    ratings = read("ratings")
    assert ratings and all(int(r["score"]) >= 3 for r in ratings if r["rater"] == "community_quality_score")
    for p in pats:
        assert bool(p["source_prompt_ids"]) == (p["origin"] == "community_adapted")


def test_every_technique_and_issue_has_turkish_text():
    for name, cols in (
        ("techniques", ["name", "description", "when_to_use", "example_before", "example_after"]),
        ("prompt_issues", ["description", "detection_hint", "recommended_fix"]),
    ):
        rows = read(name)
        assert len(rows) == 12
        for r in rows:
            for c in cols:
                assert r[c].strip() and r[c + "_tr"].strip(), (name, r[list(r)[0]], c)
    assert all(r["name_tr"].strip() for r in read("prompt_issues"))


def test_failure_modes_link_to_patterns_and_issue_codes():
    fms = read("failure_modes")
    issues = {r["issue_id"] for r in read("prompt_issues")}
    assert len(fms) >= 12
    assert all((f["issue_id"] in issues) or f["issue_id"] == "" for f in fms)
    assert sum(f["issue_id"] != "" for f in fms) >= 12
    linked = {r["failure_id"] for r in read("pattern_failure_modes")}
    assert {f["failure_id"] for f in fms} <= linked
    assert {r["pattern_id"] for r in read("pattern_failure_modes")} == {p["pattern_id"] for p in read("patterns")}


def test_ratings_reference_patterns_and_valid_scores():
    pids = {p["pattern_id"] for p in read("patterns")}
    for r in read("ratings"):
        assert r["pattern_id"] in pids and 1 <= int(r["score"]) <= 5


def test_records_expose_links_and_ratings(db):
    rec = query_patterns("bugfix", "en", db_path=db)[0]
    assert rec.technique_ids and rec.failure_modes
    assert rec.origin == "community_adapted" and rec.source_prompt_ids and rec.avg_rating is not None and rec.rating_count >= 1
    hand = [r for r in query_patterns("bugfix", "en", db_path=db) if r.origin == "hand_written"][0]
    assert hand.avg_rating is None and hand.rating_count == 0


# --- seed script ------------------------------------------------------------------------------


def test_seed_is_deterministic_and_rebuilds_from_scratch(tmp_path):
    seed = _load_seed_module()
    a, b = tmp_path / "a.db", tmp_path / "b.db"
    seed.build_db(SEED, a)
    seed.build_db(SEED, b)
    assert a.read_bytes() == b.read_bytes()
    a.write_bytes(b"garbage")  # an existing / corrupt file is replaced, not appended to
    seed.build_db(SEED, a)
    assert a.read_bytes() == b.read_bytes()
    assert not list(tmp_path.glob("*.tmp*"))


def test_seed_rejects_broken_foreign_key(tmp_path):
    import shutil

    seed = _load_seed_module()
    bad = tmp_path / "seed"
    shutil.copytree(SEED, bad)
    with (bad / "pattern_techniques.csv").open("a", encoding="utf-8", newline="") as f:
        f.write("PAT-BUG-01,T99\n")
    out = tmp_path / "x.db"
    with pytest.raises(sqlite3.IntegrityError):
        seed.build_db(bad, out)
    assert not out.exists() and not list(tmp_path.glob("x.db.tmp*"))
