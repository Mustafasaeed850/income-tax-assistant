"""The app without an LLM: chat, checking a file's values, the three languages, colours, and messages when something goes wrong."""
import re
from pathlib import Path

import httpx
import openai
import pytest
from streamlit.testing.v1 import AppTest

from evaluation.make_files import FILES
from src import agent, messages
from src.file_intake import PayDetails
from src.style import COLOURS
from src.tax_calculator import calculate_tax
from src.ui_text import CARD, TEXT

APP = str(Path(__file__).parents[1] / "app.py")
SOURCE = {"title": "Ordinance", "section": "Section 182", "url": "https://example.com/a.pdf", "page": 5, "text": "Ordinance > 182\nThe penalty is...", "number": 1}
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
    assert "https://example.com/a.pdf#page=5" in texts(app) and app.text[0].value == "The penalty is..."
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


def test_without_a_key_the_app_says_what_to_do(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    at = AppTest.from_file(APP, default_timeout=30).run()
    assert "OPENAI_API_KEY" in at.warning[0].value and at.chat_input[0].disabled and not at.file_uploader


@pytest.mark.parametrize("mode", COLOURS)
def test_text_is_readable(mode):
    def light(colour):
        parts = [int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        return sum(w * (p / 12.92 if p <= 0.03928 else ((p + 0.055) / 1.055) ** 2.4) for w, p in zip((0.2126, 0.7152, 0.0722), parts))
    c = COLOURS[mode]
    pairs = [("text", s) for s in ("surface", "page", "tint", "user")] + [("muted", s) for s in ("surface", "page", "tint")] + \
            [("link", s) for s in ("surface", "tint")] + [("on-band", "band"), ("on-band-muted", "band"), ("on-band", "button"), ("gold", "band"), ("on-gold", "gold")]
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
