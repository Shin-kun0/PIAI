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


def test_validator_allows_turkish_reduplications_but_catches_accidental_duplicates() -> None:
    good_tr = (
        "## Role\nKıdemli Python geliştiricisi.\n"
        "## Context\nSistemi adım adım inceleyip yavaş yavaş iyileştiriyoruz.\n"
        "## Task\nSorunları tek tek çöz ve zaman zaman testleri çalıştır.\n"
        "## Constraints\n- Güvenli kod yaz [D1].\n"
        "## Output format\nMarkdown.\n"
        "## Acceptance criteria\n- Tüm testler geçmeli.\n"
        "## Assumptions / Open questions\n- Yok."
    )
    assert validate_output(good_tr, "tr", allowed_ids={"D1"}) == []

    bad_tr = good_tr.replace("Güvenli kod yaz", "Güvenli kod kod yaz")
    reasons = validate_output(bad_tr, "tr", allowed_ids={"D1"})
    assert "repeated_adjacent_word:kod" in reasons


def test_repair_instruction_does_not_echo_leaked_term() -> None:
    from src.rag.pipeline import improve_prompt

    captured_repair_prompts: list[str] = []
    call_count = 0

    def mock_llm(msgs, _model):
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            return (
                "## Role\nSenior Engineer.\n"
                "## Context\nDebugging API.\n"
                "## Task\nKeep the word count under 200.\n"
                "## Constraints\n- Be clear.\n"
                "## Output format\nMarkdown.\n"
                "## Acceptance criteria\n- Tests pass.\n"
                "## Assumptions / Open questions\n- None."
            )
        captured_repair_prompts.append(msgs[-1]["content"])
        return (
            "## Role\nSenior Engineer.\n"
            "## Context\nDebugging API.\n"
            "## Task\nProvide a concise fix.\n"
            "## Constraints\n- Be clear.\n"
            "## Output format\nMarkdown.\n"
            "## Acceptance criteria\n- Tests pass.\n"
            "## Assumptions / Open questions\n- None."
        )

    res = improve_prompt(
        request="fix my api",
        lang="en",
        retrieve_fn=lambda *_a, **_kw: [],
        query_patterns_fn=lambda *_a, **_kw: [],
        llm_callable=mock_llm,
    )
    assert call_count == 2
    assert len(captured_repair_prompts) == 1
    assert "leaked_term:" not in captured_repair_prompts[0]
    assert "word count" not in captured_repair_prompts[0]
    assert "meta-references" in captured_repair_prompts[0]
    assert res.warnings == []


def test_malformed_cited_ids_vs_normal_placeholders_and_sanitized_retry() -> None:
    from src.rag.pipeline import improve_prompt

    # [API#] is a broken PIAI citation (API is a valid prefix), whereas [URL] / [ENDPOINT] are normal placeholders
    with_placeholders = (
        "## Role\nSenior Engineer.\n"
        "## Context\nCalling [URL] at [ENDPOINT].\n"
        "## Task\nValidate input and return 400 on error.\n"
        "## Constraints\n- Preserve schema.\n"
        "## Output format\nMarkdown.\n"
        "## Acceptance criteria\n- Tests pass.\n"
        "## Assumptions / Open questions\n- None."
    )
    assert validate_output(with_placeholders, "en", allowed_ids=set()) == []

    with_broken_cite = with_placeholders.replace("Preserve schema.", "Preserve schema [API#].")
    reasons = validate_output(with_broken_cite, "en", allowed_ids=set())
    assert any(r.startswith("malformed_cited_ids:") and "[API#]" in r for r in reasons)

    captured_repair_prompts: list[str] = []
    calls = 0

    def mock_llm(msgs, _model):
        nonlocal calls
        calls += 1
        if calls == 1:
            return with_broken_cite
        captured_repair_prompts.append(msgs[-1]["content"])
        return with_placeholders

    res = improve_prompt(
        request="validate api input",
        lang="en",
        retrieve_fn=lambda *_a, **_kw: [],
        query_patterns_fn=lambda *_a, **_kw: [],
        llm_callable=mock_llm,
    )
    assert calls == 2
    assert len(captured_repair_prompts) == 1
    assert "[API#]" not in captured_repair_prompts[0]
    assert "Fix citation formatting" in captured_repair_prompts[0]
    assert res.warnings == []


def test_extract_pdf_pages_end_to_end(tmp_path: Path) -> None:
    from src.ingest.pipeline import extract_pdf_pages

    # Build a minimal valid single-page PDF 1.4 in memory
    stream = b"BT /F1 12 Tf 72 720 Td (Hello from PIAI PDF test) Tj ET"
    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        (
            b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>\nendobj\n"
        ),
        b"4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
        f"5 0 obj\n<< /Length {len(stream)} >>\nstream\n".encode("ascii")
        + stream
        + b"\nendstream\nendobj\n",
    ]
    header = b"%PDF-1.4\n"
    offsets: list[int] = []
    body = bytearray(header)
    for obj in objects:
        offsets.append(len(body))
        body.extend(obj)
    xref_pos = len(body)
    body.extend(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode("ascii"))
    for off in offsets:
        body.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    body.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    )

    pdf_file = tmp_path / "minimal.pdf"
    pdf_file.write_bytes(bytes(body))

    pages = extract_pdf_pages(pdf_file)
    assert len(pages) == 1
    assert pages[0]["page"] == 1
    assert "Hello from PIAI PDF test" in pages[0]["text"]


def test_generate_default_temperature_is_0_3() -> None:
    dataset_dir = str(Path(__file__).resolve().parents[1] / "finetune" / "dataset")
    if dataset_dir not in sys.path:
        sys.path.insert(0, dataset_dir)
    import generate

    assert generate.DEFAULT_TEMPERATURE == 0.3
