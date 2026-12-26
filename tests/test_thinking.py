"""Unit tests for the `thinking` parameter and reasoning-trace stripping."""

from __future__ import annotations

import io
import json
from unittest.mock import patch

from src.rag.pipeline import _call_llm_ollama, improve_prompt, strip_thinking_trace
from src.types import Chunk, PatternRecord

VALID_EN = """## Role
You are a Senior Python Engineer.

## Context
Use guideline [D1] and pattern [DB1].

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


def test_strip_thinking_trace_removes_think_blocks() -> None:
    raw = "<think>Internal chain of thought mentioning PIAI and [D99]</think>\n\n" + VALID_EN
    cleaned = strip_thinking_trace(raw)
    assert "<think>" not in cleaned
    assert "Internal chain of thought" not in cleaned
    assert cleaned.startswith("## Role")


def test_ollama_chat_passes_think_flag_and_ignores_thinking_field() -> None:
    captured_payloads: list[dict] = []

    class _FakeResp(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    def fake_urlopen(req, timeout=60.0):
        captured_payloads.append(json.loads(req.data.decode("utf-8")))
        body = json.dumps(
            {
                "message": {
                    "role": "assistant",
                    "thinking": "Secret reasoning trace that mentions [D99] and PIAI",
                    "content": VALID_EN,
                }
            }
        ).encode("utf-8")
        return _FakeResp(body)

    with patch("urllib.request.urlopen", side_effect=fake_urlopen):
        out_false = _call_llm_ollama([{"role": "user", "content": "hi"}], "base", thinking=False)
        out_true = _call_llm_ollama([{"role": "user", "content": "hi"}], "base", thinking=True)

    assert captured_payloads[0]["think"] is False
    assert captured_payloads[1]["think"] is True
    assert "Secret reasoning trace" not in out_false
    assert "Secret reasoning trace" not in out_true


def test_improve_prompt_passes_thinking_and_excludes_reasoning_from_validator() -> None:
    seen_thinking: list[bool] = []

    def mock_llm(_msgs, _model, *, thinking: bool = False) -> str:
        seen_thinking.append(thinking)
        return "<think>Internal reasoning with [D99] and PIAI</think>\n" + VALID_EN

    res = improve_prompt(
        request="Add validation",
        lang="en",
        thinking=True,
        retrieve_fn=lambda q, k, l, session_id=None: [
            Chunk(id="c1", text="Validate inputs.", source="guide.md", page=1, score=0.9, doc_id="d1")
        ],
        query_patterns_fn=lambda t, l: [
            PatternRecord(id="T01", name="Val", task_type=t, lang=l, template="Return 4xx.", description="Desc")
        ],
        llm_callable=mock_llm,
    )

    assert seen_thinking == [True]
    assert res.limitations == []
    assert res.warnings == []
    assert "Internal reasoning" not in res.role
