"""Learning from mistakes, with a database in memory, and once with the real MongoDB if it runs."""
import os

import pytest

from src import fill, learning, local_mode, memory, slip_model
from src.agent import ask

MISREAD = [("Basic Wage Component", 180_000), ("Rent Portion", 60_000), ("Sum Of Everything", 240_000), ("Govt Share", 21_500), ("Provident Fund", 9_000), ("Paid Into Bank", 209_500)]


def test_a_question_is_learned_without_private_details(mongo):
    question = "Mera qissa paisay wala 0300-1234567, 45,000 rupay"
    assert learning.learn(question, "refund") and local_mode.understand(question)[0] == "refund"
    row = mongo.rows[0]
    assert row["kind"] == "topic" and row["right"] == "refund" and row["learned"] and "1234567" not in str(row) and "45,000" not in str(row)


def test_a_correction_that_makes_the_model_worse_is_kept_but_not_used(mongo, monkeypatch):
    before = local_mode.understand("late filing fine")[0]
    monkeypatch.setattr(learning, "_points", lambda path: 0 if "candidate" in str(path) else 1)
    assert not learning.learn("late filing fine", "zakat") and local_mode.understand("late filing fine")[0] == before
    assert not local_mode.LEARNED.exists() and not mongo.rows[0]["learned"]


def test_a_misread_slip_is_learned_without_the_salary(mongo):
    assert learning.is_misread(MISREAD, 240_000, 21_500)
    before = learning._slip_points(slip_model._weights())
    assert learning.learn_slip(MISREAD, 240_000, 21_500) and not learning.is_misread(MISREAD, 240_000, 21_500)
    assert learning._slip_points(slip_model._weights()) >= before
    assert max(amount for _, amount, _ in mongo.rows[0]["right"]) == 100_000 and "240000" not in str(mongo.rows) and "21500" not in str(mongo.rows)


def test_a_figure_that_is_not_on_the_slip_teaches_nothing():
    assert not learning.is_misread(MISREAD, 250_000, 21_500) and not learning.is_misread(MISREAD, 240_000, 3)


def test_forgetting_brings_the_old_model_back(mongo):
    before = local_mode.understand("Paisay wala qissa")[:2]
    assert learning.learn("Paisay wala qissa", "refund")
    learning.forget(mongo.rows[0])
    assert local_mode.understand("Paisay wala qissa")[:2] == before and not mongo.rows and not local_mode.LEARNED.exists()


def test_a_word_for_the_forms():
    fields = {"family", "food", "salary"}
    assert fill.read_sentence("7,500 for Aleena", fields)[0] == {}
    assert learning.learn_word("7,500 for Aleena", "family") == "aleena"
    assert fill.read_sentence("7,500 for Aleena, food 20,000", fields) == ({"family": 7_500, "food": 20_000}, [])
    assert learning.learn_word("Rs 5,000 total", "food") == "" and len(memory.words()) == 1


def test_a_note_about_a_wrong_answer_comes_back_with_the_same_question():
    learning.learn_answer("When must I file my return?", "It was 31 October this year, call 0300-1234567", "english")
    assert memory.notes("when must i file my return?") == ["It was 31 October this year, call [phone hidden]"]
    assert memory.notes("Is Zakat deductible from my income?") == []


def test_the_app_works_without_mongodb(monkeypatch):
    def off(uri):
        raise ConnectionError
    monkeypatch.setattr(memory, "_connect", off)
    assert not memory.ready() and memory.words() == {} and memory.notes("Hello") == [] and memory.every() == []
    assert fill.read_sentence("food 20,000", {"food"}) == ({"food": 20_000}, [])


def test_with_the_real_mongodb():
    import pymongo
    client = pymongo.MongoClient(os.environ.get("MONGODB_URI", "mongodb://localhost:27017"), serverSelectionTimeoutMS=500)
    try:
        client.admin.command("ping")
    except pymongo.errors.PyMongoError:
        pytest.skip("MongoDB is not running")
    rows = client["income_tax_assistant_test"]["mistakes"]
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(memory, "_connect", lambda uri: rows)
        try:
            memory.add("word", "aleena", "family")
            memory.add("word", "aleena", "food")
            assert memory.words() == {"aleena": "food"} and memory.ready()
            memory.remove(memory.every("word")[0])
            assert memory.every() == []
        finally:
            client.drop_database("income_tax_assistant_test")
