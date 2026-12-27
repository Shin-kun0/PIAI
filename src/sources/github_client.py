"""GitHub REST API client for PIAI RAG repository context (3rd data source).

Fetches repository metadata, base64-decoded README, and top-level file tree
from ``https://api.github.com`` with optional ``GITHUB_TOKEN`` authentication,
strict request timeouts, and graceful error fallback (never crashes the pipeline
and never logs secrets).
"""

from __future__ import annotations

import base64
import json
import logging
import os
import re
import urllib.error
import urllib.request
from datetime import datetime, timezone
from typing import Any, Callable

from src.types import EvidenceItem, RepoContext

logger = logging.getLogger(__name__)

GITHUB_API_BASE = "https://api.github.com"
DEFAULT_TIMEOUT_S = 10.0
MAX_README_CHARS = 1200
MAX_KEY_FILES = 15

_GITHUB_REPO_RE = re.compile(
    r"^(?:(?:https?://)?(?:www\.)?github\.com/)?([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+?)(?:\.git)?(?:/(?:tree|blob)/[^?#]*)?/?(?:[?#].*)?$"
)

HttpGetFn = Callable[[str, dict[str, str], float], tuple[int, Any]]


def parse_github_repo(repo_or_url: str | None) -> tuple[str, str] | None:
    """Parse ``owner/repo`` or a GitHub repository URL into ``(owner, repo)``."""
    if not repo_or_url or not str(repo_or_url).strip():
        return None
    match = _GITHUB_REPO_RE.match(str(repo_or_url).strip())
    if not match:
        return None
    return match.group(1), match.group(2)


def _build_headers(token: str | None = None) -> dict[str, str]:
    """Build GitHub REST API headers with optional Bearer token (never logged)."""
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "PIAI-RAG-Client",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    resolved_token = (token if token is not None else os.environ.get("GITHUB_TOKEN", "")).strip()
    if resolved_token:
        headers["Authorization"] = f"Bearer {resolved_token}"
    return headers


def _default_http_get(url: str, headers: dict[str, str], timeout: float) -> tuple[int, Any]:
    """Perform a GET request using httpx if installed, else stdlib urllib.request."""
    try:
        import httpx  # lazy import

        with httpx.Client(timeout=timeout) as client:
            resp = client.get(url, headers=headers)
            data = resp.json() if resp.content else None
            return resp.status_code, data
    except ImportError:
        pass

    req = urllib.request.Request(url, headers=headers, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return resp.status, (json.loads(raw) if raw.strip() else None)
    except urllib.error.HTTPError as exc:
        try:
            raw = exc.read().decode("utf-8", errors="replace")
            data = json.loads(raw) if raw.strip() else None
        except Exception:
            data = None
        return exc.code, data


def _decode_readme(payload: Any, max_chars: int = MAX_README_CHARS) -> str:
    """Decode base64 README content from GitHub API and cap to ``max_chars``."""
    if not isinstance(payload, dict):
        return ""
    raw_content = payload.get("content")
    if not isinstance(raw_content, str) or not raw_content.strip():
        return ""
    encoding = str(payload.get("encoding") or "base64").lower()
    try:
        if encoding == "base64":
            decoded = base64.b64decode(raw_content).decode("utf-8", errors="replace")
        else:
            decoded = raw_content
    except Exception:
        return ""
    cleaned = re.sub(r"\s+", " ", decoded).strip()
    if len(cleaned) > max_chars:
        return cleaned[: max_chars - 3].rstrip() + "..."
    return cleaned


def _extract_key_files(payload: Any, max_files: int = MAX_KEY_FILES) -> list[str]:
    """Extract capped top-level file/directory names from /contents response."""
    if not isinstance(payload, list):
        return []
    names: list[str] = []
    for entry in payload:
        if not isinstance(entry, dict):
            continue
        name = str(entry.get("name") or "").strip()
        if not name:
            continue
        if entry.get("type") == "dir":
            name = f"{name}/"
        names.append(name)
        if len(names) >= max_files:
            break
    return names


def fetch_repo_context(
    owner: str,
    repo: str,
    *,
    timeout: float = DEFAULT_TIMEOUT_S,
    token: str | None = None,
    http_get: HttpGetFn | None = None,
) -> RepoContext:
    """Fetch structured repository context from GitHub REST API.

    On 403 (rate limit/forbidden), 404 (not found/private), timeout, or network
    error, logs a warning and returns a ``RepoContext`` with ``error`` set
    instead of raising.
    """
    fetched_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    clean_owner = str(owner).strip()
    clean_repo = str(repo).strip()
    html_url = f"https://github.com/{clean_owner}/{clean_repo}"
    headers = _build_headers(token=token)
    getter = http_get or _default_http_get

    # 1. Repository metadata
    meta_url = f"{GITHUB_API_BASE}/repos/{clean_owner}/{clean_repo}"
    try:
        status, meta = getter(meta_url, headers, timeout)
    except Exception as exc:
        err_msg = f"GitHub API request failed ({type(exc).__name__}) for '{clean_owner}/{clean_repo}'."
        logger.warning("%s", err_msg)
        return RepoContext(owner=clean_owner, repo=clean_repo, url=html_url, fetched_at=fetched_at, error=err_msg)

    if status == 404:
        err_msg = f"GitHub API 404: repository '{clean_owner}/{clean_repo}' not found or private."
        logger.warning("%s", err_msg)
        return RepoContext(owner=clean_owner, repo=clean_repo, url=html_url, fetched_at=fetched_at, error=err_msg)
    if status == 403:
        err_msg = f"GitHub API 403: rate limit exceeded or access forbidden for '{clean_owner}/{clean_repo}'."
        logger.warning("%s", err_msg)
        return RepoContext(owner=clean_owner, repo=clean_repo, url=html_url, fetched_at=fetched_at, error=err_msg)
    if status != 200 or not isinstance(meta, dict):
        err_msg = f"GitHub API HTTP {status}: unable to fetch metadata for '{clean_owner}/{clean_repo}'."
        logger.warning("%s", err_msg)
        return RepoContext(owner=clean_owner, repo=clean_repo, url=html_url, fetched_at=fetched_at, error=err_msg)

    description = str(meta.get("description") or "").strip()
    topics = [str(t).strip() for t in (meta.get("topics") or []) if str(t).strip()]
    if topics:
        topic_str = f"Topics: {', '.join(topics[:8])}"
        description = f"{description} ({topic_str})" if description else topic_str

    default_branch = str(meta.get("default_branch") or "main").strip()
    primary_lang = str(meta.get("language") or "").strip()
    languages = [primary_lang] if primary_lang else []
    canonical_url = str(meta.get("html_url") or html_url).strip()

    # 2. README.md (best-effort; missing README is non-fatal)
    readme_excerpt = ""
    try:
        r_status, r_data = getter(f"{meta_url}/readme", headers, timeout)
        if r_status == 200:
            readme_excerpt = _decode_readme(r_data)
    except Exception as exc:
        logger.warning("GitHub README fetch failed (%s) for '%s/%s'.", type(exc).__name__, clean_owner, clean_repo)

    # 3. Top-level file tree (best-effort; non-fatal)
    key_files: list[str] = []
    try:
        c_status, c_data = getter(f"{meta_url}/contents", headers, timeout)
        if c_status == 200:
            key_files = _extract_key_files(c_data)
    except Exception as exc:
        logger.warning("GitHub contents fetch failed (%s) for '%s/%s'.", type(exc).__name__, clean_owner, clean_repo)

    return RepoContext(
        owner=clean_owner,
        repo=clean_repo,
        description=description,
        default_branch=default_branch,
        languages=languages,
        readme_excerpt=readme_excerpt,
        key_files=key_files,
        url=canonical_url,
        fetched_at=fetched_at,
        error=None,
    )


def fetch_github_evidence(
    repo_or_url: str | None,
    *,
    timeout: float = DEFAULT_TIMEOUT_S,
    token: str | None = None,
    http_get: HttpGetFn | None = None,
) -> list[EvidenceItem]:
    """Fetch GitHub repo context formatted as ``[API1]`` EvidenceItem(s).

    Returns an empty list (and logs a warning) on invalid input, 403, 404, or
    network timeout — never crashes the pipeline.
    """
    parsed = parse_github_repo(repo_or_url)
    if parsed is None:
        if repo_or_url:
            logger.warning("Invalid GitHub repository specifier: '%s'.", repo_or_url)
        return []

    owner, repo = parsed
    ctx = fetch_repo_context(owner, repo, timeout=timeout, token=token, http_get=http_get)
    if ctx.error:
        return []

    parts = [f"{ctx.owner}/{ctx.repo}"]
    if ctx.description:
        parts.append(ctx.description)
    if ctx.languages:
        parts.append(f"Languages: {', '.join(ctx.languages)}")
    if ctx.key_files:
        parts.append(f"Key files: {', '.join(ctx.key_files[:8])}")
    if ctx.readme_excerpt:
        parts.append(f"README: {ctx.readme_excerpt}")

    return [
        EvidenceItem(
            id="API1",
            source_type="api",
            label=f"github:{ctx.owner}/{ctx.repo}",
            content=" | ".join(parts),
            metadata={
                "url": ctx.url,
                "default_branch": ctx.default_branch,
                "fetched_at": ctx.fetched_at,
            },
        )
    ]
