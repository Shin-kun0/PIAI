"""Tests for local faster-whisper (small, CPU, int8) speech fallback and UI wiring."""

from __future__ import annotations

import base64
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from app.chat_composer import ComposerResult, _COMPOSER_JS
from app.whisper_stt import (
    WHISPER_COMPUTE_TYPE,
    WHISPER_DEVICE,
    WHISPER_MODEL_SIZE,
    TranscriptionError,
    transcribe_audio_bytes,
    transcribe_base64_audio,
)


def test_whisper_config_and_requirements() -> None:
    """Whisper fallback uses small/cpu/int8 and faster-whisper is in requirements.txt."""
    assert WHISPER_MODEL_SIZE == "small"
    assert WHISPER_DEVICE == "cpu"
    assert WHISPER_COMPUTE_TYPE == "int8"

    req_text = (Path(__file__).resolve().parent.parent / "requirements.txt").read_text(encoding="utf-8")
    assert "faster-whisper" in req_text


def test_transcribe_audio_en_and_tr_deletes_temp_file_on_success_and_error() -> None:
    """Recorded audio temp file is always deleted after transcription (EN & TR, success & failure)."""
    seen_paths: list[Path] = []
    seen_langs: list[str] = []

    class FakeWhisperModel:
        def transcribe(self, path: str, *, language: str, vad_filter: bool = True):
            p = Path(path)
            assert p.is_file()
            seen_paths.append(p)
            seen_langs.append(language)
            if language == "tr":
                return [SimpleNamespace(text="Merhaba dünya")], SimpleNamespace()
            return [SimpleNamespace(text="Hello"), SimpleNamespace(text="world")], SimpleNamespace()

    model = FakeWhisperModel()

    en_text = transcribe_audio_bytes(b"fake-webm-bytes", lang="en-US", model=model)
    assert en_text == "Hello world"
    assert seen_langs[-1] == "en"
    assert not seen_paths[-1].exists()

    tr_b64 = base64.b64encode(b"fake-tr-audio").decode("ascii")
    tr_text = transcribe_base64_audio(tr_b64, lang="tr-TR", mime_type="audio/ogg", model=model)
    assert tr_text == "Merhaba dünya"
    assert seen_langs[-1] == "tr"
    assert not seen_paths[-1].exists()

    # Temp file is also deleted when transcription fails
    failing_paths: list[Path] = []

    class FailingWhisperModel:
        def transcribe(self, path: str, *, language: str, vad_filter: bool = True):
            failing_paths.append(Path(path))
            raise RuntimeError("decode boom")

    with pytest.raises(TranscriptionError, match="decode boom"):
        transcribe_audio_bytes(b"corrupt-audio", lang="en", model=FailingWhisperModel())
    assert len(failing_paths) == 1
    assert not failing_paths[0].exists()


def test_composer_keeps_mic_visible_and_falls_back_on_network_error() -> None:
    """Mic stays visible when Web Speech is unsupported; 'network' error switches to local MediaRecorder."""
    assert 'if (!SpeechRecognition)' in _COMPOSER_JS
    assert 'state.useLocalFallback = true;' in _COMPOSER_JS
    assert 'micBtn.classList.add("is-hidden")' not in _COMPOSER_JS
    assert 'if (code === "network")' in _COMPOSER_JS
    assert 'startLocalRecording' in _COMPOSER_JS
    assert 'setTriggerValue("audio_fallback"' in _COMPOSER_JS
    assert 'data.injectedTranscript' in _COMPOSER_JS


def test_ui_audio_fallback_populates_input_without_auto_sending(logged_in_session) -> None:
    """Local Whisper fallback puts transcript into composer input for review and never auto-sends."""
    b64 = base64.b64encode(b"dummy-audio").decode("ascii")
    composer_calls: list[dict[str, object]] = []
    sent_to_backend: list[str] = []
    queue = [
        ComposerResult(
            submitted=False,
            audio_fallback={"audio_b64": b64, "mime_type": "audio/webm", "lang": "tr"},
        )
    ]

    def fake_composer(**kwargs: object) -> ComposerResult:
        composer_calls.append(dict(kwargs))
        return queue.pop(0) if queue else ComposerResult(submitted=False)

    with (
        patch("app.chat_composer.render_chat_composer", side_effect=fake_composer),
        patch("app.whisper_stt.transcribe_base64_audio", return_value="Python için test yaz") as mock_stt,
        patch("app.backend.run_improver", side_effect=lambda req, **kw: sent_to_backend.append(req)),
    ):
        at = logged_in_session.open_app()
        assert not at.exception
        mock_stt.assert_called_once()
        # Transcript was injected into the composer on rerun
        injected = [c.get("injected_transcript") for c in composer_calls if c.get("injected_transcript")]
        assert len(injected) == 1
        assert injected[0]["text"] == "Python için test yaz"
        # Never auto-sent to backend
        assert sent_to_backend == []
        assert at.session_state["messages"] == []
