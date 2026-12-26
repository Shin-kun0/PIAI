"""Backend bridge for the Prompt Improver Streamlit UI.

Connects the UI to the real `feature/lead-core` + `dev` RAG pipeline
(`src.rag.pipeline.improve_prompt`) without modifying retrieval, the model,
or the prompt template. Reads Ollama URL and model name from `.env` config
(defaulting to `piai-v2`). Never logs user messages or secrets.
"""

from __future__ import annotations

import base64
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field
import inspect
import io
import os
from pathlib import Path
import socket
import sys
import tempfile
import urllib.error
import xml.etree.ElementTree as ET
import zipfile

# Ensure repository root is importable when launched via `streamlit run app/main.py`.
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from src.llm.client import (
    DEFAULT_BASE_URL,
    LLMConnectionError,
    LLMError,
    LLMModelNotFoundError,
    LLMTimeoutError,
    load_llm_config,
)
from src.rag.pipeline import improve_prompt, parse_repo_url
from src.types import ImprovedPrompt

# Re-export so app/main.py only depends on app/backend.py.
ImproverError = LLMError

FALLBACK_OLLAMA_MODEL = "piai-v2"
MAX_UPLOAD_TEXT_CHARS = 6000

LANGUAGE_OPTIONS: dict[str, str] = {
    "en": "English",
    "tr": "Türkçe",
}


def get_runtime_llm_config() -> tuple[str, str]:
    """Read (base_url, model_id) from `.env` / environment via `load_llm_config()`."""
    cfg = load_llm_config()
    env_model = (os.getenv("LLM_MODEL") or "").strip()
    model_id = env_model or FALLBACK_OLLAMA_MODEL
    base_url = (cfg.base_url or DEFAULT_BASE_URL).strip()
    return base_url, model_id


def get_configured_model_id() -> str:
    """Return the active Ollama model ID configured in `.env` (default: `piai-v2`)."""
    _, model_id = get_runtime_llm_config()
    return model_id


DEFAULT_MODEL = get_configured_model_id()
DEFAULT_MODEL_ID = DEFAULT_MODEL

MODEL_OPTIONS: dict[str, str] = {
    DEFAULT_MODEL: DEFAULT_MODEL_ID,
}


@dataclass
class ImproverResponse:
    """Structured return object consumed by the UI layer."""

    stream: Iterator[str]
    sources: list[dict[str, str]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    model_id: str = DEFAULT_MODEL_ID
    lang: str = "en"


def _normalize_lang(lang: str) -> str:
    """Normalize display labels or language codes to 'en' or 'tr'."""
    cleaned = (lang or "en").strip().lower()
    if cleaned in ("tr", "turkish", "türkçe", "turkce"):
        return "tr"
    return "en"


def _format_improved_prompt(result: ImprovedPrompt) -> str:
    """Format a structured ImprovedPrompt into Markdown for display and download."""
    sections: list[tuple[str, str]] = []

    if result.role:
        sections.append(("## Role", result.role))
    if result.context:
        sections.append(("## Context", result.context))
    if result.task:
        sections.append(("## Task", result.task))
    if result.constraints:
        sections.append(
            ("## Constraints", "\n".join(f"- {item}" for item in result.constraints))
        )
    if result.output_format:
        sections.append(("## Output format", result.output_format))
    if result.acceptance_criteria:
        sections.append(
            (
                "## Acceptance criteria",
                "\n".join(f"- {item}" for item in result.acceptance_criteria),
            )
        )
    if result.assumptions:
        sections.append(
            (
                "## Assumptions / Open questions",
                "\n".join(f"- {item}" for item in result.assumptions),
            )
        )

    return "\n\n".join(f"{header}\n{body}" for header, body in sections).strip()


def _extract_docx_text(raw_bytes: bytes) -> str:
    """Extract plain text from a .docx payload using stdlib zipfile + ElementTree."""
    with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
        xml_bytes = zf.read("word/document.xml")
    root = ET.fromstring(xml_bytes)
    paragraphs: list[str] = []
    for para in root.iter():
        if para.tag.endswith("}p") or para.tag == "p":
            texts = [
                node.text
                for node in para.iter()
                if (node.tag.endswith("}t") or node.tag == "t") and node.text
            ]
            line = "".join(texts).strip()
            if line:
                paragraphs.append(line)
    return "\n".join(paragraphs).strip()


def _extract_pdf_text(raw_bytes: bytes) -> str:
    """Extract plain text from a .pdf payload using `src.ingest.pipeline.extract_pdf_pages`."""
    from src.ingest.pipeline import extract_pdf_pages

    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as handle:
            handle.write(raw_bytes)
            tmp_path = Path(handle.name)
        pages = extract_pdf_pages(tmp_path)
        return "\n\n".join(
            str(p.get("text") or "").strip() for p in pages if str(p.get("text") or "").strip()
        ).strip()
    finally:
        if tmp_path is not None and tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass


def _extract_uploads(
    uploads: Sequence[object] | None,
) -> tuple[list[str], list[str], list[str]]:
    """Extract text from uploaded files and return (upload_names, excerpts, warnings)."""
    if not uploads:
        return [], [], []

    names: list[str] = []
    excerpts: list[str] = []
    warnings: list[str] = []

    for item in uploads:
        name = ""
        raw_bytes: bytes | None = None

        if isinstance(item, dict):
            name = Path(str(item.get("name") or "").strip()).name
            if item.get("oversized"):
                warnings.append(f"Skipped `{name}` because it exceeds the 5 MB upload limit.")
                continue
            b64 = str(item.get("content_b64") or "").strip()
            if b64:
                try:
                    raw_bytes = base64.b64decode(b64)
                except Exception:
                    warnings.append(f"Could not decode uploaded file `{name}`.")
                    continue
        elif isinstance(item, str):
            path = Path(item.strip())
            name = path.name
            if path.is_file():
                try:
                    raw_bytes = path.read_bytes()
                except OSError:
                    warnings.append(f"Could not read uploaded file `{name}`.")
                    continue
        else:
            raw_name = getattr(item, "name", None)
            if isinstance(raw_name, str) and raw_name.strip():
                name = Path(raw_name.strip()).name
            getvalue = getattr(item, "getvalue", None)
            if callable(getvalue):
                try:
                    raw_bytes = bytes(getvalue())
                except Exception:
                    raw_bytes = None

        if not name:
            continue
        names.append(name)

        if raw_bytes is None:
            continue

        suffix = Path(name).suffix.lower()
        try:
            if suffix == ".txt":
                text = raw_bytes.decode("utf-8", errors="replace").strip()
            elif suffix == ".docx":
                text = _extract_docx_text(raw_bytes)
            elif suffix == ".pdf":
                text = _extract_pdf_text(raw_bytes)
            else:
                warnings.append(f"Unsupported file format for `{name}` (supported: .txt, .docx, .pdf).")
                continue
        except ImportError as exc:
            missing = getattr(exc, "name", None) or str(exc)
            warnings.append(
                f"Could not extract text from `{name}` because `{missing}` is not installed."
            )
            continue
        except Exception as exc:
            warnings.append(f"Could not read text from `{name}` ({type(exc).__name__}).")
            continue

        if text:
            clipped = text[:MAX_UPLOAD_TEXT_CHARS]
            excerpts.append(f"[Attached file: {name}]\n{clipped}")
        else:
            warnings.append(f"Uploaded file `{name}` contained no extractable text.")

    return names, excerpts, warnings


def _merge_sources(
    result: ImprovedPrompt,
    repo_url: str | None,
) -> list[dict[str, str]]:
    """Combine `result.sources` (GitHub + web links) with non-URL RAG evidence citations."""
    sources: list[dict[str, str]] = []
    seen_urls: set[str] = set()

    for item in result.sources or []:
        if not isinstance(item, dict):
            continue
        title = str(item.get("title") or item.get("url") or "").strip()
        url = str(item.get("url") or "").strip()
        if not (title or url):
            continue
        if url:
            seen_urls.add(url)
        sources.append({"title": title or url, "url": url})

    canonical_repo_url = ""
    parsed_repo = parse_repo_url(repo_url)
    if parsed_repo is not None:
        canonical_repo_url = f"https://github.com/{parsed_repo[0]}/{parsed_repo[1]}"

    for eid, summary in (result.evidence or {}).items():
        # Skip API# entries already surfaced as clickable links in result.sources
        if eid.upper().startswith("API") and seen_urls:
            continue
        raw = str(summary or "").strip()
        if " — " in raw:
            label, excerpt = raw.split(" — ", 1)
            title = f"{eid}: {label.strip()}"
            snippet = excerpt.strip()
        else:
            title = f"{eid}: {raw}" if raw else eid
            snippet = ""

        url = canonical_repo_url if eid.upper().startswith("API") and canonical_repo_url else ""
        entry: dict[str, str] = {"title": title, "url": url}
        if snippet:
            entry["summary"] = snippet[:220] + ("…" if len(snippet) > 220 else "")
        sources.append(entry)

    return sources


def _translate_ollama_error(exc: Exception, base_url: str, model_id: str) -> ImproverError:
    """Convert urllib/socket/HTTP errors from `_call_llm_ollama` into clear UI messages."""
    if isinstance(exc, LLMError):
        return exc

    if isinstance(exc, urllib.error.HTTPError):
        status = exc.code
        body = ""
        try:
            body = exc.read().decode("utf-8", errors="replace").lower()
        except Exception:
            pass
        if status == 404 or "not found" in body:
            return LLMModelNotFoundError(
                f"Model `{model_id}` was not found on `{base_url}`. "
                f"Run `ollama list` to check installed models (or create `{model_id}`)."
            )
        return ImproverError(
            f"Ollama at `{base_url}` returned HTTP {status} for model `{model_id}`."
        )

    if isinstance(exc, (TimeoutError, socket.timeout)):
        return LLMTimeoutError(
            f"The request to `{model_id}` at `{base_url}` timed out. "
            "The model may still be loading in memory — please try again."
        )

    if isinstance(exc, (urllib.error.URLError, ConnectionRefusedError, OSError)):
        reason = getattr(exc, "reason", exc)
        if isinstance(reason, (TimeoutError, socket.timeout)):
            return LLMTimeoutError(
                f"The request to `{model_id}` at `{base_url}` timed out."
            )
        return LLMConnectionError(
            f"Cannot reach Ollama at `{base_url}` for model `{model_id}`. "
            "Make sure Ollama is running (`ollama serve`) and try again."
        )

    return ImproverError(f"Backend pipeline error: {exc}")


def run_improver(
    request: str,
    lang: str = "en",
    *,
    thinking: bool = False,
    web_search: bool = False,
    personality: str = "",
    extra_constraints: str = "",
    reply_structure: str = "",
    uploads: Sequence[object] | None = None,
    repo_url: str | None = None,
    github_token: str | None = None,
    model: str | None = None,
) -> ImproverResponse:
    """Run the real Prompt Improver RAG pipeline (`src.rag.pipeline.improve_prompt`).

    Parameters
    ----------
    request:
        Raw user prompt or task description.
    lang:
        Target output language ('en' / 'tr' or display label 'English' / 'Türkçe').
    thinking:
        Passed directly to `improve_prompt(..., thinking=thinking)` (Ollama `think` flag).
    web_search:
        Passed directly to `improve_prompt(..., web_search=web_search)` (`ddgs` search).
    personality:
        Optional user-configured personality/tone preference.
    extra_constraints:
        Optional user-configured extra constraints.
    reply_structure:
        Optional user-configured reply structure preference.
    uploads:
        Optional uploaded files (composer `{name, content_b64}` dicts, file paths, or file-like objects).
    repo_url:
        Optional GitHub repository URL or 'owner/repo'.
    model:
        Optional override; defaults to `LLM_MODEL` from `.env` (`piai-v2`).
    """
    cleaned_request = (request or "").strip()
    if not cleaned_request:
        raise ImproverError("Please enter a prompt or task description first.")

    lang_code = _normalize_lang(lang)
    base_url, configured_model = get_runtime_llm_config()
    model_id = (model or "").strip() or configured_model

    clean_personality = str(personality or "").strip()
    clean_constraints = str(extra_constraints or "").strip()
    clean_structure = str(reply_structure or "").strip()

    upload_names, upload_excerpts, upload_warnings = _extract_uploads(uploads)
    effective_request = cleaned_request

    sig_params = inspect.signature(improve_prompt).parameters
    extra_kwargs: dict[str, object] = {}
    pref_lines: list[str] = []
    if clean_personality:
        if "personality" in sig_params:
            extra_kwargs["personality"] = clean_personality
        else:
            pref_lines.append(f"- Personality: {clean_personality}")
    if clean_constraints:
        if "extra_constraints" in sig_params:
            extra_kwargs["extra_constraints"] = clean_constraints
        else:
            pref_lines.append(f"- Extra constraints: {clean_constraints}")
    if clean_structure:
        if "reply_structure" in sig_params:
            extra_kwargs["reply_structure"] = clean_structure
        else:
            pref_lines.append(f"- Reply structure: {clean_structure}")

    clean_gh_token = str(github_token or "").strip() or None
    if clean_gh_token and "github_token" in sig_params:
        extra_kwargs["github_token"] = clean_gh_token

    if pref_lines:
        effective_request = (
            f"{effective_request}\n\n"
            "User prompt preferences:\n"
            + "\n".join(pref_lines)
        )

    if upload_excerpts:
        effective_request = (
            f"{effective_request}\n\n"
            "Uploaded document context:\n"
            + "\n\n".join(upload_excerpts)
        )

    retrieval_fallback_warning: str | None = None
    try:
        result = improve_prompt(
            request=effective_request,
            lang=lang_code,
            uploads=upload_names or None,
            repo_url=(repo_url or "").strip() or None,
            model=model_id,
            thinking=bool(thinking),
            web_search=bool(web_search),
            **extra_kwargs,
        )
    except ModuleNotFoundError as exc:
        missing = getattr(exc, "name", None) or str(exc)
        retrieval_fallback_warning = (
            f"Document retrieval skipped because `{missing}` is not installed in this environment "
            "(continuing with SQLite patterns, GitHub/web sources, and Ollama)."
        )
        try:
            result = improve_prompt(
                request=effective_request,
                lang=lang_code,
                uploads=upload_names or None,
                repo_url=(repo_url or "").strip() or None,
                model=model_id,
                thinking=bool(thinking),
                web_search=bool(web_search),
                retrieve_fn=lambda *_args, **_kwargs: [],
                **extra_kwargs,
            )
        except Exception as inner_exc:
            raise _translate_ollama_error(inner_exc, base_url, model_id) from None
    except Exception as exc:
        raise _translate_ollama_error(exc, base_url, model_id) from None

    formatted = _format_improved_prompt(result)
    sources = _merge_sources(result, repo_url)
    warnings: list[str] = []
    for w in (
        ([retrieval_fallback_warning] if retrieval_fallback_warning else [])
        + upload_warnings
        + list(result.warnings or result.limitations or [])
    ):
        text = str(w or "").strip()
        if text and text not in warnings:
            warnings.append(text)

    def _single_chunk_stream() -> Iterator[str]:
        if formatted:
            yield formatted

    return ImproverResponse(
        stream=_single_chunk_stream(),
        sources=sources,
        warnings=warnings,
        model_id=model_id,
        lang=lang_code,
    )
