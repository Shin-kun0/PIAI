"""Stub SQLite pattern store module."""

from __future__ import annotations

from src.types import PatternRecord


def query_patterns(task_type: str, lang: str) -> list[PatternRecord]:
    """Return fake but realistic prompt-engineering pattern records from SQLite.

    TODO: Replace with real SQLite queries against the seeded pattern database.
    """
    normalized_type = task_type.strip().lower() or "general"

    catalog: dict[str, list[PatternRecord]] = {
        "coding": [
            PatternRecord(
                id="pat-code-001",
                name="Spec-First Engineering Prompt",
                task_type="coding",
                lang=lang,
                template=(
                    "Role: Senior Software Engineer. Context: Repo layout & stack. "
                    "Task: Implement with explicit interfaces. Constraints: No breaking changes. "
                    "Acceptance Criteria: Unit tests pass."
                ),
                description="Structures software tasks around interfaces, constraints, and testable outcomes.",
                example="Define input/output dataclasses before implementing business logic.",
                tags=["coding", "interfaces", "testing"],
            ),
            PatternRecord(
                id="pat-code-002",
                name="Edge-Case & Failure-Mode Checklist",
                task_type="coding",
                lang=lang,
                template="Enumerate expected failure modes, invalid inputs, and fallback behaviors explicitly.",
                description="Ensures generated code handles external API and permission errors safely.",
                example="Return structured error metadata when an upstream repository is private.",
                tags=["coding", "reliability", "error-handling"],
            ),
        ],
        "general": [
            PatternRecord(
                id="pat-gen-001",
                name="Structured Role-Context-Task-Criteria",
                task_type="general",
                lang=lang,
                template=(
                    "Define Role, Context, Task, Constraints, Output Format, Acceptance Criteria, "
                    "and explicit Assumptions for underspecified inputs."
                ),
                description="Transforms vague user requests into unambiguous, verifiable prompts.",
                example="Turn 'test' into a clearly scoped task with explicit assumptions and rubric.",
                tags=["structure", "clarity", "general"],
            ),
            PatternRecord(
                id="pat-gen-002",
                name="Evidence-Grounded Citation Guardrail",
                task_type="general",
                lang=lang,
                template="Cite retrieved sources with [D#], [DB#], and [API#]; list gaps under Limitations.",
                description="Prevents unsupported claims by linking requirements to concrete evidence.",
                example="Reference [D1] for rubric criteria and [API1] for repository conventions.",
                tags=["grounding", "citations", "rag"],
            ),
        ],
    }

    records = catalog.get(normalized_type, catalog["general"])
    return [
        PatternRecord(
            id=rec.id,
            name=rec.name,
            task_type=normalized_type if normalized_type in catalog else rec.task_type,
            lang=lang,
            template=rec.template,
            description=rec.description,
            example=rec.example,
            tags=list(rec.tags),
        )
        for rec in records
    ]
