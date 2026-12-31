"""The tax trap finder and its chat. The expected figures are worked out by hand from the tables in the law."""
import random
from datetime import date
from dataclasses import replace

import pytest

from src import planner, trap_chat, trap_model, traps, updates
from src.build_knowledge_base import RAW
from src.tax_calculator import OTHER_SLABS
from src.traps import Facts
from training import traps as training

RENT = Facts(2027, 3_000_000, other=1_050_000)


@pytest.mark.parametrize("file,day,year", [("ordinance_2026-02-20.pdf", date(2026, 2, 20), 2026), ("ordinance_2026-06-30.pdf", date(2026, 6, 30), 2027)])
def test_the_second_table_is_the_one_in_the_law(file, day, year):
    assert updates.read_ordinance(RAW / file, day)[5] == OTHER_SLABS[year]


def test_without_other_income_the_tax_is_the_one_of_the_planner():
    rng = random.Random(1)
    for _ in range(1500):
        year, salary = rng.choice((2026, 2027)), rng.randint(1, 15_000_000)
        paid = dict(zakat=rng.choice((0, rng.randint(0, salary))), tuition=rng.randint(0, 2_000_000), children=rng.randint(0, 4),
                    pension=rng.randint(0, 3_000_000), donations=rng.randint(0, 3_000_000))
        assert abs(traps.tax(Facts(year, salary, **paid)).total - planner.savings(salary, year, **paid).after) <= 1


def test_jumps_are_found_wherever_they_are():
    rng = random.Random(4)
    for _ in range(30):
        places = {x: rng.choice((-1, 1)) * rng.randint(1_200, 500_000) for x in rng.sample(range(5_000_000), 4)}
        amount = lambda x: x * 35 // 100 + sum(change for place, change in places.items() if x > place)
        assert {x: change - change % 1 for x, change in traps.jumps(amount, 0, 5_000_000)}.keys() == places.keys()
    assert traps.jumps(lambda x: x * 49 // 100, 0, 5_000_000) == []


def test_the_surcharge_trap():
    """Tax at 1 crore: 616,000 + 35% of 5,900,000 = 2,681,000. One rupee more adds 9% of it: 241,290."""
    found = traps.traps(Facts(2026, 9_000_000), "salary")
    assert [(t.last, t.loss, t.rule) for t in found] == [(10_000_000, 241_289, "surcharge")]
    after = Facts(2026, found[0].until)
    assert traps.in_hand(after) >= 10_000_000 - 2_681_000 > traps.in_hand(replace(after, salary=after.salary - 1))
    assert traps.traps(Facts(2027, 9_000_000), "salary") == []                     # no surcharge for salaried people from 2027


def test_the_75_per_cent_trap():
    """Salary 30 lakh: rent 999,999 is taxed with the salary table (516,000), rent 1,000,000 with the other one (970,000)."""
    assert traps.tax(replace(RENT, other=999_999)).total == 516_000 and traps.tax(replace(RENT, other=1_000_000)).total == 970_000
    found = traps.traps(RENT, "other")[0]
    assert (found.last, found.loss, found.rule) == (999_999, 453_999, "share")


def test_the_school_fee_trap():
    facts = Facts(2027, 1_400_000, tuition=600_000, children=2)                     # 5% of the fees: 30,000 less income, at 11%
    assert [(t.last, t.loss, t.rule) for t in traps.traps(facts, "salary")] == [(1_499_999, 3_299, "tuition")]


def test_the_ways_out_are_exact():
    ways = {w.how: w for w in traps.ways_out(RENT)}
    assert ways["zakat"].amount == 50_001 and ways["raise"].amount == 150_001 and "later" not in ways
    for how, field in (("zakat", "zakat"), ("raise", "salary")):
        moved = replace(RENT, **{field: getattr(RENT, field) + ways[how].amount})
        assert traps.in_hand(moved) - traps.in_hand(RENT) == ways[how].gain > 0
        assert not traps.tax(replace(moved, **{field: getattr(moved, field) - 1})).salary_table             # one rupee less is not enough
    later = {w.how: w for w in traps.ways_out(Facts(2026, 10_100_000), bonus=600_000)}["later"]
    assert later.amount == 100_000 and traps.ways_out(Facts(2026, 10_100_000), bonus=50_000)[0].how == "zakat"


def test_a_report():
    r = traps.report(RENT)
    assert [t.rule for t in r.inside] == ["share"] and r.ways[0].gain >= r.ways[-1].gain
    assert r.lowest[1] < r.lowest[0] < r.tax.total == 990_000
    safe = traps.report(Facts(2027, 1_800_000))
    assert not safe.inside and not safe.ways and [(t.what, t.last) for t in safe.ahead] == [("other", 599_999)]


@pytest.mark.parametrize("rule", traps.LAW)
def test_every_rule_has_its_words_in_the_law(rule):
    assert traps.law(rule)["key_line"] in traps.law(rule)["text"]
    assert traps.law("rates") is None


# ---------- The model and the chat ----------

def test_the_model_on_questions_it_never_saw():
    trained = {q for _, _, q in training.read(training.QUESTIONS)}
    test = training.read(training.TEST)
    assert not trained & {q for _, _, q in test}
    understood, languages, questions, right, amounts = training.score(test, trap_model._load())
    assert understood >= 57 and languages >= 60 and questions == 64 and right >= 19 and amounts == 21


def test_what_if_questions():
    more = trap_chat.ask("agar rent 2 lakh aur barhe", replace(RENT, other=900_000))
    assert more["language"] == "roman_urdu" and "1,100,000" in more["answer"] and "jaal mein hain" in more["answer"] and more["sources"]
    both = trap_chat.ask("my salary is 250,000 a month and my rent is 9 lakh", Facts(2027, 0))
    assert "yearly salary Rs 3,000,000" in both["answer"] and "Rs 900,000" in both["answer"] and "form above" not in both["answer"]
    monthly = trap_chat.ask("rent 50,000 per month and salary 2 lakh", Facts(2027, 0))["answer"]
    assert "Rs 600,000" in monthly and "Rs 2,400,000" in monthly


def test_a_bonus_is_part_of_the_salary():
    facts, bonus = trap_chat.changed(Facts(2027, 2_600_000), 200_000, [("bonus", "=", 500_000, None), ("salary", "+", 10_000, None)])
    assert (facts.salary, bonus) == (2_400_000 + 120_000 + 500_000, 500_000)


@pytest.mark.parametrize("question,words", [("How do I get out?", "50,001"), ("Is se kaise niklun?", "50,001"), ("اس سے کیسے نکلوں؟", "50,001"),
                                            ("Explain the 75% rule", "75% rule"), ("Kitna rent safe hai?", "Rs"), ("Am I in a trap?", "in a trap"),
                                            ("surcharge kya hai", "9%"), ("what is the lowest tax I can pay", "495,000")])
def test_questions_about_the_form(question, words):
    result = trap_chat.ask(question, RENT)
    assert words in result["answer"] and result["outcome"] == "answered" and "{" not in result["answer"]


@pytest.mark.parametrize("question", ["hello", "mausam kaisa hai", "shukriya", "who won the cricket match", "آج موسم کیسا ہے"])
def test_a_greeting_or_another_subject_gets_no_tax_figures(question):
    assert trap_chat.ask(question, RENT)["outcome"] in ("chat", "out_of_scope")


def test_other_questions():
    assert trap_chat.ask("Am I in a trap?", Facts(2027, 0))["outcome"] == "asked"
    assert "149" in trap_chat.ask("what is section 149", RENT)["answer"]
    assert trap_chat.ask("when is the last date to file my return", RENT)["sources"][0]["section"].startswith("Section 11")
