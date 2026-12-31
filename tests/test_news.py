"""FBR's circulars and SROs: which ones are picked, what is read from them, and when the app believes a new date. FBR is never contacted."""
import json
from datetime import date

import pymupdf
import pytest

from src import commands, news, pay_items, pay_law, updates


class Today(date):
    @classmethod
    def today(cls):
        return cls(2026, 12, 31)


LETTER = """Circular No. 04 of 2026-27
Subject: Extension in Date of Filing of Income Tax Returns for Tax Year 2026
In exercise of the powers conferred under Section 214A of the Income Tax
Ordinance, 2001, the Federal Board of Revenue is pleased to further extend the date
of filing of Income Tax Returns for Tax Year 2026 upto 31st October, 2026, in the
case of persons who were required to file their returns by 30th September, 2026, and
whose date of filing had earlier been extended upto 15th October, 2026, vide Circular
No. 3 of 2026-27 (IR-Operations) dated 30th September, 2026."""
NOTICE = {"id": "circular-4", "number": "Circular No. 04 of 2026-27", "title": "Extension in Date of Filing of Income Tax Returns for Tax Year 2026", "date": "2026-10-15", "url": "https://download1.fbr.gov.pk/4.pdf"}


def test_the_new_date_is_read_and_checked():
    year, new, checks = news.read_extension(NOTICE, LETTER)
    assert (year, new) == (2026, date(2026, 10, 31)) and all(checks.values()) and len(checks) == 6


def test_the_words_of_other_years():
    text = ("Circular No.3 of 2024-25 In exercise of the powers conferred under Section 214A the date of filing of Income Tax Return for Tax Year 2024, for the persons who were required to file their returns by "
            "September 30th, 2024 and was extended up to October 14th, 2024 vide Circular No. 2 of 2024-25 dated September 30th 2024, is further extended to October 31st, 2024, in wake of the Cabinet "
            "Division's notification No.10-01/2024-Min-II dated 7th October, 2024.")
    year, new, checks = news.read_extension({"title": "Extension in Date of Filling of Income Tax Returns for Tax Year 2024", "number": "Circular No 03 of 2024-25", "date": "2024-10-14"}, text)
    assert (year, new) == (2024, date(2024, 10, 31)) and all(checks.values())


@pytest.mark.parametrize("old,new,failed", [("No. 04 of", "No. 05 of", "number"), ("Section 214A", "Section 21", "power"), ("Tax Year 2026 upto", "Tax Year 2025 upto", "year"), ("31st October, 2026", "31st October, 2028", "sensible"),
                                            ("30th September, 2026", "31st December, 2026", "salaried"), ("31st October, 2026", "45th October, 2026", "agree"), ("31st October", "20th September", "agree")])
def test_a_doubtful_notice_is_not_believed(old, new, failed):
    checks = news.read_extension(NOTICE, LETTER.replace(old, new))[2]
    assert not checks[failed]


@pytest.mark.parametrize("title,wanted", [("Draft Income Tax Return for Tax Year 2027", True), ("Finance Act, 2026 - Explanation of Important Amendments", True), ("Rates of tax on salary under section 149", True),
                                          ("Exemption of Default Surcharge and Penalties of PIACL", False), ("Valuation of Properties with respect to Abbottabad", False), ("Amendment proposed in rule 73", False)])
def test_only_what_concerns_salaried_people(title, wanted):
    assert bool(news.ABOUT_SALARIES.search(title)) == wanted


@pytest.fixture
def fbr(monkeypatch):
    """FBR's two lists and its files, on a fixed day."""
    with pymupdf.open() as pdf:
        pdf.new_page().insert_text((50, 100), LETTER, fontsize=11)
        page = pdf.tobytes()
    stamp = lambda y, m, d: f"/Date({int(updates.datetime(y, m, d, 12).timestamp() * 1000)})/"
    row = lambda n, number, title, day: {"DocumentID": n, "SROID": n, "DocumentNumber": number, "SRONumber": number, "DocumentTitle": title, "Title": title, "CreationDate": day and stamp(*day), "UploadedFile1": f"https://download1.fbr.gov.pk/{n}.pdf"}
    lists = {news.CIRCULARS[0]: [row(4, NOTICE["number"], NOTICE["title"], (2026, 10, 15)), row(1, "old", NOTICE["title"], (2025, 10, 15)), row(0, None, "Finance Act", None)],
             news.SROS[0]: [row(9, "2340(I)/2026", "Draft Income Tax Return for Tax Year 2027", (2026, 12, 2)), row(8, "1", "Valuation of Properties", (2026, 12, 2))]}
    asked = []

    def fetch(url, form=None):
        asked.append(url)
        return json.dumps({"data": lists[url]}).encode() if url in lists else page
    monkeypatch.setattr(updates, "fetch", fetch)
    monkeypatch.setattr(news, "date", Today)
    return asked


def test_a_notice_is_pictured_read_and_used_once(fbr):
    news.check()
    draft, extension = news.saved()["notices"]
    assert (draft["state"], news.meaning(draft), draft["number"]) == ("draft", "draft", "S.R.O. 2340(I)/2026")
    assert (extension["state"], extension["deadline"], news.meaning(extension)) == ("update", "2026-10-31", "update")
    assert news.deadline()["id"] == extension["id"] == news.deadline(2026)["id"] and news.deadline(2027) is None and news.newest()["id"] == draft["id"]
    assert open(news.picture(extension), "rb").read().startswith(b"\x89PNG")
    files = sum(url.endswith(".pdf") for url in fbr)
    news.check()
    assert files == 2 and sum(url.endswith(".pdf") for url in fbr) == 2 and len(news.saved()["notices"]) == 2


def test_nothing_is_lost_when_fbr_is_offline(fbr, monkeypatch):
    news.check()
    before = news.saved()
    monkeypatch.setattr(updates, "fetch", lambda url, form=None: (_ for _ in ()).throw(OSError("offline")))
    with pytest.raises(OSError):
        news.check()
    assert news.saved() == before


@pytest.mark.parametrize("question,wanted", [("When must I file my return?", True), ("return kab tak file karni hai?", True), ("Return ki aakhri tareekh kya hai?", True), ("گوشوارہ کب تک جمع کرانا ہے؟", True),
                                             ("How do I file my return?", False), ("When is a bonus taxed?", False)])
def test_which_questions_are_about_the_date(question, wanted):
    assert bool(news.ASKS.search(question)) == wanted


@pytest.mark.parametrize("text,name", [("fbr ke naye circular dikhao", "news"), ("show fbr news", "news"), ("notice ka jawab likho", "notice"), ("FBR ka notice aya hai", "notice")])
def test_the_command_opens_the_right_screen(text, name):
    assert commands.wanted(text) == name


def test_every_item_of_pay_has_its_law_explained_in_three_languages():
    assert {item.name for items in pay_items.ITEMS.values() for item in items} == set(pay_law.SAYS)
    assert all(len(said) == 3 and all(said) for said in pay_law.SAYS.values())
