"""Local mode: answers without an online model."""
from pathlib import Path

import pytest

from src import local_mode as p, retrieval
from src.file_intake import PayDetails


@pytest.fixture(autouse=True)
def no_openai(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("local mode must not contact an online model")
    monkeypatch.setattr("src.agent.get_llm", forbidden)
    monkeypatch.setattr(retrieval, "vector_store", forbidden)


def test_scores_on_questions_the_model_has_never_seen():
    training = {q.lower().strip("؟? ") for _, _, q in p.read_questions() + p.read_questions(p.FBR_QUESTIONS)}
    import json
    for name in ("test_set", "fresh_set", "final_set"):
        assert not training & {q["question"].lower().strip("؟? ") for q in json.loads(Path(f"evaluation/{name}.json").read_text(encoding="utf-8"))}
    kinds, languages, places, words = p.score()
    assert sum(kinds) >= 90 and sum(languages) >= 98 and sum(x[3] for x in places) >= 55 > sum(words)


@pytest.mark.parametrize("question,expected", [
    ("Salary 1.5 lakh a month", ([150_000], "monthly", [])),
    ("meri tankhwah dedh lakh mahana hai", ([150_000], "monthly", [])),
    ("ڈھائی لاکھ سالانہ", ([250_000], "yearly", [])),
    ("1 lakh 20 hazar mahana, tax year 2026", ([120_000], "monthly", [2026])),
    ("Rs. 2,400,000 per year for 2026 and 2027", ([2_400_000], "yearly", [2026, 2027])),
    ("۱۵۰۰۰۰ ماہانہ", ([150_000], "monthly", [])),
    ("200000 with 300000 bonus", ([200_000, 300_000], None, [])),
])
def test_salary_in_a_question(question, expected):
    assert p.read_salary(question) == expected


def test_a_calculation_and_a_follow_up():
    first = p.ask("My salary is 175,000, how much tax will I pay in 2027?")
    assert first["outcome"] == "asked" and first["choices"] == ["monthly", "yearly"]
    history = [{"role": "user", "content": "My salary is 175,000, how much tax will I pay in 2027?"},
               {"role": "assistant", "content": first["answer"], "outcome": "asked", "language": "english"}]
    second = p.ask("monthly", history)
    assert second["calculation"][0].total_tax == 105_000 and second["sources"] and second["language"] == "english"


def test_a_file_is_compared():
    pay = PayDetails("slip.pdf", "salary_slip", 150_000, "monthly", 9_000, "monthly", 2027)
    result = p.ask("Did my employer deduct the right tax?", facts=pay)
    assert result["comparison"][0] == "more" and "3,000" in result["answer"]


def test_rules_are_quoted_and_other_things_are_not_answered():
    rule = p.ask("Zakat dene se tax kam hota hai?")
    assert rule["language"] == "roman_urdu" and rule["sources"][0]["section"].startswith("Section 60.")
    assert p.ask("Hello")["outcome"] == "chat" and p.ask("Write me a poem about rain")["outcome"] == "out_of_scope"
    assert p.ask("How much tax on 5 lakh and 6 lakh a month?")["outcome"] == "asked"


def test_only_the_sentence_that_fits_best_is_highlighted():
    r = p.ask("What is the penalty for filing my return late?")
    lines = [(s["text"], s["key_line"]) for s in r["sources"] if s["key_line"]]
    assert len(lines) == 1 and lines[0][1] in lines[0][0] and "0.1%" in lines[0][1]


def test_a_salary_with_a_bonus_and_a_comparison_with_another_year():
    first = p.ask("My salary is Rs 200,000 a month and I get a yearly bonus of Rs 300,000. Tax for 2027?")
    assert [(c.annual_income, c.total_tax) for c in first["calculation"]] == [(2_700_000, 216_000)]
    second = p.ask("Compare this with tax year 2026", [{"role": "assistant", "content": first["answer"], "calculation": first["calculation"]}])
    assert [(c.tax_year, c.annual_income) for c in second["calculation"]] == [(2026, 2_700_000), (2027, 2_700_000)]
