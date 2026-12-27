"""OpenAI-compatible LLM client configured solely from .env.

Supports streaming responses, timeouts, friendly UI-ready error messages,
and verified non-thinking execution against Ollama's OpenAI-compatible API.
"""

from __future__ import annotations

import logging
import os
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv
import openai

logger = logging.getLogger(__name__)

# Single source of truth for logical model switches -> server model IDs.
DEFAULT_BASE_URL = "http://localhost:11434/v1"
DEFAULT_API_KEY = "ollama"
DEFAULT_TIMEOUT_SECONDS = 60.0

MODEL_MAP: dict[str, str] = {
    "base": "qwen3.5:4b",
    "tuned": "piai-tuned",
}

# Verified live on Ollama 0.40.18 (/v1/chat/completions) against both
# `qwen3.5:4b` and `piai-tuned`:
#   - `think=False` and `chat_template_kwargs={"enable_thinking": False}` are
#     ignored by Ollama's OpenAI-compatible endpoint (models still emit
#     `reasoning` tokens).
#   - Passing `"reasoning_effort": "none"` disables thinking cleanly for both
#     models (`reasoning=None`, direct `content` output only).
NO_THINK_EXTRA_BODY: dict[str, object] = {"reasoning_effort": "none"}

_PROJECT_ROOT = Path(__file__).resolve().parents[2]


class LLMError(RuntimeError):
    """Base error carrying a safe, user-facing message (no secrets or tracebacks)."""


class LLMConnectionError(LLMError):
    """Raised when the configured LLM server cannot be reached."""


class LLMTimeoutError(LLMError):
    """Raised when the LLM server does not respond within the timeout window."""


class LLMModelNotFoundError(LLMError):
    """Raised when the requested model does not exist on the LLM server."""


class LLMAuthError(LLMError):
    """Raised when authentication with the LLM server fails."""


@dataclass(frozen=True)
class LLMConfig:
    """Runtime settings loaded from .env."""

    base_url: str
    api_key: str = field(repr=False)
    default_model: str
    timeout: float = DEFAULT_TIMEOUT_SECONDS


def load_llm_config(
    env_path: Path | None = None,
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
) -> LLMConfig:
    """Load LLM configuration strictly from .env / environment keys.

    Keys read: LLM_BASE_URL, LLM_API_KEY, LLM_MODEL.
    Never logs secret values.
    """
    target_env = env_path if env_path is not None else (_PROJECT_ROOT / ".env")
    if target_env.is_file():
        load_dotenv(dotenv_path=target_env, override=False)

    base_url = (os.getenv("LLM_BASE_URL") or "").strip() or DEFAULT_BASE_URL
    api_key = (os.getenv("LLM_API_KEY") or "").strip() or DEFAULT_API_KEY
    env_model = (os.getenv("LLM_MODEL") or "").strip()
    default_model = resolve_model_name(env_model or "base")

    return LLMConfig(
        base_url=base_url,
        api_key=api_key,
        default_model=default_model,
        timeout=timeout,
    )


def resolve_model_name(model: str | None = None) -> str:
    """Map a logical model key ('base' / 'tuned') to its Ollama/server model name."""
    cleaned = (model or "").strip()
    if not cleaned:
        return MODEL_MAP["base"]
    return MODEL_MAP.get(cleaned.lower(), cleaned)


class LLMClient:
    """Thin OpenAI-compatible client with streaming, timeout, and friendly errors."""

    def __init__(
        self,
        config: LLMConfig | None = None,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
    ) -> None:
        self.config = config if config is not None else load_llm_config(timeout=timeout)
        self._client = openai.OpenAI(
            base_url=self.config.base_url,
            api_key=self.config.api_key,
            timeout=self.config.timeout,
            max_retries=0,
        )

    def _translate_error(self, exc: Exception, model_id: str) -> LLMError:
        """Convert SDK/HTTP exceptions into concise, user-friendly errors."""
        base_url = self.config.base_url

        if isinstance(exc, openai.APITimeoutError):
            logger.warning("LLM request timed out (model=%s, timeout=%.1fs)", model_id, self.config.timeout)
            return LLMTimeoutError(
                f"The request to `{model_id}` timed out after {int(self.config.timeout)}s. "
                "The model may still be loading in memory — please try again."
            )

        if isinstance(exc, openai.APIConnectionError):
            logger.warning("LLM server unreachable (base_url=%s, model=%s)", base_url, model_id)
            return LLMConnectionError(
                f"Cannot reach the LLM server at `{base_url}`. "
                "Make sure Ollama is running (`ollama serve`) and try again."
            )

        if isinstance(exc, openai.AuthenticationError):
            logger.warning("LLM authentication failed (base_url=%s)", base_url)
            return LLMAuthError(
                f"Authentication failed for `{base_url}`. Check `LLM_API_KEY` in your `.env` file."
            )

        if isinstance(exc, openai.NotFoundError):
            logger.warning("LLM model not found (model=%s, base_url=%s)", model_id, base_url)
            return LLMModelNotFoundError(
                f"Model `{model_id}` was not found on `{base_url}`. "
                f"Run `ollama list` to check installed models (or pull/create `{model_id}`)."
            )

        if isinstance(exc, openai.APIStatusError):
            status = getattr(exc, "status_code", None)
            err_msg = str(getattr(exc, "message", "") or "").lower()
            if status == 404 or "not found" in err_msg or "does not exist" in err_msg:
                logger.warning("LLM model not found via status %s (model=%s)", status, model_id)
                return LLMModelNotFoundError(
                    f"Model `{model_id}` was not found on `{base_url}`. "
                    f"Run `ollama list` to check installed models (or pull/create `{model_id}`)."
                )
            logger.warning("LLM HTTP error (status=%s, model=%s)", status, model_id)
            return LLMError(
                f"The LLM server at `{base_url}` returned HTTP {status} for model `{model_id}`."
            )

        if isinstance(exc, openai.APIError):
            logger.warning("LLM API error (type=%s, model=%s)", type(exc).__name__, model_id)
            return LLMError(
                f"Unexpected error from the LLM server at `{base_url}` for model `{model_id}`."
            )

        logger.warning("Unexpected LLM client failure (type=%s, model=%s)", type(exc).__name__, model_id)
        return LLMError(
            f"Could not complete the request for `{model_id}`. Check that the LLM server is healthy."
        )

    def stream_chat(
        self,
        messages: list[dict[str, str]],
        model: str | None = None,
        temperature: float = 0.2,
        max_tokens: int | None = None,
    ) -> Iterator[str]:
        """Stream assistant content deltas with thinking explicitly disabled.

        Note: Never logs message content or secrets.
        """
        model_id = resolve_model_name(model) if model else self.config.default_model
        kwargs: dict[str, object] = {
            "model": model_id,
            "messages": messages,
            "stream": True,
            "temperature": temperature,
            "extra_body": dict(NO_THINK_EXTRA_BODY),
        }
        if max_tokens is not None:
            kwargs["max_tokens"] = max_tokens

        try:
            stream = self._client.chat.completions.create(**kwargs)
            for chunk in stream:
                if not chunk.choices:
                    continue
                delta = chunk.choices[0].delta
                # Only emit assistant content; never forward reasoning/thinking fields.
                content = getattr(delta, "content", None)
                if content:
                    yield content
        except LLMError:
            raise
        except Exception as exc:
            raise self._translate_error(exc, model_id) from None

    def chat(
        self,
        messages: list[dict[str, str]],
        model: str | None = None,
        temperature: float = 0.2,
        max_tokens: int | None = None,
    ) -> str:
        """Collect a full non-thinking chat completion into a single string."""
        return "".join(
            self.stream_chat(
                messages=messages,
                model=model,
                temperature=temperature,
                max_tokens=max_tokens,
            )
        )
