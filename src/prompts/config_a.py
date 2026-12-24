"""Prompt Config A: basic prompt with instruction and the 7 required section headers."""

from __future__ import annotations

from src.types import EvidencePack

REQUIRED_HEADERS: tuple[str, ...] = (
    "## Role",
    "## Context",
    "## Task",
    "## Constraints",
    "## Output format",
    "## Acceptance criteria",
    "## Assumptions / Open questions",
)

SYSTEM_PROMPT = (
    "You are Prompt Improver (PIAI). Rewrite the user's raw request into a clear, "
    "structured, actionable prompt in the requested language.\n\n"
    "You MUST include all 7 markdown section headers in this exact order:\n"
    + "\n".join(REQUIRED_HEADERS)
)


def build_messages(
    request: str,
    lang: str,
    evidence_pack: EvidencePack | None = None,
) -> list[dict[str, str]]:
    """Build chat messages for Config A (basic prompt, no evidence constraints)."""
    del evidence_pack  # Config A does not constrain generation to the evidence pack
    user_content = f"Language: {lang}\nRequest: {request.strip()}"
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_content},
    ]
