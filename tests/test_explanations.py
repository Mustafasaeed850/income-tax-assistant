"""The simple explanations, the allowances, the ways to save tax, the steps to file, and the commands typed in the chat."""
import json
from pathlib import Path

import pytest

from src import commands, filing, local_mode, pay_items, plain_words, retrieval, saving, sections, tax_return, traps
from src.tools_text import TOOLS_TEXT

ITEMS = [i for items in pay_items.ITEMS.values() for i in items]
QUESTIONS = [q["question"] for name in ("test_set", "fresh_set", "final_set") for q in json.loads((Path(__file__).parents[1] / "evaluation" / f"{name}.json").read_text(encoding="utf-8"))] + \
    [q for _, _, q in local_mode.read_questions() + local_mode.read_questions(local_mode.FBR_QUESTIONS)]


@pytest.mark.parametrize("start", plain_words.MORE)
def test_every_explanation_rests_on_words_of_the_law(start):
    chunks = [c for c in retrieval.load_chunks() if c["section"].startswith(start)]
    for words, *said in plain_words.MORE[start]:
        assert len(said) == 3 and all(said)
        assert all(any(sections.find_words(w, c["text"]) for c in chunks) for w in words), words


def test_every_allowance_rests_on_words_of_the_law():
    assert {i.name for i in ITEMS} == set(pay_items.found()) and len(ITEMS) == len({i.name for i in ITEMS})
    assert all(len(i.title) == len(i.text) == 3 and i.kind in ("taxed", "partly", "free") for i in ITEMS)


def test_a_point_without_its_words_is_left_out(monkeypatch):
    chunk = next(c for c in retrieval.load_chunks() if c["section"].startswith("Section 151."))
    monkeypatch.setattr(retrieval, "load_chunks", lambda: [{**chunk, "text": "Section 151\nSomething new."}])
    assert plain_words.points({**chunk, "text": "Section 151\nSomething new."}) == []


@pytest.mark.parametrize("question", QUESTIONS[:100])
def test_every_part_shown_for_the_test_questions_is_explained(question):
    assert all(plain_words.points(p) for p in local_mode.ask(question)["sources"])


@pytest.mark.parametrize("question,names", [("medical allowance par tax lagta hai?", {"medical"}), ("Is my provident fund taxed?", {"provident", "provident_paid"}), ("house rent allowance taxable?", {"house_rent"}),
                                            ("گریجویٹی پر ٹیکس", {"gratuity"}), ("petrol allowance", {"conveyance"})])
def test_allowances_are_answered_without_a_key(question, names):
    assert {i.name for i in pay_items.named(question)} == names
    result = local_mode.ask(question)
    place = pay_items.LANGUAGES.index(result["language"])
    assert all(i.text[place] in result["answer"] for i in ITEMS if i.name in names) and result["sources"]


def test_the_allowance_for_school_fees_is_not_an_allowance_of_the_job():
    assert "Section 60D." in local_mode.ask("Who can claim the allowance for children's tuition fees, and how much is it?")["sources"][0]["section"]


def test_all_allowances_at_once():
    answer = local_mode.ask("kaun si allowances par tax lagta hai?")["answer"]
    assert all(i.title[1] in answer for i in ITEMS)


def test_ways_to_save():
    found = {w.kind: w.values for w in saving.ways(2027, {"salary": 2_400_000, "tax": 200_000, "food": 50_000, "tuition": 300_000}, 2)}
    assert found["refund"]["n"] == 44_000 and found["pension"] == {"more": 480_000, "saved": 31_200} and found["donations"]["saved"] == 46_800
    assert found["zakat"]["saved"] == 2_000 and found["tuition"]["saved"] == 0 and found["no_help"]["spent"] == ["food"]
    found = {w.kind: w.values for w in saving.ways(2027, {"salary": 3_000_000, "rent": 1_500_000, "business": 400_000})}
    assert {"trap", "rent", "business"} <= set(found) and found["rent"]["saved"] == 4_000                      # 40% at 46 lakh
    assert saving.ways(2027, {"salary": 500_000}) == []


@pytest.mark.parametrize("language", TOOLS_TEXT)
def test_the_answer_names_the_law(language):
    result = saving.answer(language, 2027, {"salary": 1_400_000, "tuition": 200_000, "rent": 1_000_000, "home": 1}, 1)
    assert "{" not in result["answer"] and all(f"[{s['number']}]" in result["answer"] and s["key_line"] in s["text"] for s in result["sources"]) and len(result["sources"]) >= 7
    assert not saving.answer(language, 2027, {})["sources"]


def test_every_step_to_file_has_its_source():
    assert all(filing.law(name) and len(texts) == 3 and all(len(t) == 2 for t in texts) for name, (_, *texts) in filing.STEPS.items())


@pytest.mark.parametrize("text,name", [("budget banao", "budget"), ("can you make my budget?", "budget"), ("notice ka jawab likho", "notice"), ("help me file my tax return", "file"), ("return file karne mein step by step madad karo", "file"),
                                       ("گوشوارہ جمع کرنے میں مدد کریں", "file"), ("prepare my tax return", "return"), ("sari allowances explain karo", "pay"), ("tax trap dhoondo", "traps"), ("بجٹ بنائیں", "budget"), ("open map", "map")])
def test_commands(text, name):
    assert commands.wanted(text) == name


def test_a_question_never_opens_a_feature():
    assert [q for q in QUESTIONS if commands.wanted(q)] == [] and len(QUESTIONS) > 400


def test_what_each_legal_way_saves():
    s = saving.lowered(2027, {"salary": 2_400_000, "pension": 240_000})
    assert (s.before, s.after, s.saved["pension"], sum(s.saved.values())) == (156_000, 140_400, 15_600, 15_600)
    s = saving.lowered(2027, {"salary": 2_400_000, "house_loan": 240_000})                          # section 63A: (A / B) x C, as for the pension fund
    assert s.saved["house_loan"] == 15_600 and s.most["house_loan"] == 720_000
    assert saving.lowered(2027, {"salary": 2_400_000, "house_loan": 2_000_000}).after == saving.lowered(2027, {"salary": 2_400_000, "house_loan": 720_000}).after
    s = saving.lowered(2027, {"salary": 2_400_000, "basic": 1_200_000, "medical": 500_000})         # 10% of the basic salary at most
    assert s.after == traps.tax(traps.Facts(2027, 2_280_000)).total and s.most["medical"] == 120_000
    assert saving.lowered(2027, {"salary": 2_400_000, "medical": 100_000}).saved["medical"] == 0    # the basic salary is not known


def test_the_ways_add_up_and_agree_with_the_return():
    a = {"salary": 3_000_000, "rent": 600_000, "rent_costs": 20_000, "business": 200_000, "business_costs": 50_000, "zakat": 50_000, "donations": 60_000, "pension": 100_000, "tax": 300_000, "other_tax": 10_000}
    s = saving.lowered(2027, a)
    assert s.before - s.after == sum(s.saved.values()) and all(n >= 0 for n in s.saved.values())
    assert s.balance == tax_return.figures(2027, a).figures["balance"] == s.after - 310_000


@pytest.mark.parametrize("name", [*saving.LOWERS, "withheld", "no_help"])
def test_every_way_has_its_law_and_simple_words(name):
    passage = saving.law(name)
    assert passage and passage["key_line"] in passage["text"] and passage["url"].startswith("https://") and plain_words.points(passage)
