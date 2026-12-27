"""Query rewriting for English and Turkish with swappable LLM callable and safe fallback."""

from __future__ import annotations

import logging
from typing import Callable

logger = logging.getLogger(__name__)

_SYSTEM_PROMPTS: dict[str, str] = {
    "en": (
        "Rewrite the user's search query into a clear, concise, keyword-rich retrieval query "
        "in English. Preserve technical terms and exact IDs. Return ONLY the rewritten query."
    ),
    "tr": (
        "Kullanıcının arama sorgusunu Türkçe olarak açık, kısa ve anahtar kelime açısından zengin "
        "bir arama sorgusuna dönüştür. Teknik terimleri ve kimlik kodlarını koru. "
        "SADECE yeniden yazılmış sorguyu döndür."
    ),
}


def _default_llm_call(system_prompt: str, user_query: str, timeout: float = 10.0) -> str:
    """Lazy wrapper around src.llm.client.LLMClient so no network/client is initialized on import."""
    from src.llm.client import LLMClient  # lazy import

    client = LLMClient(timeout=timeout)
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_query},
    ]
    if hasattr(client, "chat"):
        return str(client.chat(messages))
    if hasattr(client, "complete"):
        return str(client.complete(messages))
    raise RuntimeError("LLMClient does not expose a supported completion method.")


def rewrite_query(
    query: str,
    lang: str = "en",
    *,
    enabled: bool = True,
    llm_callable: Callable[[str, str], str] | None = None,
    timeout: float = 10.0,
) -> str:
    """Rewrite a search query for English or Turkish retrieval.

    Falls back to the original query on any error, timeout, or empty output.
    Never logs secrets.
    """
    original = str(query).strip()
    if not enabled or not original:
        return original

    norm_lang = (lang or "en").strip().lower()
    system_prompt = _SYSTEM_PROMPTS.get(norm_lang, _SYSTEM_PROMPTS["en"])

    try:
        if llm_callable is not None:
            rewritten = llm_callable(system_prompt, original)
        else:
            rewritten = _default_llm_call(system_prompt, original, timeout=timeout)

        cleaned = str(rewritten).strip().strip('"').strip("'")
        if not cleaned:
            logger.warning("Query rewrite returned empty output; falling back to original query.")
            return original
        return cleaned
    except Exception as exc:
        logger.warning(
            "Query rewrite failed (%s); falling back to original query.",
            type(exc).__name__,
        )
        return original
