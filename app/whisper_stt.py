"""Local speech-to-text fallback using faster-whisper (small, CPU, int8).

- Loads the WhisperModel once and caches it via `@st.cache_resource`.
- Always deletes temporary recorded audio files immediately after transcription.
- Supports EN ('en') and TR ('tr') based on the UI language.
"""

from __future__ import annotations

import base64
from pathlib import Path
import tempfile
from typing import Any

import streamlit as st

WHISPER_MODEL_SIZE = "small"
WHISPER_DEVICE = "cpu"
WHISPER_COMPUTE_TYPE = "int8"
LOCAL_WHISPER_DIR = Path(__file__).resolve().parent.parent / "models" / "faster-whisper-small"


class TranscriptionError(RuntimeError):
    """User-facing error raised when local Whisper transcription fails."""


@st.cache_resource(show_spinner=False)
def load_whisper_model(
    model_size: str = WHISPER_MODEL_SIZE,
    device: str = WHISPER_DEVICE,
    compute_type: str = WHISPER_COMPUTE_TYPE,
) -> Any:
    """Load and cache the faster-whisper model once per server process."""
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise TranscriptionError(
            "Local speech fallback requires `faster-whisper`. "
            "Install it with `pip install faster-whisper`."
        ) from exc

    if (LOCAL_WHISPER_DIR / "model.bin").is_file():
        return WhisperModel(
            str(LOCAL_WHISPER_DIR),
            device=device,
            compute_type=compute_type,
            local_files_only=True,
        )
    return WhisperModel(model_size, device=device, compute_type=compute_type)


def _suffix_for_mime(mime_type: str) -> str:
    cleaned = (mime_type or "").lower()
    if "ogg" in cleaned:
        return ".ogg"
    if "mp4" in cleaned or "m4a" in cleaned:
        return ".m4a"
    if "wav" in cleaned:
        return ".wav"
    return ".webm"


def _normalize_whisper_lang(lang: str | None) -> str:
    cleaned = (lang or "en").strip().lower()
    if cleaned.startswith("tr"):
        return "tr"
    return "en"


def transcribe_audio_bytes(
    audio_bytes: bytes,
    *,
    lang: str = "en",
    mime_type: str = "audio/webm",
    model: Any | None = None,
) -> str:
    """Transcribe raw audio bytes with faster-whisper and delete the temp file afterward."""
    if not audio_bytes:
        raise TranscriptionError("No audio was recorded. Please try again.")

    whisper_lang = _normalize_whisper_lang(lang)
    suffix = _suffix_for_mime(mime_type)
    tmp_path: Path | None = None

    try:
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as handle:
            handle.write(audio_bytes)
            tmp_path = Path(handle.name)

        active_model = model if model is not None else load_whisper_model()
        segments, _info = active_model.transcribe(
            str(tmp_path),
            language=whisper_lang,
            vad_filter=True,
        )
        parts = [str(getattr(seg, "text", "") or "").strip() for seg in segments]
        transcript = " ".join(p for p in parts if p).strip()
        if not transcript:
            raise TranscriptionError("No speech detected in the recording.")
        return transcript
    except TranscriptionError:
        raise
    except Exception as exc:
        raise TranscriptionError(
            f"Local transcription failed ({type(exc).__name__}): {exc}"
        ) from exc
    finally:
        if tmp_path is not None and tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass


def transcribe_base64_audio(
    audio_b64: str,
    *,
    lang: str = "en",
    mime_type: str = "audio/webm",
    model: Any | None = None,
) -> str:
    """Decode base64 audio payload from the browser and transcribe it locally."""
    if not audio_b64 or not audio_b64.strip():
        raise TranscriptionError("Empty audio payload received.")
    try:
        raw_bytes = base64.b64decode(audio_b64)
    except Exception as exc:
        raise TranscriptionError("Could not decode recorded audio.") from exc
    return transcribe_audio_bytes(
        raw_bytes,
        lang=lang,
        mime_type=mime_type,
        model=model,
    )
