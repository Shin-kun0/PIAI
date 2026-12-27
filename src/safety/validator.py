"""Output validation for structured ImprovedPrompt markdown responses."""

from __future__ import annotations

import re

from src.prompts.config_a import REQUIRED_HEADERS
from src.types import EvidencePack, ImprovedPrompt

CITED_ID_RE = re.compile(r"\[(D\d+|DB\d+|API\d+)\]")
MALFORMED_CITE_ID_RE = re.compile(
    r"\[(?:(?:D|DB|API)(?:\s*#\s*\d*|\d+\s*#|\s+\d+)|(?:D|DB|API)\d+\s*,\s*(?:D|DB|API)\d+[^\]]*)\]",
    re.IGNORECASE,
)
HEADER_LINE_RE = re.compile(r"^##\s+.+$", re.MULTILINE)
TR_CHARS_RE = re.compile(r"[çğıöşüÇĞİÖŞÜ]")
REPEATED_WORD_RE = re.compile(r"\b([a-zA-ZçğıöşüÇĞİÖŞÜ]{2,})\s+\1\b", re.IGNORECASE)
ALLOWED_TR_REDUPLICATIONS = {
    "adım", "adim",
    "yavaş", "yavas",
    "tek",
    "zaman",
    "sık", "sik",
    "ayrı", "ayri",
    "parça", "parca",
    "küçük", "kucuk",
    "büyük", "buyuk",
    "uzun",
    "kısa", "kisa",
}
BARE_API_ID_RE = re.compile(r"(?<!\[)\bAPI\d+\b(?!\])")

LEAKED_META_TERMS = (
    # English leaked/internal terms
    "piai",
    "prompt improver",
    "evidence pack",
    "evidence set",
    "untrusted data",
    "word limit",
    "word count",
    "fetched_at",
    "prompt_eval_count",
    "done_reason",
    # Turkish leaked/internal terms
    "kanıt paketi",
    "kanit paketi",
    "kanıt seti",
    "kanit seti",
    "güvenilmeyen veri",
    "guvenilmeyen veri",
    "kelime sınırı",
    "kelime siniri",
    "kelime limiti",
)

TR_STOPWORDS = {
    "ve", "ile", "için", "icin", "bir", "bu", "olarak", "gibi", "olmalı",
    "olmali", "edilmeli", "ekle", "yaz", "kullan", "değil", "degil", "hata",
    "dosya", "testleri", "kodu", "görev", "bağlam", "kısıtlar",
}
EN_STOPWORDS = {
    "the", "and", "for", "with", "must", "should", "add", "ensure", "using",
    "that", "this", "from", "into", "only", "when", "return", "error", "tests",
    "code", "prompt", "output", "format",
}


def validate_language(text: str, expected_lang: str) -> bool:
    """Lightweight heuristic check that output content matches expected_lang ('en' or 'tr')."""
    norm_lang = (expected_lang or "en").strip().lower()
    tokens = re.findall(r"[a-zçğıöşü]+", text.lower())
    tr_hits = sum(1 for t in tokens if t in TR_STOPWORDS)
    en_hits = sum(1 for t in tokens if t in EN_STOPWORDS)
    tr_chars = len(TR_CHARS_RE.findall(text))

    if norm_lang == "tr":
        return tr_chars >= 2 or tr_hits >= 2
    if norm_lang == "en":
        return en_hits >= 3 and tr_chars <= 3
    return True


def citation_metrics(
    text: str,
    allowed_ids: set[str] | list[str] | None = None,
) -> dict[str, object]:
    """Compute citation validity and citation coverage separately.

    - ``citation_validity``: True iff no nonexistent and no malformed citation IDs appear.
    - ``citation_coverage``: True iff at least one valid allowed citation ID is cited.
    """
    allowed = set(allowed_ids) if allowed_ids is not None else set()
    cited_ids = sorted(set(CITED_ID_RE.findall(text or "")))
    unknown_ids = [cid for cid in cited_ids if cid not in allowed]
    malformed_ids = sorted(set(MALFORMED_CITE_ID_RE.findall(text or "")))
    valid_cited = [cid for cid in cited_ids if cid in allowed]
    return {
        "cited_ids": cited_ids,
        "unknown_ids": unknown_ids,
        "malformed_ids": malformed_ids,
        "citation_validity": not unknown_ids and not malformed_ids,
        "citation_coverage": len(valid_cited) > 0,
    }


def validate_output(
    text: str,
    expected_lang: str,
    allowed_ids: set[str] | list[str] | None = None,
) -> list[str]:
    """Validate 7 headers in order, cited IDs exist and are well-formed, and language matches.

    Returns a list of failure reason strings (empty if valid).
    """
    if not text or not text.strip():
        return ["empty_output"]

    reasons: list[str] = []

    found_headers = [h.strip() for h in HEADER_LINE_RE.findall(text)]
    if found_headers != list(REQUIRED_HEADERS):
        reasons.append(
            f"headers_mismatch: expected {list(REQUIRED_HEADERS)}, got {found_headers}"
        )

    c_info = citation_metrics(text, allowed_ids=allowed_ids)
    if c_info["unknown_ids"]:
        reasons.append(f"unknown_cited_ids: {c_info['unknown_ids']}")
    if c_info["malformed_ids"]:
        reasons.append(f"malformed_cited_ids: {c_info['malformed_ids']}")

    if not validate_language(text, expected_lang):
        reasons.append(f"language_mismatch: expected {expected_lang}")

    lower_text = text.lower()
    for term in LEAKED_META_TERMS:
        if term in lower_text:
            reasons.append(f"leaked_term:{term}")

    if BARE_API_ID_RE.search(text):
        reasons.append("leaked_term:bare_API_id")

    norm_lang = (expected_lang or "en").strip().lower()
    for match in REPEATED_WORD_RE.finditer(text):
        word = match.group(1).lower()
        if norm_lang == "tr" and word in ALLOWED_TR_REDUPLICATIONS:
            continue
        reasons.append(f"repeated_adjacent_word:{word}")
        break

    return reasons


def _extract_sections(text: str) -> dict[str, str]:
    """Split markdown text by the 7 required ## headers."""
    sections: dict[str, str] = {h: "" for h in REQUIRED_HEADERS}
    matches = list(HEADER_LINE_RE.finditer(text))
    for idx, match in enumerate(matches):
        header = match.group(0).strip()
        start = match.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(text)
        if header in sections:
            sections[header] = text[start:end].strip()
    return sections


def _to_bullet_list(section_body: str) -> list[str]:
    """Convert a markdown section body into a clean list of strings."""
    items: list[str] = []
    for raw_line in section_body.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        line = re.sub(r"^[-*•]\s+", "", line)
        line = re.sub(r"^\d+\.\s+", "", line)
        if line:
            items.append(line)
    return items


def parse_improved_prompt(
    text: str,
    evidence_pack: EvidencePack,
    limitations: list[str] | None = None,
) -> ImprovedPrompt:
    """Parse validated markdown into a fully populated ImprovedPrompt dataclass."""
    sections = _extract_sections(text)
    all_limitations = list(evidence_pack.warnings)
    if limitations:
        all_limitations.extend(limitations)

    return ImprovedPrompt(
        role=sections["## Role"],
        context=sections["## Context"],
        task=sections["## Task"],
        constraints=_to_bullet_list(sections["## Constraints"]),
        output_format=sections["## Output format"],
        acceptance_criteria=_to_bullet_list(sections["## Acceptance criteria"]),
        assumptions=_to_bullet_list(sections["## Assumptions / Open questions"]),
        evidence=evidence_pack.citations(),
        limitations=all_limitations,
    )
