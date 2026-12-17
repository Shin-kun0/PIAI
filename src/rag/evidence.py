"""Evidence pack assembly assigning D#, DB#, and API# identifiers."""

from __future__ import annotations

from src.types import Chunk, EvidenceItem, EvidencePack, PatternRecord, RepoContext


def build_evidence_pack(
    chunks: list[Chunk],
    records: list[PatternRecord],
    repo_context: RepoContext | None,
) -> EvidencePack:
    """Assemble retrieved chunks, SQLite pattern records, and repo context into an EvidencePack.

    ID assignment rules:
    - Document chunks -> D1, D2, ...
    - Pattern records -> DB1, DB2, ...
    - GitHub repo context (when error is None) -> API1
    """
    items: dict[str, EvidenceItem] = {}
    warnings: list[str] = []

    for idx, chunk in enumerate(chunks, start=1):
        eid = f"D{idx}"
        page_label = f" (p. {chunk.page})" if chunk.page is not None else ""
        items[eid] = EvidenceItem(
            id=eid,
            source_type="doc",
            label=f"{chunk.source}{page_label}",
            content=chunk.text,
            metadata={
                "chunk_id": chunk.id,
                "doc_id": chunk.doc_id,
                "source": chunk.source,
                "score": f"{chunk.score:.2f}",
            },
        )

    for idx, record in enumerate(records, start=1):
        eid = f"DB{idx}"
        items[eid] = EvidenceItem(
            id=eid,
            source_type="db",
            label=f"Pattern '{record.name}' [{record.task_type}/{record.lang}]",
            content=f"{record.description} Template: {record.template}",
            metadata={
                "pattern_id": record.id,
                "task_type": record.task_type,
                "lang": record.lang,
            },
        )

    if repo_context is not None:
        if repo_context.error:
            warnings.append(
                f"Repository context unavailable for {repo_context.owner}/{repo_context.repo}: "
                f"{repo_context.error}"
            )
        else:
            eid = "API1"
            languages = ", ".join(repo_context.languages) or "unknown"
            files = ", ".join(repo_context.key_files) or "none listed"
            items[eid] = EvidenceItem(
                id=eid,
                source_type="api",
                label=f"GitHub {repo_context.owner}/{repo_context.repo} ({repo_context.default_branch})",
                content=(
                    f"{repo_context.description} "
                    f"Languages: {languages}. Key files: {files}."
                ),
                metadata={
                    "owner": repo_context.owner,
                    "repo": repo_context.repo,
                    "url": repo_context.url,
                    "fetched_at": repo_context.fetched_at,
                },
            )

    return EvidencePack(
        items=items,
        chunks=list(chunks),
        records=list(records),
        repo_context=repo_context,
        warnings=warnings,
    )
