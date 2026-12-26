"""Shared data contracts for Prompt Improver (PIAI).

Note: This is a shared file. Changes must go through a PR reviewed by the project lead.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Chunk:
    """Single retrieved text chunk from indexed documents or session uploads."""

    id: str
    text: str
    source: str
    page: int | None
    score: float
    doc_id: str


@dataclass
class PatternRecord:
    """Reusable prompt-engineering pattern stored in the SQLite database."""

    id: str
    name: str
    task_type: str
    lang: str
    template: str
    description: str
    example: str = ""
    tags: list[str] = field(default_factory=list)


@dataclass
class RepoContext:
    """GitHub repository context snapshot, including fetch timestamp and optional error."""

    owner: str = ""
    repo: str = ""
    description: str = ""
    default_branch: str = ""
    languages: list[str] = field(default_factory=list)
    readme_excerpt: str = ""
    key_files: list[str] = field(default_factory=list)
    url: str = ""
    fetched_at: str = ""
    error: str | None = None


@dataclass
class EvidenceItem:
    """Normalized citation entry inside an EvidencePack (D#, DB#, or API#)."""

    id: str
    source_type: str
    label: str
    content: str
    metadata: dict[str, str] = field(default_factory=dict)


@dataclass
class EvidencePack:
    """Citation-indexed bundle combining document chunks (D#), DB patterns (DB#), and API context (API#)."""

    items: dict[str, EvidenceItem] = field(default_factory=dict)
    chunks: list[Chunk] = field(default_factory=list)
    records: list[PatternRecord] = field(default_factory=list)
    repo_context: RepoContext | None = None
    warnings: list[str] = field(default_factory=list)

    def ids(self) -> list[str]:
        """Return ordered evidence IDs (e.g., ['D1', 'D2', 'DB1', 'API1'])."""
        return list(self.items.keys())

    def citations(self) -> dict[str, str]:
        """Return mapping of evidence ID to concise human-readable citation summary."""
        return {
            eid: f"{item.label} — {item.content}"
            for eid, item in self.items.items()
        }


@dataclass
class ImprovedPrompt:
    """Structured prompt output produced by the Prompt Improver pipeline."""

    role: str
    context: str
    task: str
    constraints: list[str]
    output_format: str
    acceptance_criteria: list[str]
    assumptions: list[str]
    evidence: dict[str, str]
    limitations: list[str]
    sources: list[dict[str, str]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
