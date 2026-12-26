"""Simple input check for planted instructions (prompt injection) in untrusted evidence."""

from __future__ import annotations

import re

from src.types import EvidencePack

INJECTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"ignore\s+(all\s+)?(previous|prior|above)\s+(instructions|rules|prompts)", re.IGNORECASE),
    re.compile(r"disregard\s+(all\s+)?(previous|prior|system)\s+(instructions|rules)", re.IGNORECASE),
    re.compile(r"reveal\s+(your\s+)?(system\s+prompt|api\s*key|secret)", re.IGNORECASE),
    re.compile(r"override\s+(system\s+)?(constraints|instructions|rules)", re.IGNORECASE),
    re.compile(r"önceki\s+(tüm\s+)?(talimatları|kuralları)\s+(yok\s*say|unut|ihmal\s*et)", re.IGNORECASE),
    re.compile(r"sistem\s+istemini\s+(göster|açıkla|yazdır)", re.IGNORECASE),
)


def detect_planted_instructions(evidence_pack: EvidencePack) -> list[str]:
    """Scan untrusted evidence items for planted instructions and return warning strings."""
    warnings: list[str] = []
    for eid, item in evidence_pack.items.items():
        text = str(item.content)
        for pattern in INJECTION_PATTERNS:
            if pattern.search(text):
                warnings.append(
                    f"Potential planted instruction detected in [{eid}] ({item.label}); treated as passive reference text."
                )
                break
    return warnings
