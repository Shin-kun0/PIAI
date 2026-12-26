"""Web search data source backed by `ddgs` with graceful fallback.

All returned text is untrusted data. Lazy-imports `ddgs` so importing this
module requires no network access or optional dependency at import time.
"""

from __future__ import annotations

import logging
import re
from typing import Any

logger = logging.getLogger(__name__)

DEFAULT_MAX_RESULTS = 3
MAX_SNIPPET_CHARS = 400


def _clean_text(text: Any, max_chars: int = MAX_SNIPPET_CHARS) -> str:
    cleaned = re.sub(r"\s+", " ", str(text or "")).strip()
    if len(cleaned) > max_chars:
        return cleaned[: max_chars - 3].rstrip() + "..."
    return cleaned


def search_web(
    query: str,
    max_results: int = DEFAULT_MAX_RESULTS,
    *,
    ddgs_cls: Any | None = None,
) -> tuple[list[dict[str, str]], str | None]:
    """Run a `ddgs` web search and return ``(results, warning)``.

    Each result dict has keys ``title``, ``url``, and ``snippet`` (plain strings).
    On any error (missing ``ddgs``, network failure, timeout), returns
    ``([], warning_message)`` so the pipeline continues without crashing.
    """
    cleaned_query = str(query or "").strip()
    if not cleaned_query or max_results <= 0:
        return [], None

    try:
        cls = ddgs_cls
        if cls is None:
            from ddgs import DDGS  # lazy import

            cls = DDGS

        raw_results = cls().text(cleaned_query, max_results=max_results) or []
        parsed: list[dict[str, str]] = []
        for item in raw_results:
            if not isinstance(item, dict):
                continue
            title = _clean_text(item.get("title"), max_chars=160)
            url = str(item.get("href") or item.get("url") or "").strip()
            snippet = _clean_text(item.get("body") or item.get("snippet"))
            if not (title or url or snippet):
                continue
            parsed.append({"title": title or url, "url": url, "snippet": snippet})
            if len(parsed) >= max_results:
                break
        return parsed, None
    except Exception as exc:
        warning = f"Web search unavailable ({type(exc).__name__}); continuing without web results."
        logger.warning("%s", warning)
        return [], warning
