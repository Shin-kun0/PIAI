"""Stub GitHub client module."""

from __future__ import annotations

from datetime import datetime, timezone

from src.types import RepoContext


def fetch_repo_context(owner: str, repo: str) -> RepoContext:
    """Return fake but realistic GitHub repository context.

    Includes a fake private-repo error case whenever 'private' appears in
    `owner` or `repo` (case-insensitive).

    TODO: Replace with real GitHub REST/GraphQL client using GITHUB_TOKEN.
    """
    fetched_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    clean_owner = owner.strip()
    clean_repo = repo.strip()
    url = f"https://github.com/{clean_owner}/{clean_repo}"

    if "private" in clean_owner.lower() or "private" in clean_repo.lower():
        return RepoContext(
            owner=clean_owner,
            repo=clean_repo,
            url=url,
            fetched_at=fetched_at,
            error=(
                f"GitHub API 403/404 (stub): repository '{clean_owner}/{clean_repo}' "
                "is private or inaccessible without an authorized GITHUB_TOKEN."
            ),
        )

    return RepoContext(
        owner=clean_owner,
        repo=clean_repo,
        description=(
            "Prompt Improver (PIAI): evidence-grounded prompt refinement system "
            "combining hybrid retrieval, SQLite prompt patterns, and repository context."
        ),
        default_branch="dev",
        languages=["Python", "Markdown"],
        readme_excerpt=(
            "Prompt Improver transforms rough user requests into structured prompts "
            "grounded in document chunks (D#), SQLite patterns (DB#), and GitHub context (API#)."
        ),
        key_files=[
            "README.md",
            "src/types.py",
            "src/rag/pipeline.py",
            "docs/interfaces.md",
        ],
        url=url,
        fetched_at=fetched_at,
        error=None,
    )
