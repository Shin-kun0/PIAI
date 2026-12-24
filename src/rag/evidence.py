"""Evidence pack builder assigning stable D#, DB#, and API# citation IDs."""

from __future__ import annotations

from src.safety.injection import detect_planted_instructions
from src.types import Chunk, EvidenceItem, EvidencePack, PatternRecord, RepoContext


def build_evidence_pack(
    chunks: list[Chunk],
    records: list[PatternRecord],
    repo_context: RepoContext | None,
) -> EvidencePack:
    """Assemble chunks (D#), DB patterns (DB#), and repo context (API1) into an EvidencePack.

    If ``repo_context`` carries a non-empty ``error``, ``API1`` is omitted and
    the error is recorded in ``EvidencePack.warnings``. Any planted instructions
    detected in untrusted evidence are also recorded as warnings.
    """
    items: dict[str, EvidenceItem] = {}
    warnings: list[str] = []

    for idx, chunk in enumerate(chunks, start=1):
        eid = f"D{idx}"
        label = chunk.source or chunk.doc_id or chunk.id
        if chunk.page is not None:
            label = f"{label} (p.{chunk.page})"
        items[eid] = EvidenceItem(
            id=eid,
            source_type="doc",
            label=label,
            content=str(chunk.text),
            metadata={
                "chunk_id": str(chunk.id),
                "doc_id": str(chunk.doc_id),
                "source": str(chunk.source),
                "page": "" if chunk.page is None else str(chunk.page),
                "score": f"{chunk.score:.4f}",
            },
        )

    for idx, rec in enumerate(records, start=1):
        eid = f"DB{idx}"
        content = f"{rec.name}: {rec.template}"
        if rec.description:
            content = f"{content} ({rec.description})"
        items[eid] = EvidenceItem(
            id=eid,
            source_type="db",
            label=f"pattern:{rec.id}",
            content=content,
            metadata={
                "pattern_id": str(rec.id),
                "task_type": str(rec.task_type),
                "lang": str(rec.lang),
            },
        )

    if repo_context is not None:
        if repo_context.error:
            warnings.append(f"GitHub repository context unavailable: {repo_context.error}")
        elif repo_context.owner or repo_context.repo:
            eid = "API1"
            parts: list[str] = [f"{repo_context.owner}/{repo_context.repo}"]
            if repo_context.description:
                parts.append(repo_context.description)
            if repo_context.languages:
                parts.append(f"Languages: {', '.join(repo_context.languages)}")
            if repo_context.key_files:
                parts.append(f"Key files: {', '.join(repo_context.key_files[:8])}")
            if repo_context.readme_excerpt:
                parts.append(f"README: {repo_context.readme_excerpt}")
            items[eid] = EvidenceItem(
                id=eid,
                source_type="api",
                label=f"github:{repo_context.owner}/{repo_context.repo}",
                content=" | ".join(parts),
                metadata={
                    "url": str(repo_context.url),
                    "default_branch": str(repo_context.default_branch),
                    "fetched_at": str(repo_context.fetched_at),
                },
            )

    pack = EvidencePack(
        items=items,
        chunks=list(chunks),
        records=list(records),
        repo_context=repo_context,
        warnings=warnings,
    )
    pack.warnings.extend(detect_planted_instructions(pack))
    return pack
