"""Backend bridge for the Prompt Improver Streamlit UI.

Kept strictly separate from Streamlit UI code so `app/main.py` can be restyled
without touching backend logic. Never logs user messages or secrets.
"""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field
from pathlib import Path
import sys

# Ensure repository root is importable when launched via `streamlit run app/main.py`.
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from src.llm.client import LLMClient, LLMError, MODEL_MAP, resolve_model_name

# Re-export so app/main.py only depends on app/backend.py.
ImproverError = LLMError

LANGUAGE_OPTIONS: dict[str, str] = {
    "en": "English",
    "tr": "Türkçe",
}

MODEL_OPTIONS: dict[str, str] = {
    key: f"{key.capitalize()} ({model_id})"
    for key, model_id in MODEL_MAP.items()
}

_LANG_LABELS: dict[str, str] = {
    "en": "English",
    "tr": "Turkish (Türkçe)",
}

_PLACEHOLDER_SYSTEM_PROMPT = (
    "You are Prompt Improver, an expert prompt engineer. "
    "Rewrite the user's rough request into a clear, actionable, well-structured prompt "
    "formatted in Markdown with concise sections: "
    "**Role**, **Context**, **Task**, **Constraints**, **Output Format**, and **Acceptance Criteria**. "
    "Respond strictly in {language_label}. Do not include meta commentary or thinking traces."
)


@dataclass
class ImproverResponse:
    """Structured return object consumed by the UI layer."""

    stream: Iterator[str]
    sources: list[dict[str, str]] = field(default_factory=list)
    model_id: str = ""
    lang: str = "en"


def _normalize_lang(lang: str) -> str:
    """Normalize display labels or language codes to 'en' or 'tr'."""
    cleaned = (lang or "en").strip().lower()
    if cleaned in ("tr", "turkish", "türkçe", "turkce"):
        return "tr"
    return "en"


def run_improver(
    request: str,
    lang: str = "en",
    model: str = "base",
    uploads: Sequence[object] | None = None,
    repo_url: str | None = None,
) -> ImproverResponse:
    """Run the prompt improver for a user request and return a streaming response.

    Parameters
    ----------
    request:
        Raw user prompt or task description.
    lang:
        Target output language ('en' / 'tr' or display label 'English' / 'Türkçe').
    model:
        Logical model switch ('base' or 'tuned').
    uploads:
        Optional uploaded file objects/paths (accepted as placeholder; not processed yet).
    repo_url:
        Optional GitHub repository URL (accepted as placeholder; not fetched yet).
    """
    cleaned_request = (request or "").strip()
    if not cleaned_request:
        raise ImproverError("Please enter a prompt or task description first.")

    lang_code = _normalize_lang(lang)
    model_key = (model or "base").strip().lower()
    model_id = resolve_model_name(model_key)

    # Placeholders intentionally unused until the RAG pipeline is wired in.
    _ = uploads
    _ = repo_url

    # TODO: Replace this direct LLMClient call with `src.rag.improve_prompt(
    #     request=cleaned_request,
    #     lang=lang_code,
    #     uploads=uploads,
    #     repo_url=repo_url,
    #     model=model_key,
    # )` once retrieval, SQLite patterns, GitHub client, and evidence packs are ready.
    system_prompt = _PLACEHOLDER_SYSTEM_PROMPT.format(
        language_label=_LANG_LABELS[lang_code]
    )
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": cleaned_request},
    ]

    client = LLMClient()
    token_stream = client.stream_chat(messages=messages, model=model_key)

    return ImproverResponse(
        stream=token_stream,
        sources=[],
        model_id=model_id,
        lang=lang_code,
    )
