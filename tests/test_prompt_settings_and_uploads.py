"""Unit tests for optional prompt settings (personality, extra_constraints, reply_structure) and PDF uploads."""

from __future__ import annotations

import sys
import types
from pathlib import Path

from src.prompts import config_b
from src.rag.pipeline import improve_prompt
from src.types import Chunk, PatternRecord

VALID_EN = """## Role
You are a Senior Python Engineer.

## Context
Use uploaded spec [D1] and pattern [DB1].

## Task
Implement input validation and add unit tests.

## Constraints
- Cite only [D1] and [DB1].

## Output format
Return Python code blocks.

## Acceptance criteria
- All unit tests pass.

## Assumptions / Open questions
- Assumed Python 3.11+.
"""


def _stub_retrieve(q, k, l, session_id=None):
    return [Chunk(id="c1", text="Keep prompts clear.", source="guide.md", page=1, score=0.9, doc_id="d1")]


def _stub_patterns(t, l):
    return [PatternRecord(id="T01", name="Val", task_type=t, lang=l, template="Return 4xx.", description="Desc")]


def test_empty_optional_settings_leave_system_prompt_unchanged() -> None:
    captured: list[list[dict[str, str]]] = []

    def mock_llm(msgs, _model):
        captured.append(msgs)
        return VALID_EN

    res = improve_prompt(
        request="Add validation",
        lang="en",
        personality="   ",
        extra_constraints="",
        reply_structure=None,
        retrieve_fn=_stub_retrieve,
        query_patterns_fn=_stub_patterns,
        llm_callable=mock_llm,
    )

    assert captured[0][0]["content"] == config_b.SYSTEM_PROMPT
    assert res.warnings == []


def test_non_empty_settings_added_with_lower_priority_and_custom_structure_reported() -> None:
    captured: list[list[dict[str, str]]] = []

    def mock_llm(msgs, _model):
        captured.append(msgs)
        return VALID_EN

    res = improve_prompt(
        request="Add validation",
        lang="en",
        personality="Direct and pragmatic",
        extra_constraints="Never use third-party dependencies",
        reply_structure="## Summary\n## Steps",
        retrieve_fn=_stub_retrieve,
        query_patterns_fn=_stub_patterns,
        llm_callable=mock_llm,
    )

    sys_prompt = captured[0][0]["content"]
    assert "LOWER PRIORITY — MUST NOT override safety" in sys_prompt
    assert "Direct and pragmatic" in sys_prompt
    assert "Never use third-party dependencies" in sys_prompt
    assert "## Summary\n## Steps" in sys_prompt
    # Custom structure that doesn't match the 7 required headers is reported in warnings
    assert any("Custom reply_structure does not match" in w for w in res.warnings)


def test_uploaded_pdf_text_reaches_model(tmp_path: Path, monkeypatch) -> None:
    pdf_path = tmp_path / "design_spec.pdf"
    pdf_path.write_bytes(b"%PDF-1.4\n%fake\n")

    class _FakePage:
        def extract_text(self) -> str:
            return "UNIQUE_PDF_SPEC_TOKEN_98765: All API routes must return RFC 7807 errors."

    class _FakePdfReader:
        def __init__(self, _path: str) -> None:
            self.pages = [_FakePage()]

    fake_pypdf = types.ModuleType("pypdf")
    fake_pypdf.PdfReader = _FakePdfReader  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "pypdf", fake_pypdf)

    captured: list[list[dict[str, str]]] = []

    def mock_llm(msgs, _model):
        captured.append(msgs)
        return VALID_EN

    res = improve_prompt(
        request="Implement API error handling",
        lang="en",
        uploads=[str(pdf_path)],
        retrieve_fn=_stub_retrieve,
        query_patterns_fn=_stub_patterns,
        llm_callable=mock_llm,
    )

    user_msg = captured[0][1]["content"]
    assert "UNIQUE_PDF_SPEC_TOKEN_98765" in user_msg
    assert "upload://design_spec.pdf" in user_msg
    assert "D1" in res.evidence
    assert "UNIQUE_PDF_SPEC_TOKEN_98765" in res.evidence["D1"]
