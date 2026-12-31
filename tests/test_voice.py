"""Spoken questions, with a made-up speech model."""
import re
from types import SimpleNamespace

import openai
import pytest

from src import voice


@pytest.fixture
def speech(monkeypatch):
    """A speech model that says what is put in heard, and an LLM that writes everything as "تنخواہ دو لاکھ"."""
    heard, asked = ["तनख़्वाह दो लाख"], []
    create = lambda **options: heard.append(options["prompt"]) or SimpleNamespace(text=heard[0])
    monkeypatch.setattr(openai, "OpenAI", lambda: SimpleNamespace(audio=SimpleNamespace(transcriptions=SimpleNamespace(create=create))))
    monkeypatch.setattr(voice, "get_llm", lambda: SimpleNamespace(invoke=lambda prompt: asked.append(prompt) or SimpleNamespace(content="تنخواہ دو لاکھ")))
    return heard, asked


@pytest.mark.parametrize("language", ["urdu", None])
def test_spoken_urdu_never_comes_back_in_hindi_script(speech, language):
    assert voice.transcribe(b"sound", language=language) == "تنخواہ دو لاکھ" and "तनख़्वाह दो लाख" in speech[1][0]


def test_other_speech_is_left_as_it_was_heard(speech):
    speech[0][0] = "My salary is 2 lakh"
    assert voice.transcribe(b"sound") == "My salary is 2 lakh" and not speech[1]


@pytest.mark.parametrize("hint", [voice.HINT, voice.FORM_HINT])
def test_the_hint_is_in_the_script_of_the_page(speech, hint):
    for language in ("english", "urdu", "roman_urdu"):
        voice.transcribe(b"sound", language=language, hint=hint)
    assert speech[0][1:] == [hint[0], hint[1], hint[1]] and hint[0].isascii() and not re.search("[A-Za-z]", hint[1])


def test_no_sound_or_too_much_is_not_sent(speech):
    assert voice.transcribe(b"") == voice.transcribe(b"x" * (voice.MAX_BYTES + 1)) == "" and not speech[1]
