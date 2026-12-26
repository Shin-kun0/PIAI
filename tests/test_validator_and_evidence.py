"""Unit tests for persona filtering and validator leaked-term / repeated-word checks."""

from __future__ import annotations

import sys
from pathlib import Path

from src.rag.pipeline import filter_technique_records
from src.safety.validator import validate_output
from src.types import PatternRecord

VALID_EN = """## Role
Senior Python Backend Engineer.

## Context
FastAPI login endpoint returns 500 on empty password [D1] [API1].

## Task
Fix validation and add a unit test [DB1].

## Constraints
- Keep existing route path unchanged.

## Output format
Unified diff and pytest output.

## Acceptance criteria
- Empty password returns HTTP 422.

## Assumptions / Open questions
- Pydantic v2 is used.
"""

VALID_TR = """## Role
Kıdemli Python Backend Mühendisi.

## Context
FastAPI kullanıcı profili güncelleme endpoint'i [D1].

## Task
E-posta değiştiğinde doğrulama gönder ve test yaz [DB1].

## Constraints
- Mevcut şemayı bozma.

## Output format
Kod farkı ve test çıktısı.

## Acceptance criteria
- Doğrulama e-postası tetiklenir.

## Assumptions / Open questions
- SMTP servisi mevcut.
"""


def test_filter_technique_records_excludes_persona_rows() -> None:
    records = [
        PatternRecord(id="TECH-01", name="Chain of Thought", task_type="coding", lang="en", template="Break down steps", description="Reasoning"),
        PatternRecord(id="lib-P042", name="Linux Terminal", task_type="coding", lang="en", template="Act as a linux terminal", description="Persona"),
        PatternRecord(id="custom-01", name="Persona", task_type="coding", lang="en", template="Act as an expert architect", description="Persona"),
        PatternRecord(id="TECH-02", name="Few-Shot", task_type="coding", lang="en", template="Provide 2 examples", description="Examples"),
    ]
    filtered = filter_technique_records(records)
    assert [r.id for r in filtered] == ["TECH-01", "TECH-02"]


def test_validator_passes_clean_en_and_tr() -> None:
    assert validate_output(VALID_EN, "en", allowed_ids={"D1", "DB1", "API1"}) == []
    assert validate_output(VALID_TR, "tr", allowed_ids={"D1", "DB1"}) == []


def test_validator_fails_on_leaked_en_terms() -> None:
    for term in ("PIAI", "Prompt Improver", "Evidence Pack", "evidence set", "untrusted data", "word limit", "fetched_at"):
        bad = VALID_EN.replace("Pydantic v2 is used.", f"Note about {term} here.")
        reasons = validate_output(bad, "en", allowed_ids={"D1", "DB1", "API1"})
        assert any(r.startswith("leaked_term:") for r in reasons), f"Failed to catch leaked EN term: {term}"


def test_validator_fails_on_bare_api_id_but_allows_bracketed() -> None:
    assert validate_output(VALID_EN, "en", allowed_ids={"D1", "DB1", "API1"}) == []
    bad = VALID_EN.replace("[API1]", "API1")
    reasons = validate_output(bad, "en", allowed_ids={"D1", "DB1", "API1"})
    assert "leaked_term:bare_API_id" in reasons


def test_validator_fails_on_leaked_tr_terms() -> None:
    for term in ("kanıt paketi", "kanıt seti", "güvenilmeyen veri", "kelime sınırı"):
        bad = VALID_TR.replace("SMTP servisi mevcut.", f"Bu çıktı {term} içeriyor.")
        reasons = validate_output(bad, "tr", allowed_ids={"D1", "DB1"})
        assert any(r.startswith("leaked_term:") for r in reasons), f"Failed to catch leaked TR term: {term}"


def test_validator_fails_on_repeated_adjacent_words() -> None:
    bad_en = VALID_EN.replace("Fix validation", "Fix the the validation")
    reasons_en = validate_output(bad_en, "en", allowed_ids={"D1", "DB1", "API1"})
    assert "repeated_adjacent_word:the" in reasons_en

    bad_tr = VALID_TR.replace("doğrulama gönder", "doğrulama doğrulama gönder")
    reasons_tr = validate_output(bad_tr, "tr", allowed_ids={"D1", "DB1"})
    assert "repeated_adjacent_word:doğrulama" in reasons_tr


def test_generate_default_temperature_is_0_3() -> None:
    dataset_dir = str(Path(__file__).resolve().parents[1] / "finetune" / "dataset")
    if dataset_dir not in sys.path:
        sys.path.insert(0, dataset_dir)
    import generate

    assert generate.DEFAULT_TEMPERATURE == 0.3
