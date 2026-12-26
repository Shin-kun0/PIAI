"""Tests for automatic language detection and inline chat-input file attachments."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from app.backend import ImproverResponse
from app.chat_composer import ComposerResult
from app.history_store import load_chats, save_chat
from app.lang_detect import detect_language
from app.main import _extract_chat_submission, _extract_file_names

_APP_PATH = str(Path(__file__).resolve().parent.parent / "app" / "main.py")


def test_detect_language_rules() -> None:
    """detect_language classifies English, Turkish chars, Turkish words, empty, and mixed text."""
    # English prompts
    assert detect_language("Write a Python unit test for the login endpoint") == "en"
    assert detect_language("Summarize this architecture document into bullet points") == "en"

    # Turkish with Turkish-specific characters (ç ğ ı ö ş ü İ)
    assert detect_language("İstanbul için kısa bir gezi planı") == "tr"
    assert detect_language("Güzel") == "tr"
    assert detect_language("çok iyi") == "tr"

    # Turkish with common words only (no special Turkish letters)
    assert detect_language("bana bir hikaye yaz") == "tr"
    assert detect_language("bu ve ama gibi") == "tr"

    # Single common word alone should not false-positive
    assert detect_language("This is a bir test") == "en"

    # Empty / whitespace / non-string falls back to default without raising
    assert detect_language("") == "en"
    assert detect_language("   \n\t ") == "en"
    assert detect_language("", default="tr") == "tr"
    assert detect_language(None) == "en"  # type: ignore[arg-type]

    # Mixed text containing Turkish-specific letters detects Turkish
    assert detect_language("Refactor this Python API için unit test") == "tr"


def test_extract_chat_submission_and_file_names() -> None:
    """_extract_chat_submission handles None, str, ChatInputValue-like objects, and dicts."""
    assert _extract_chat_submission(None) == ("", [])
    assert _extract_chat_submission("  hello world  ") == ("hello world", [])

    fake_file_1 = SimpleNamespace(name="spec.pdf", read=lambda: b"secret-bytes")
    fake_file_2 = SimpleNamespace(name="folder/notes.txt", read=lambda: b"more-bytes")

    obj_submission = SimpleNamespace(text="  review these files ", files=[fake_file_1, fake_file_2])
    text, files = _extract_chat_submission(obj_submission)
    assert text == "review these files"
    assert files == [fake_file_1, fake_file_2]
    assert _extract_file_names(files) == ["spec.pdf", "notes.txt"]

    dict_submission = {"text": "", "files": [fake_file_1]}
    d_text, d_files = _extract_chat_submission(dict_submission)
    assert d_text == ""
    assert len(d_files) == 1


def test_history_store_saves_only_attachment_names(tmp_path: Path) -> None:
    """Chat history persists attachment filenames only, never file bytes."""
    chats_file = tmp_path / "chats.json"
    saved = save_chat(
        {
            "id": "att-1",
            "model": "base",
            "language": "en",
            "messages": [
                {
                    "role": "user",
                    "content": "Summarize attached doc",
                    "attachments": ["C:/secret/path/report.pdf", "notes.txt"],
                },
                {"role": "assistant", "content": "Improved summary prompt"},
            ],
        },
        path=chats_file,
    )
    assert saved is not None
    loaded = load_chats(path=chats_file)
    assert loaded[0]["messages"][0]["attachments"] == ["report.pdf", "notes.txt"]


def test_apptest_auto_detects_language_and_has_no_sidebar_language_or_uploader(
    tmp_path: Path,
) -> None:
    """App has no Language selectbox or sidebar uploader, and passes detected lang to backend."""
    chats_file = tmp_path / "chats.json"
    prefs_file = tmp_path / "prefs.json"
    calls: list[dict[str, object]] = []

    def fake_run_improver(
        request: str,
        lang: str = "en",
        *,
        thinking: bool = False,
        web_search: bool = False,
        personality: str = "",
        extra_constraints: str = "",
        reply_structure: str = "",
        uploads: object = None,
        repo_url: str | None = None,
        model: str = "tuned",
    ) -> ImproverResponse:
        calls.append(
            {
                "request": request,
                "lang": lang,
                "thinking": thinking,
                "web_search": web_search,
                "uploads": uploads,
            }
        )
        return ImproverResponse(
            stream=iter([f"Improved ({lang}): {request}"]),
            sources=[],
            warnings=[],
            model_id="piai-tuned",
            lang=lang,
        )

    composer_queue: list[ComposerResult] = []

    def fake_composer(**kwargs: object) -> ComposerResult:
        if composer_queue:
            return composer_queue.pop(0)
        return ComposerResult(submitted=False)

    with (
        patch("app.history_store.DEFAULT_CHATS_FILE", chats_file),
        patch("app.ui_prefs.DEFAULT_PREFS_FILE", prefs_file),
        patch("app.backend.run_improver", side_effect=fake_run_improver),
        patch("app.chat_composer.render_chat_composer", side_effect=fake_composer),
    ):
        at = AppTest.from_file(_APP_PATH, default_timeout=10).run()
        assert not at.exception

        # No Language selectbox, no sidebar file uploader, no language pill, no keyboard hint
        assert len(at.sidebar.selectbox) == 0
        assert len(at.sidebar.get("file_uploader")) == 0
        assert not any("Language: auto-detect" in m.value for m in at.markdown)
        assert not any("Press Enter to send" in m.value for m in at.markdown)
        assert not any("pi-input-hint" in m.value for m in at.markdown)
        assert any("pi-pill-dot--model" in m.value for m in at.markdown)

        # Typed Turkish prompt -> detected 'tr'
        composer_queue.append(
            ComposerResult(text="Bana Python için bir çalışma planı yaz", submitted=True)
        )
        at.run()
        assert not at.exception
        assert len(calls) == 1
        assert calls[0]["lang"] == "tr"

        # Typed English prompt -> detected 'en'
        composer_queue.append(
            ComposerResult(text="Create a concise checklist for API security review", submitted=True)
        )
        at.run()
        assert not at.exception
        assert len(calls) == 2
        assert calls[1]["lang"] == "en"
