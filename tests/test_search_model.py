"""Search by meaning with the fine-tuned model in data/search_model."""
import json

import numpy as np
import pytest

from src import local_mode, memory, retrieval, search_model

pytestmark = pytest.mark.skipif(not search_model.available(), reason="data/search_model is not here")


@pytest.mark.parametrize("question,section", [
    ("Company ne zyada tax kaat liya, wapas kaise milega?", "Section 170."),
    ("زکوٰۃ دینے سے ٹیکس کم ہوتا ہے؟", "Section 60."),
    ("How does my employer work out the tax to take from my pay?", "Section 149."),
])
def test_the_three_languages_find_the_english_law(question, section):
    assert any(c["section"].startswith(section) for c in local_mode.by_meaning(question, 3))


def test_every_passage_has_a_stored_vector_and_a_changed_one_is_read_again(monkeypatch):
    chunks = retrieval.load_chunks()
    with np.load(search_model.FOLDER / "passages.npz") as f:
        assert {search_model._sign(c["text"]) for c in chunks} <= set(f["signs"].tolist())
    read = []
    monkeypatch.setattr(search_model, "embed", lambda text: read.append(text) or np.ones(384, np.float32))
    monkeypatch.setattr(retrieval, "load_chunks", lambda: [*chunks[:3], {**chunks[3], "text": "New words"}])
    assert search_model._passages("another file").shape == (4, 384) and read == ["passage: New words"]


def test_a_text_longer_than_the_model_reads_is_cut():
    assert np.isclose(np.linalg.norm(search_model.embed("passage: " + "income tax return " * 400)), 1)


def test_a_note_comes_back_for_the_same_question_in_other_words():
    memory.add("answer", "When must I file my return?", "It was extended", "english")
    assert memory.notes("Return kab tak file karni hai?") == ["It was extended"]
    assert memory.notes("Is my pension taxed?") == [] == memory.notes("How do I get a refund?")


def test_the_scores_in_the_readme_are_the_measured_ones():
    results = json.loads(open("evaluation/search_model_results.json", encoding="utf-8").read())
    readme = open("README.md", encoding="utf-8").read()
    for name in ("before", "after"):
        for scores in results[name].values():
            assert f"{scores['in the first 3']}/{scores['questions']}" in readme
