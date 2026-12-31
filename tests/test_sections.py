"""Questions that name a section of the Ordinance."""
import pytest

from src import local_mode, retrieval, sections


@pytest.mark.parametrize("question,expected", [
    ("Explain section 149", ("149", None)), ("section 63 ka matlab", ("63", None)), ("سیکشن ۱۴۹ کیا ہے؟", ("149", None)), ("dafa 122 explain karo", ("122", None)),
    ("What is section 114(4)?", ("114", "4")), ("Section 60 D", ("60D", None)), ("u/s 182", ("182", None)), ("section 999", ("999", None)),
    ("section 3 of the sales tax act", None), ("My salary is 150000 a month", None)])
def test_the_section_a_question_names(question, expected):
    assert sections.named(question) == expected


@pytest.mark.parametrize("number", sections.EXPLAINED)
def test_every_point_rests_on_words_of_the_law(number):
    for language in sections.LANGUAGES:
        points, passages = sections.explain(number, language)
        assert len(points) == len(sections.EXPLAINED[number]) and all("[1]" in p or "[" in p for p in points)
        assert all(p["key_line"] in p["text"] for p in passages)


def test_a_point_is_dropped_when_the_law_no_longer_has_its_words(monkeypatch):
    old = retrieval.load_chunks()
    monkeypatch.setattr(retrieval, "load_chunks", lambda: [{**c, "text": c["text"].replace("sixty days", "ninety days").replace("[sixty] days", "[ninety] days")} for c in old])
    points, _ = sections.explain("170", "english")
    assert len(points) == 2 and not any("60 days" in p for p in points)


@pytest.mark.parametrize("question,language,words", [
    ("Explain section 149", "english", "in simple words"), ("section 177 samjhao", "roman_urdu", "aasan alfaz"), ("سیکشن 182 سمجھائیں", "urdu", "آسان الفاظ")])
def test_local_mode_explains_a_section(question, language, words):
    r = local_mode.ask(question)
    assert r["outcome"] == "answered" and r["language"] == language and words in r["answer"] and r["sources"]


def test_a_section_without_an_explanation_and_one_that_does_not_exist():
    r = local_mode.ask("Explain section 21")
    assert "word for word" in r["answer"] and all(s["section"].startswith("Section 21.") for s in r["sources"])
    assert local_mode.ask("Explain section 999")["outcome"] == "not_found"


def test_a_sub_section_is_among_the_passages():
    assert any("(4) Subject to sub-section (5)" in p["text"] for p in sections.passages("114", "4"))


def test_a_salary_beside_a_section_is_still_calculated():
    assert local_mode.ask("Under section 149, how much tax on a salary of 150,000 a month?")["calculation"]
