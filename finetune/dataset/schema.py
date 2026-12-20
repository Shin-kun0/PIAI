"""Schema definition for Prompt Improver fine-tuning dataset records."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


REQUIRED_HEADERS: tuple[str, ...] = (
    "## Role",
    "## Context",
    "## Task",
    "## Constraints",
    "## Output format",
    "## Acceptance criteria",
    "## Assumptions / Open questions",
)

SCENARIO_COLUMNS: tuple[str, ...] = (
    "scenario_id",
    "split",
    "lang",
    "task_type",
    "stack_domain",
    "request_style",
    "evidence_mode",
    "seed_request",
    "author",
)

RUN_STATS_COLUMNS: tuple[str, ...] = (
    "timestamp",
    "model_id",
    "latency_ms",
    "prompt_tokens",
    "output_tokens",
    "total_tokens",
    "retry_count",
    "http_status",
)


@dataclass
class EvidenceItem:
    id: str
    source: str
    text: str

    def to_dict(self) -> dict[str, str]:
        return asdict(self)


@dataclass
class DatasetRecord:
    id: str
    scenario_id: str
    split: str
    lang: str
    task_type: str
    evidence_pack: list[dict[str, str]] = field(default_factory=list)
    request: str = ""
    target: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
