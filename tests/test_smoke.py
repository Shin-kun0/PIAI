"""End-to-end smoke test for the Prompt Improver stub pipeline."""

from __future__ import annotations

from src.rag import improve_prompt
from src.types import ImprovedPrompt


def test_improve_prompt_end_to_end_smoke() -> None:
    """Calling improve_prompt('test', 'en') returns a populated ImprovedPrompt with D1, DB1, API1."""
    result = improve_prompt("test", "en")

    assert isinstance(result, ImprovedPrompt)

    # All string sections are populated
    assert isinstance(result.role, str) and result.role.strip()
    assert isinstance(result.context, str) and result.context.strip()
    assert isinstance(result.task, str) and result.task.strip()
    assert isinstance(result.output_format, str) and result.output_format.strip()

    # All list sections are populated
    assert result.constraints and all(item.strip() for item in result.constraints)
    assert result.acceptance_criteria and all(item.strip() for item in result.acceptance_criteria)
    assert result.assumptions and all(item.strip() for item in result.assumptions)
    assert result.limitations and all(item.strip() for item in result.limitations)

    # Evidence pack IDs D1, DB1, API1 are populated and cited
    for expected_id in ("D1", "DB1", "API1"):
        assert expected_id in result.evidence
        assert result.evidence[expected_id].strip()
        assert expected_id in repr(result)

    # Private-repo stub error path surfaces cleanly in limitations without API1
    private_result = improve_prompt(
        "test",
        "en",
        repo_url="https://github.com/acme/private-repo",
    )
    assert "D1" in private_result.evidence
    assert "DB1" in private_result.evidence
    assert "API1" not in private_result.evidence
    assert any("private" in note.lower() for note in private_result.limitations)
