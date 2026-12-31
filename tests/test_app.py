"""The app without an LLM: chat, checking a file's values, the three languages, colours, and messages when something goes wrong."""
import json
import re
from datetime import date
from pathlib import Path

import httpx
import openai
import pytest
from streamlit.testing.v1 import AppTest

from evaluation.make_files import FILES
from src import agent, filing, learning, messages, tools, updates
from src.file_intake import PayDetails
from src.style import COLOURS
from src.tax_calculator import calculate_tax
from src.tools_text import TOOLS_TEXT
from src.ui_text import CARD, TEXT

APP = str(Path(__file__).parents[1] / "app.py")
SOURCE = {"chunk_id": "test-1", "doc_id": "ordinance", "title": "Ordinance", "section": "Section 182", "url": "https://example.com/a.pdf", "page": 5, "text": "Ordinance > 182\nThe penalty is...", "number": 1}
ANSWER = {"answer": "It costs US$ 5 or $6 [1]\n\n[1] Ordinance", "rules_answer": "It costs US$ 5 or $6 [1]", "sources": [SOURCE], "language": "english",
          "outcome": "answered"}


@pytest.fixture
def app(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test")
    calls = []

    def fake_ask(question, history=(), facts=None, on_step=None):
        on_step("retrieve")
        calls.append((question, list(history), facts))
        if isinstance(at.reply, Exception):
            raise at.reply
        return at.reply
    monkeypatch.setattr(agent, "ask", fake_ask)
    at = AppTest.from_file(APP, default_timeout=30)
    at.calls, at.reply = calls, ANSWER
    return at.run()


def button(at, label):
    return next(b for b in at.button if b.label == label)


def texts(at):
    return " ".join(m.value for m in [*at.markdown, *at.caption, *at.get("html")])


def slip(**changes):
    return PayDetails(**{**dict(file="slip.pdf", kind="salary_slip", salary=180_000, salary_period="monthly", tax_deducted=12_300,
                                tax_period="monthly", tax_year=2027), **changes})


def check(at, pay):
    """Show the form for these details."""
    at.session_state.found, at.session_state.facts = pay, None
    at.session_state.forms += 1
    return at.run()


def confirm(at):
    return button(at, "Yes, check my tax").click().run()


def test_all_languages_have_the_same_texts():
    def keys(value):
        return {k: keys(v) for k, v in value.items()} if isinstance(value, dict) else len(value) if isinstance(value, list) else \
            set(re.findall(r"\{\w+", value))
    for table in (TEXT, CARD, messages.FILE_ERRORS):
        assert keys(table["english"]) == keys(table["urdu"]) == keys(table["roman_urdu"])


@pytest.mark.parametrize("language", TEXT)
def test_the_whole_page_changes_language(app, language):
    app.session_state.language = language
    app.run()
    t = TEXT[language]
    assert not app.exception and t["file_heading"] in [s.value for s in app.subheader]
    button(app, t["examples"][0]).click().run()
    assert app.calls[0][0] == t["examples"][0] and t["new_chat"] in [b.label for b in app.button]


def test_chat_keeps_the_history_and_shows_sources(app):
    app.chat_input[0].set_value("First").run()
    app.chat_input[0].set_value("Second").run()
    assert not app.exception and [c[0] for c in app.calls] == ["First", "Second"]
    assert [m["content"] for m in app.calls[1][1]] == ["First", ANSWER["answer"]]
    assert "US\\$ 5 or \\$6" in texts(app)                      # not read as a formula
    assert "https://example.com/a.pdf#page=5" in texts(app) and "The penalty is..." in texts(app)
    button(app, "New chat").click().run()
    assert app.session_state.messages == [] and "Ask a question" in [s.value for s in app.subheader]


def test_tax_card_and_follow_up(app):
    result = calculate_tax(3_300_000, 2027)
    app.reply = {"answer": "...", "calculation": [result], "comparison": messages.comparison_text(slip(salary=275_000, tax_deducted=31_500), result, "english"),
                 "sources": [], "language": "english", "outcome": "answered"}
    app.chat_input[0].set_value("Is my tax right?").run()
    assert "Rs 28,417" in texts(app) and "Rs 341,000" in texts(app) and "Rs 3,083 a month more" in app.warning[0].value
    app.reply = ANSWER
    button(app, "How do I get a refund of extra tax?").click().run()
    assert app.calls[-1][0] == "How do I get a refund of extra tax?"


def test_choices_are_offered_when_a_detail_is_missing(app):
    app.reply = {"answer": "Monthly or yearly?", "choices": ["monthly", "yearly"], "sources": [], "language": "english", "outcome": "asked"}
    app.chat_input[0].set_value("Tax on 150000?").run()
    button(app, "Monthly").click().run()
    assert app.calls[-1][0] == "Monthly"


def test_file_values_are_used_only_after_the_user_confirms_them(app):
    app.chat_input[0].set_value("Tax on 1.5 lakh a month?").run()
    check(app, slip())
    assert app.calls[-1][2] is None
    app.text_input[0].set_value("1.9 lakh")
    confirm(app)
    question, history, facts = app.calls[-1]
    assert question == "Did my employer deduct the right tax?" and facts.salary == 190_000
    assert history == []                                        # or the salary typed earlier would be used instead of the file's
    button(app, "Remove file").click().run()
    app.chat_input[0].set_value("After").run()
    assert app.calls[-1][2] is None


def test_wrong_values_get_a_message_and_stay_in_the_form(app):
    check(app, slip(tax_year=2025, salary_period=None))         # 2025 has no slab table here
    app.text_input[0].set_value("abc")
    confirm(app)
    assert not app.calls and app.text_input[0].value == "abc" and "Enter an amount" in texts(app) and texts(app).count("Choose one.") == 2
    check(app, slip(tax_deducted=1_230_000))
    confirm(app)
    assert not app.calls and "can't be more than the salary" in texts(app)


def test_file_without_tax(app):
    check(app, slip(tax_deducted=None, tax_period=None))
    confirm(app)
    assert app.calls[-1][0] == "How much tax is due on my salary?" and app.calls[-1][2].tax_period is None


def test_estimate_stays_an_estimate_unless_the_salary_is_corrected(app):
    for typed, estimated in [(None, True), ("210,000", False)]:
        check(app, slip(estimated=True))
        if typed:
            app.text_input[0].set_value(typed)
        confirm(app)
        assert app.calls[-1][2].estimated is estimated


def test_uploading_a_bank_statement(app):
    app.file_uploader[0].upload("csv_1_statement.csv", FILES["csv_1_statement.csv"], "text/csv").run()
    assert not app.exception and app.text_input[0].value == "200,000" and len(app.dataframe[0].value) == 5
    assert "Nothing from this file was sent" in texts(app)


@pytest.mark.parametrize("name,data,words", [("a.csv", b"Date,Details,Credit\n2026-11-01,Rent,5", "salary credits"), ("a.pdf", b"not a pdf", "can't open")])
def test_bad_file_gets_a_message(app, name, data, words):
    app.file_uploader[0].upload(name, data, "application/octet-stream").run()
    assert not app.exception and words in app.error[0].value


def test_openai_error_keeps_the_question_and_offers_another_try(app):
    app.reply = openai.AuthenticationError("bad key sk-secret", response=httpx.Response(401, request=httpx.Request("POST", "https://x")), body=None)
    app.chat_input[0].set_value("Hello").run()
    assert "API key" in app.error[0].value and "secret" not in app.error[0].value and "Hello" in texts(app)
    app.reply = ANSWER
    button(app, "Try again").click().run()
    assert app.calls[-1][0] == "Hello" and not app.error


@pytest.mark.parametrize("error", [ValueError("details"), RuntimeError("details")])
def test_any_other_error_also_keeps_the_question(app, error):
    app.reply = error
    app.chat_input[0].set_value("Hello").run()
    assert not app.exception and "went wrong" in app.error[0].value and "details" not in app.error[0].value
    app.reply = ANSWER
    button(app, "Try again").click().run()
    assert app.calls[-1][0] == "Hello" and not app.error


def test_nothing_about_a_removed_file_is_sent_again(app):
    check(app, slip(file="Ali Raza slip.pdf"))
    app.reply = {**ANSWER, "answer": "From your file (Ali Raza slip.pdf): ..."}
    confirm(app)
    button(app, "Remove file").click().run()
    app.chat_input[0].set_value("When must I file?").run()
    assert app.calls[-1][1:] == ([], None)
    app.chat_input[0].set_value("And if I am late?").run()
    assert [m["content"] for m in app.calls[-1][1]][0] == "When must I file?"


def test_a_file_from_an_unsupported_year_is_explained(app):
    check(app, slip(tax_year=2025))
    assert "tax year 2025" in app.warning[0].value and "2026" in app.warning[0].value
    check(app, slip(tax_year=2026))
    assert not app.warning


def test_a_file_error_goes_away_with_the_next_question(app):
    app.file_uploader[0].upload("a.pdf", b"not a pdf", "application/pdf").run()
    assert app.error
    button(app, TEXT["english"]["examples"][0]).click().run()
    assert not app.error


def without_key(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    return AppTest.from_file(APP, default_timeout=30).run()


def test_without_a_key_the_app_works_in_local_mode(monkeypatch):
    at = without_key(monkeypatch)
    assert "There is no API key" in texts(at)
    at.chat_input[0].set_value("My salary is 150,000 a month. How much tax in tax year 2027?").run()
    assert not at.exception and "Rs 6,000" in texts(at)
    at.chat_input[0].set_value("Zakat dene se tax kam hota hai?").run()
    assert not at.exception and "Section 60." in texts(at)


def test_a_correction_answers_the_question_again(monkeypatch):
    app = without_key(monkeypatch)
    learned = []
    monkeypatch.setattr(learning, "learn", lambda question, topic: learned.append((question, topic)) or True)
    app.chat_input[0].set_value("Paisay wala qissa").run()
    next(s for s in app.selectbox if s.key.startswith("topic")).set_value("refund").run()
    button(app, TOOLS_TEXT["english"]["teach"]).click().run()
    assert not app.exception and learned == [("Paisay wala qissa", "refund")] and len(app.session_state.messages) == 2


def test_a_note_about_a_wrong_answer_is_saved_and_the_question_asked_again(app, mongo):
    app.chat_input[0].set_value("What is the penalty for filing late?").run()
    app.text_input[0].set_value("It went up this year")
    button(app, TOOLS_TEXT["english"]["try_with_note"]).click().run()
    assert not app.exception and [m["right"] for m in mongo.rows] == ["It went up this year"]
    assert [c[0] for c in app.calls] == ["What is the penalty for filing late?"] * 2 and len(app.session_state.messages) == 2


def test_the_page_of_what_was_learned(app, mongo):
    learning.learn_word("7,500 for Aleena", "family")
    learning.learn_answer("Is Eidi taxed?", "It costs $5", "english")
    learning.memory.add("slip", "Govt Share", [["Govt Share", 8958, "tax"], ["Fund", 3750, "other"], ["Odd", 5, None]])
    button(app, next(b.label for b in app.button if TOOLS_TEXT["english"]["names"]["learned"][0] in b.label)).click().run()
    assert not app.exception and "aleena" in texts(app) and "Is Eidi taxed?" in texts(app) and "Govt Share = income tax" in texts(app)
    button(app, TOOLS_TEXT["english"]["forget"]).click().run()
    assert not app.exception and len(mongo.rows) == 2


def test_the_online_version_never_uses_openai_and_saves_nothing(monkeypatch, mongo):
    monkeypatch.setenv("OPENAI_API_KEY", "test")
    monkeypatch.setenv("TAX_APP_ONLINE", "")
    at = AppTest.from_file(str(Path(APP).parent / "online" / "streamlit_app.py"), default_timeout=30).run()
    at.chat_input[0].set_value("Hello").run()
    assert not at.exception and at.session_state.messages[-1]["outcome"] == "chat" and not at.selectbox and not mongo.rows


def test_a_spoken_question_is_checked_first(app):
    app.session_state.heard = "Salary 1 lakh"
    app.run()
    assert not app.calls
    app.text_area[0].set_value("Salary 2 lakh")
    button(app, "Ask this").click().run()
    assert app.calls[0][0] == "Salary 2 lakh" and app.session_state.heard is None


def open_tool(at, name):
    at.button(key=f"tool-{name}").click().run()
    assert not at.exception
    return at


@pytest.mark.parametrize("name", tools.SCREENS)
@pytest.mark.parametrize("language", TEXT)
def test_every_tool_opens_in_every_language(app, name, language):
    app.segmented_control[0].set_value(language).run()
    open_tool(app, name)
    assert app.header[0].value == TOOLS_TEXT[language]["names"][name][0]
    assert app.session_state.page == name and not [c for c in app.chat_input if not c.key]               # its own page, without the chat
    button(app, TOOLS_TEXT[language]["show_in_chat"]).click().run()
    assert not app.exception and app.session_state.tools == {name: 0} and not app.session_state.page and question_box(app)
    button(app, TOOLS_TEXT[language]["own_page"]).click().run()
    button(app, TOOLS_TEXT[language]["back_to_chat"]).click().run()
    button(app, TOOLS_TEXT[language]["close"]).click().run()
    assert not app.exception and not app.session_state.tools and app.button(key="tool-year")


def test_a_page_keeps_its_figures(app):
    question_box(app).set_value("First").run()
    open_tool(app, "budget")
    app.text_input(key="budget-salary").set_value("2 lakh")
    button(app, "Calculate").click().run()
    button(app, "Back to chat").click().run()
    assert ".st-key-feature-budget {display: none" in str([h.value for h in app.get("html")])               # out of sight in the chat
    question_box(app).set_value("Second").run()
    open_tool(app, "savings")
    open_tool(app, "budget")
    assert not app.exception and app.session_state.page == "budget" and app.metric[0].value == "Rs 187,000" and app.text_input(key="budget-salary").value == "2 lakh"
    button(app, "New chat").click().run()
    assert not app.exception and not app.session_state.tools and not app.session_state.page and app.button(key="tool-year")


def test_two_offers(app):
    open_tool(app, "offers")
    button(app, "Calculate").click().run()
    assert app.error
    app.text_input(key="offer-salary-0").set_value("150,000")
    app.text_input(key="offer-salary-1").set_value("2 lakh")
    button(app, "Calculate").click().run()
    assert "second" in app.success[0].value and [m.value for m in app.metric] == ["Rs 144,000", "Rs 187,000"]


def test_a_notice(app, monkeypatch):
    open_tool(app, "notice")
    monkeypatch.setattr(tools, "read_text", lambda name, data: "Notice under section 114(4)\nDated: 12-12-2026\nTax Year: 2025\nwithin 30 days")
    app.file_uploader[0].upload("n.pdf", b"x", "application/pdf").run()
    assert not app.exception and app.selectbox[0].value == "114" and str(app.date_input[1].value) == "2027-01-11"
    assert "section 114(4)" in app.code[0].value and "tax year 2025" in app.code[0].value
    monkeypatch.setattr(tools, "read_text", lambda name, data: 1 / 0)
    app.file_uploader[0].upload("m.pdf", b"y", "application/pdf").run()
    assert not app.exception and app.warning and app.selectbox[0].value is None


def test_a_budget(app):
    open_tool(app, "budget")
    app.text_input(key="budget-salary").set_value("2 lakh")
    app.text_input(key="budget-home").set_value("150,000")
    app.text_input(key="budget-pension").set_value("20,000")
    app.text_input(key="budget-goal").set_value("30,000")
    button(app, "Calculate").click().run()
    assert not app.exception and [m.value for m in app.metric] == ["Rs 188,300", "Rs 170,000", "Rs 18,300"]
    assert "Rs 11,700" in app.warning[0].value and "15,600" in app.info[0].value


def test_savings(app):
    open_tool(app, "savings")
    app.text_input(key="saving-yearly_salary").set_value("24 lakh")
    app.text_input(key="saving-pension").set_value("240000")
    button(app, "Calculate").click().run()
    assert not app.exception and [m.value for m in app.metric] == ["Rs 156,000", "Rs 140,400", "Rs 15,600"]


@pytest.mark.parametrize("language", TEXT)
def test_every_legal_way_to_lower_the_tax_has_a_field_and_its_law(app, language):
    app.segmented_control[0].set_value(language).run()
    open_tool(app, "savings")
    words = TOOLS_TEXT[language]["lower"]
    said = texts(app)
    assert all(words["rows"][name] in str([e.label for e in app.expander]) for name in words["rows"]) and "fbr.gov.pk" in said and words["law_intro"][1] in said
    for name, value in {"yearly_salary": "36 lakh", "basic": "18 lakh", "medical": "3 lakh", "house_loan": "2 lakh", "rent": "6 lakh", "rent_costs": "20,000", "tax": "1 lakh"}.items():
        app.text_input(key=f"saving-{name}").set_value(value)
    app.button(key="savings-go").click().run()
    assert not app.exception and app.metric[2].value != "Rs 0" and app.info
    app.text_input(key="saving-basic").set_value("")
    app.button(key="savings-go").click().run()
    assert words["need_basic"] in [w.value for w in app.warning]


@pytest.mark.parametrize("language", TEXT)
def test_a_slip_says_what_each_line_is(app, language):
    app.segmented_control[0].set_value(language).run()
    open_tool(app, "pay")
    words = TOOLS_TEXT[language]["pay"]
    app.file_uploader(key="pay-slip-files").upload("slip.docx", (Path(__file__).parents[1] / "evaluation" / "files" / "word_1_slip.docx").read_bytes())
    app.text_input(key="pay-slip-text").set_value("Special thing 9,000")
    button(app, words["slip_go"]).click().run()
    said, lines = texts(app), [e.label for e in app.expander]
    assert not app.exception and words["slip_medical"].format(free=10_000, taxed=0) in said and words["taken"]["own_fund"][1] in said
    assert any("Utilities" in label and words["kinds"]["taxed"] in label for label in lines) and any("Provident fund" in label and words["slip_taken"] in label for label in lines)
    assert "Special thing" in app.warning[0].value and not app.calls


def test_a_whole_year_and_the_return(app):
    open_tool(app, "year")
    app.text_input[0].set_value("2 lakh"), app.text_input[1].set_value("14,000")
    button(app, "Fill the table").click().run()
    button(app, "Check the year").click().run()
    assert not app.exception and "12,000" in app.warning[0].value                       # 12 x 14,000 less 156,000
    button(app, TOOLS_TEXT["english"]["to_return"]).click().run()
    assert not app.exception and app.text_input(key="return-salary").value == "2,400,000" and app.text_input(key="return-tax").value == "168,000"
    assert "Refund to claim" in str([x.value for x in app.table]) and list(app.session_state.tools) == ["year", "return"]


def question_box(at):
    return next(c for c in at.chat_input if not c.key)


def test_one_chat_holds_every_feature_and_the_questions(app):
    """No new chat is needed: a feature stays where it was opened, with its result, and questions go on below it."""
    question_box(app).set_value("First").run()
    open_tool(app, "budget")
    button(app, "Show in chat").click().run()
    app.text_input(key="budget-salary").set_value("2 lakh")
    button(app, "Calculate").click().run()
    question_box(app).set_value("Second").run()
    assert not app.exception and [c[0] for c in app.calls] == ["First", "Second"] and [m["content"] for m in app.calls[1][1]] == ["First", ANSWER["answer"]]
    assert app.metric[0].value == "Rs 187,000" and app.text_input(key="budget-salary").value == "2 lakh"
    open_tool(app, "savings")
    button(app, "Show in chat").click().run()
    assert app.session_state.tools == {"budget": 2, "savings": 4} and len(app.metric) == 3
    button(app, "New chat").click().run()
    assert not app.exception and not app.session_state.tools and not app.session_state.messages and not app.metric


@pytest.mark.parametrize("language", TEXT)
def test_all_features_can_be_open_together(app, language):
    app.segmented_control[0].set_value(language).run()
    for name in tools.SCREENS:
        open_tool(app, name)
        button(app, TOOLS_TEXT[language]["show_in_chat"]).click().run()
    question_box(app).set_value("Hello").run()
    assert not app.exception and len(app.header) == len(tools.SCREENS)


def test_a_message_opens_a_feature_and_fills_it(app):
    question_box(app).set_value("budget banao, salary 2 lakh, rent 60,000").run()
    assert not app.exception and not app.calls and app.text_input(key="budget-salary").value == "200,000" and app.text_input(key="budget-home").value == "60,000"
    question_box(app).set_value("help me file my tax return step by step").run()
    assert not app.exception and list(app.session_state.tools) == ["budget", "file"] and not app.calls


class Paper:
    def __init__(self, name):
        self.name = self.file_id = name

    def getvalue(self):
        return self.name.encode()


PAPERS = {"slip1.txt": "Salary slip\nGross salary: 200,000\nIncome tax: 14,000", "slip2.txt": "Salary slip\nGross salary: 220,000\nIncome tax: 16,000",
          "school.txt": "City School\nTuition fee\nTotal payable: 300,000", "pump.txt": "PSO petrol pump\nPetrol\nTotal: 9,000",
          "house.txt": "Rent receipt\nTotal: 600,000", "year.txt": "Certificate of Collection or Deduction of Income Tax\nTaxable salary for the year: 2,400,000\nIncome tax deducted: 200,000"}


def papers(monkeypatch, *names, said="how can I save tax?"):
    monkeypatch.setattr(tools, "read_text", lambda name, data: PAPERS[name])
    monkeypatch.setattr(tools, "language", lambda: "english")
    return tools.read_papers([Paper(name) for name in names], said, True)


def test_every_kind_of_paper_gets_its_place(monkeypatch):
    read, result = papers(monkeypatch, "slip1.txt", "slip2.txt", "school.txt", "pump.txt", "house.txt", said="how can I save tax? 2 children")
    assert read["found"] == {"salary": 2_520_000, "tax": 180_000, "tuition": 300_000, "transport": 9_000, "children": 2}
    assert [n for _, n in read["unplaced"]] == [600_000]                         # rent: paid or received? The user says
    assert "Approved pension fund" in result["answer"] and "1 amount(s)" in result["answer"] and "Transport" in result["answer"]
    assert read["year"] is None and "tax year 2027" in result["answer"]
    read, _ = papers(monkeypatch, "slip1.txt", "year.txt")
    assert read["found"]["salary"] == 2_400_000 and read["found"]["tax"] == 200_000                 # the whole year counts before one month


def test_a_paper_brings_its_own_tax_year_and_the_answer_the_language_of_the_question(monkeypatch):
    monkeypatch.setitem(PAPERS, "old.txt", PAPERS["year.txt"] + "\nPeriod: 1 July 2025 to 30 June 2026")
    read, result = papers(monkeypatch, "old.txt", said="mai tax kaise bacha sakta hoon?")
    assert read["year"] == 2026 and "tax year 2026 ka tax" in result["answer"] and "guzar chuka hai" in result["answer"]


def test_papers_in_the_chat_open_the_return_with_an_answer(app, monkeypatch):
    monkeypatch.setattr(tools, "read_text", lambda name, data: PAPERS[name.replace(".pdf", ".txt")])
    app.file_uploader[0].upload("slip1.pdf", b"x", "application/pdf").upload("school.pdf", b"y", "application/pdf").run()
    assert not app.exception and app.text_input(key="return-salary").value == "2,400,000" and app.text_input(key="return-tuition").value == "300,000"
    assert "156,000" in app.session_state.messages[-1]["content"] and app.session_state.papers[1]["salary"] == 2_400_000
    question_box(app).set_value("mai tax kaise bacha sakta hoon?").run()
    assert not app.exception and not app.calls and "31,200" in app.session_state.messages[-1]["content"]                # 20% of 24 lakh in a pension fund


@pytest.mark.parametrize("speaks", ["english", "roman_urdu", "urdu"])
def test_every_part_of_the_return_can_be_filled_by_itself(app, speaks):
    app.session_state["language"] = speaks
    open_tool(app, "return")
    t, value = TOOLS_TEXT[speaks], lambda name: app.text_input(key=f"return-{name}").value
    for part in ("income", "lowers", "spent"):
        app.text_input(key=f"fill-text-return-{part}").set_value(t["fill_examples"][f"return-{part}"])
        next(b for b in app.button if b.form_id == f"fill-return-{part}").click().run()
        assert not app.exception
    assert [value(name) for name in ("salary", "tax", "rent", "zakat", "tuition", "food", "transport", "bills")] == ["3,000,000", "276,000", "600,000", "50,000", "300,000", "500,000", "180,000", "120,000"]
    assert app.number_input(key="return-children").value == 2


def test_the_return_asks_about_a_rent_that_could_be_either(app):
    open_tool(app, "return")
    def go(text):
        app.text_input(key="fill-text-return").set_value(text)
        next(b for b in app.button if b.form_id == "fill-return").click().run()
    asked = lambda: [r for r in app.radio if r.label.startswith("Rent of Rs")]
    go("Salary 30 lakh, rent 6 lakh")
    asked()[0].set_value("yearly").run()
    assert not app.exception and app.text_input(key="return-rent").value == "600,000" and not asked()
    go("Salary 30 lakh, rent 6 lakh")
    asked()[0].set_value("paid").run()
    assert app.text_input(key="return-home").value == "600,000" and not asked()
    go("Salary 30 lakh, rent paid 5 lakh")
    assert app.text_input(key="return-home").value == "500,000" and not asked()


def test_the_return_takes_rent_business_and_household_expenses(app):
    open_tool(app, "return")
    for name, value in {"salary": "30 lakh", "tax": "276,000", "rent": "15 lakh", "food": "3 lakh"}.items():
        app.text_input(key=f"return-{name}").set_value(value)
    button(app, TOOLS_TEXT["english"]["prepare"]).click().run()
    assert not app.exception and "1,200,000" in str(app.table[0].value) and "1,050,000" in str(app.table[0].value) and app.warning
    assert "300,000" in str(app.table[1].value)


def test_the_steps_to_file_show_the_users_own_figures(app):
    open_tool(app, "return")
    app.text_input(key="return-salary").set_value("24 lakh")
    app.text_input(key="return-tax").set_value("200,000")
    button(app, TOOLS_TEXT["english"]["prepare"]).click().run()
    open_tool(app, "file")
    for step in range(len(filing.STEPS)):
        if list(filing.STEPS)[step] == "pay":
            assert "44,000" in str([x.value for x in app.table])                 # 200,000 less 156,000
        app.button(key="file-done").click().run()
        assert not app.exception
    assert TOOLS_TEXT["english"]["file"]["finished"] in [s.value for s in app.success]


def test_every_law_part_is_explained_in_two_languages(app, monkeypatch):
    at = without_key(monkeypatch)
    question_box(at).set_value("When is the last date to file my return?").run()
    shown = " ".join(h.value for h in at.get("html"))
    assert not at.exception and "In simple words" in shown and "Aasan alfaz mein" in shown and "30 September tak return" in shown


def test_an_unexplained_part_costs_credit_only_on_a_click(app, monkeypatch):
    asked = []
    monkeypatch.setattr(tools, "explain_simply", lambda passage: asked.append(passage["chunk_id"]) or (["Simple"], ["Aasan"], ["آسان"]))
    question_box(app).set_value("Hello").run()
    assert not asked
    button(app, TOOLS_TEXT["english"]["simple_ask"]).click().run()
    assert not app.exception and asked == ["test-1"] and "Aasan" in texts(app)


def test_find_an_allowance(app):
    open_tool(app, "pay")
    app.text_input(key="pay-find").set_value("provident fund").run()
    assert not app.exception and "150,000" in texts(app) and "Rs 10,000 is tax-free" not in texts(app)


@pytest.mark.parametrize("language", TEXT)
def test_payroll(app, language):
    app.segmented_control[0].set_value(language).run()
    open_tool(app, "payroll")
    app.file_uploader[0].upload("p.csv", tools.EXAMPLE.encode(), "text/csv").run()
    assert not app.exception and [m.value for m in app.metric][:3] == ["3", "1", "2"]


def test_payroll_from_word_and_pasted(app):
    from tests.test_payroll_file import word
    open_tool(app, "payroll")
    app.file_uploader[0].upload("p.docx", word(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document").run()
    assert not app.exception and app.metric[0].value == "3" and "E4" in app.warning[0].value and "Gross Salary" in str([c.value for c in app.caption])
    app.file_uploader[0].upload("p.pdf", b"broken", "application/pdf").run()
    assert not app.exception and app.error and not app.metric


def test_pasted_payroll(app):
    from tests.test_payroll_file import lines
    open_tool(app, "payroll")
    app.text_area[0].set_value(lines("\t").decode()).run()
    assert not app.exception and app.metric[0].value == "3"


@pytest.mark.parametrize("language", TEXT)
def test_the_chat_under_the_map(app, language):
    app.segmented_control[0].set_value(language).run()
    open_tool(app, "map")
    app.button(key=next(b.key for b in app.button if (b.key or "").startswith("map-next-0-1-"))).click().run()
    assert not app.exception and "Section 149" in app.chat_message[1].markdown[0].value
    app.chat_input(key="map-question").set_value("Can Zakat lower my tax?").run()
    assert not app.exception and len(app.chat_message) == 4 and app.selectbox[0].value == "Section 60"
    app.selectbox[0].set_value("Section 63").run()                                # the map can still be moved by hand
    assert not app.exception and app.selectbox[0].value == "Section 63" and not app.session_state["messages"]


def test_text_is_readable():
    def light(colour):
        parts = [int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        return sum(w * (p / 12.92 if p <= 0.03928 else ((p + 0.055) / 1.055) ** 2.4) for w, p in zip((0.2126, 0.7152, 0.0722), parts))
    c = COLOURS
    pairs = [("text", s) for s in ("surface", "page", "tint", "user")] + [("muted", s) for s in ("surface", "page", "tint")] + \
            [("link", s) for s in ("surface", "tint")] + [("on-band", "band"), ("on-band-muted", "band"), ("on-band", "button"), ("accent", "band"), ("on-accent", "accent"), ("text", "user"),
             ("removed", "surface"), ("link", "page")]
    for text, back in pairs:
        dark, bright = sorted((light(c[text]), light(c[back])))
        assert (bright + 0.05) / (dark + 0.05) >= 4.5, (text, back)


@pytest.mark.parametrize("language", TEXT)
def test_every_result_links_to_fbr(app, language):
    app.reply = {**ANSWER, "language": language}
    app.chat_input[0].set_value("Hello").run()
    line = next(m.value for m in app.markdown if CARD[language]["check_fbr"] in m.value)
    assert "https://example.com/a.pdf#page=5" in line and "https://www.fbr.gov.pk" in line
    app.reply = {"answer": "Monthly or yearly?", "choices": ["monthly", "yearly"], "sources": [], "language": language, "outcome": "asked"}
    app.chat_input[0].set_value("Tax?").run()
    assert sum(CARD[language]["check_fbr"] in m.value for m in app.markdown) == 1           # a question back is not a result


FOUND = [{"id": "sro-1", "number": "S.R.O. 2340(I)/2026", "title": "Draft Income Tax Return for Tax Year 2027", "date": "2026-12-02", "url": "https://download1.fbr.gov.pk/a(I).pdf", "state": "draft"},
         {"id": "circular-2", "number": "Circular No. 04 of 2026-27", "title": "Extension", "date": "2026-10-15", "url": "https://download1.fbr.gov.pk/b.pdf", "state": "update",
          "tax_year": 2026, "deadline": "2026-10-31", "checks": {"number": True, "agree": True}},
         {"id": "circular-3", "number": "Circular No. 03/2026-27", "title": "Extension", "date": "2026-09-30", "url": "https://download1.fbr.gov.pk/c.pdf", "state": "update",
          "tax_year": 2026, "deadline": "2026-10-15", "checks": {"number": True, "agree": True}},
         {"id": "circular-4", "number": "Circular No. 01/2026-27", "title": "Extension", "date": "2026-09-29", "url": "https://download1.fbr.gov.pk/d.pdf", "state": "unsure",
          "tax_year": 2026, "deadline": None, "checks": {"number": True, "agree": False}}]


@pytest.mark.parametrize("language", TEXT)
def test_what_fbr_announced_is_shown_and_used(app, language):
    updates.FOLDER.mkdir()
    (updates.FOLDER / "news.json").write_text(json.dumps({"checked": "2026-12-31T10:00", "notices": [{**n, "found": date.today().isoformat()} for n in FOUND]}))
    app.segmented_control[0].set_value(language).run()
    words = TOOLS_TEXT[language]["news"]
    button(app, words["banner_go"]).click().run()
    said = texts(app)
    assert not app.exception and app.session_state["page"] == "news" and all(words["states"][s] in said for s in ("draft", "update", "replaced", "unsure"))
    assert "31" in said and words["checks"]["agree"] in said and "check_circle" in said and "cancel" in said
    button(app, TOOLS_TEXT[language]["back_to_chat"]).click().run()
    button(app, words["banner_close"]).click().run()
    assert not [b for b in app.button if b.label == words["banner_go"]]
    app.chat_input[0].set_value("When must I file my return?").run()
    assert not app.exception and "31" in app.info[0].value and "b.pdf" in app.info[0].value
    app.chat_input[0].set_value("What is a surcharge?").run()
    assert len([i for i in app.info if "b.pdf" in i.value]) == 1                      # only beside the question about the date


@pytest.mark.parametrize("language", TEXT)
def test_the_start_page_says_how_current_the_law_is(app, language):
    app.segmented_control[0].set_value(language).run()
    assert any("30.06.2026" in c.value for c in app.caption) and not app.warning
    updates.FOLDER.mkdir()
    problem = {"up_to": "2027-06-30", "url": "https://download1.fbr.gov.pk/new.pdf", "why": "x"}
    (updates.FOLDER / "status.json").write_text(json.dumps({"checked": "2027-07-20T10:00", "problem": problem}))
    app.run()
    assert "30.06.2027" in app.warning[0].value and problem["url"] in app.warning[0].value
    assert any("20.07.2027" in c.value for c in app.caption)


def test_the_slab_simulator(app):
    open_tool(app, "simulator")
    assert [m.value for m in app.metric] == ["Rs 13,000", "Rs 13,000", "Rs +0"]


def test_the_letter_to_the_employer(app):
    open_tool(app, "letter")
    app.text_input(key="letter-salary").set_value("300,000")
    app.text_input(key="letter-tax").set_value("45,000").run()
    assert not app.exception and "Rs 45,000 was deducted" in app.code[0].value


@pytest.mark.parametrize("part,said,field,value,other", [("spent", "Petrol 15,000 a month", "transport", "15,000", "tuition"), ("lowers", "School fees 25,000 a month", "tuition", "25,000", "transport")])
def test_each_part_of_the_budget_takes_a_file_a_voice_note_and_a_sentence(app, part, said, field, value, other):
    open_tool(app, "budget")
    app.text_input(key="budget-salary").set_value("2 lakh")
    app.text_input(key=f"fill-text-budget-{part}").set_value(said)
    next(b for b in app.button if f"fill-budget-{part}" in str(b.key) or b.form_id == f"fill-budget-{part}").click().run()
    assert not app.exception and app.text_input(key=f"budget-{field}").value == value and not app.text_input(key=f"budget-{other}").value
    assert app.text_input(key="budget-salary").value == "2 lakh"                             # what was typed before is kept
    button(app, "Calculate").click().run()
    assert not app.exception and app.metric


def test_a_sentence_fills_the_budget(app):
    open_tool(app, "budget")
    app.text_input(key="fill-text-budget").set_value("Salary 2 lakh, rent 60,000 and 7,500 for Ali")
    button(app, TOOLS_TEXT["english"]["fill_go"]).click().run()
    assert not app.exception and app.text_input(key="budget-salary").value == "200,000" and app.text_input(key="budget-home").value == "60,000"
    app.selectbox[0].set_value("family").run()
    assert not app.exception and app.text_input(key="budget-family").value == "7,500"
    button(app, "Calculate").click().run()
    assert not app.exception and app.metric


def test_a_sentence_fills_two_salaries(app):
    open_tool(app, "offers")
    app.text_input(key="fill-text-offers").set_value("First 150,000, second 2 lakh with a bonus of 3 lakh")
    button(app, TOOLS_TEXT["english"]["fill_go"]).click().run()
    assert not app.exception and [app.text_input(key=f"offer-{k}").value for k in ("salary-0", "salary-1", "bonus-1")] == ["150,000", "200,000", "300,000"]


def test_one_sentence_fills_the_trap_finder(app):
    open_tool(app, "traps")
    go = lambda text: (app.text_input(key="fill-text-traps").set_value(text), button(app, TOOLS_TEXT["english"]["fill_go"]).click().run())
    go(TOOLS_TEXT["english"]["fill_examples"]["traps"] + ", bonus 3 lakh a year, Zakat 5,000 a month")
    assert not app.exception and [app.text_input(key=f"trap-{k}").value for k in ("salary", "other", "bonus", "zakat")] == ["250,000", "1,050,000", "300,000", "60,000"]
    go("Salary 200000, rent 60000, gorceries 25000, school fee 15000, gas 7500")                # rent paid or received? The user says
    asked = [s for s in app.selectbox if s.label.startswith("What is Rs")]
    assert [s.label for s in asked] == ["What is Rs 25,000? (gorceries 25000)"] and "gas 7500" in app.info[0].value and app.text_input(key="trap-tuition").value == "15,000"
    asked[0].set_value("skip").run()
    rent = lambda: next((r for r in app.radio if r.label == "Rent of Rs 60,000: do you earn it or pay it?"), None)
    rent().set_value("monthly").run()
    assert not app.exception and app.text_input(key="trap-other").value == "720,000" and not rent()
    go("Salary 200000, rent 60000")
    rent().set_value("paid").run()
    assert not app.exception and not rent() and "rent 60000" in app.info[0].value
    go("Salary 200000, rent 900,000 salana")
    asked = next(r for r in app.radio if r.label.startswith("Rent of Rs 900,000"))
    assert len(asked.options) == 2                                                             # the year is said, so it is not asked again
    asked.set_value("yearly").run()
    assert app.text_input(key="trap-other").value == "900,000"


@pytest.mark.parametrize("facts", [(2027, 3_000_000, 1_050_000), (2027, 2_400_000), (2026, 3_000_000, 500_000, 100_000), (2026, 12_000_000), (2027, 500_000), (2027, 1_480_000, 0, 0, 200_000, 2)])
def test_the_steps_of_a_trap_report_add_up(facts):
    from src import trap_chat, traps
    r = traps.report(traps.Facts(*facts))
    low, fixed, rate = traps.slab(facts[0], r.tax.taxable, r.tax.salary_table)
    assert fixed + round((r.tax.taxable - low) * rate / 100) + r.tax.surcharge == r.tax.total
    for points in trap_chat.steps(r):
        assert len(points) >= 4 and f"{r.in_hand:,}" in " ".join(points) and "{" not in " ".join(points)


def test_the_trap_finder_and_its_chat(app):
    open_tool(app, "traps")
    app.chat_input(key="trap-question").set_value("Am I in a trap?").run()
    assert not app.exception and "I need your salary first" in str([m.value for m in app.markdown])
    app.text_input(key="trap-salary").set_value("250,000")
    app.text_input(key="trap-other").set_value("10.5 lakh")
    button(app, "Find the traps").click().run()
    assert not app.exception and [m.value for m in app.metric][:2] == ["Rs 990,000", "Rs 3,060,000"]
    assert "You are in a trap" in app.error[0].value
    said = texts(app)                                                             # worked out step by step, in two languages
    assert all(x in said for x in ("Your salary is 74.07% of that", "salary 74.07% hai", "Rs 650,000 on the first Rs 3,200,000, and 40% on the other Rs 850,000", "Rs 516,000 hota", "Rs 423,999 zyada"))
    assert "one-fifth off for repairs, Rs 210,000" in said and "paanchwan hissa" in said and "Section 60, page 137" in said and "Section 15A, page 77" in said and "Section 63, page 142" in said and "#page=137" in said
    app.chat_input(key="trap-question").set_value("rent 3 lakh kam ho jaye to").run()
    assert not app.exception and "750,000" in str([m.value for m in app.markdown])
    app.text_input(key="trap-other").set_value("0")
    button(app, "Find the traps").click().run()
    assert not app.exception and not app.error and "not in a trap" in app.success[0].value


@pytest.mark.parametrize("speaks", ["english", "roman_urdu", "urdu"])
def test_the_tax_folder_ends_in_a_pdf_and_the_filing_steps(app, speaks):
    from src import tax_folder
    app.session_state["language"] = speaks
    app.session_state["folder"] = {"papers": [tax_folder.Paper("certificate.pdf", "certificate", {"salary": 3_000_000, "tax": 340_000}, year=2026),
                                              tax_folder.Paper("rent.pdf", "paper", {}, [("Rent receipt", 600_000)]), tax_folder.Paper("bad.pdf", "unread")], "files": 3, "round": 1}
    app.session_state["folder-year"] = 2026
    open_tool(app, "folder")
    words = TOOLS_TEXT[speaks]["folder"]
    assert not app.exception and words["count"].format(used=2, all=3, year=2026) in [x.value for x in app.success]
    assert words["unsure"].format(n=1) in [x.value for x in app.warning]                                        # the rent is not counted before the user says what it is
    app.button(key="folder-go").click().run()
    assert not app.exception and "40,000" in str([x.value for x in app.success]) and app.session_state.papers == (2026, {"salary": 3_000_000, "tax": 340_000}, 0)
    app.button(key="folder-steps").click().run()
    assert not app.exception and "file" in app.session_state.tools and not app.calls
