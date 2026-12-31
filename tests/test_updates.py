"""Finding, checking and using a newer Income Tax Ordinance, without the internet or an API key."""
from datetime import date
from pathlib import Path

import pytest

from src import agent, build_knowledge_base, retrieval, updates
from src.tax_calculator import SLABS, SURCHARGE_PERCENT, calculate_tax
from src.updates import CheckFailed

RAW = Path("data/raw")
JUNE, FEBRUARY = date(2026, 6, 30), date(2026, 2, 20)
URL = "https://download1.fbr.gov.pk/Docs/new.pdf"


def link(url, title):
    return f'<a href="{url}" target="_blank">{title}</a>'


@pytest.fixture(scope="module")
def june():
    return updates.read_ordinance(RAW / "ordinance_2026-06-30.pdf", JUNE)


@pytest.fixture
def knows_only_2026(monkeypatch):
    """The app as it was before the June 2026 Ordinance came out."""
    monkeypatch.setattr(updates, "INCLUDED", FEBRUARY)
    monkeypatch.delitem(SLABS, 2027)
    monkeypatch.delitem(SURCHARGE_PERCENT, 2027)
    monkeypatch.setattr(retrieval, "build_vector_index", lambda chunks, store: len(chunks))
    monkeypatch.setattr(retrieval, "_open_store", lambda folder: None)
    monkeypatch.setattr(build_knowledge_base, "rate_card_sections", lambda: ())          # slow to read, and not part of the update
    before = retrieval.CHUNKS_FILE, retrieval.CHROMA_DIR
    yield
    retrieval.use(*before)


@pytest.fixture
def fbr(monkeypatch):
    """FBR's website, with the real June 2026 PDF as its newest Ordinance."""
    site, asked = {updates.PAGE: link(URL, "Income Tax Ordinance, 2001 Amended upto 30.06.2026").encode(),
                   URL: (RAW / "ordinance_2026-06-30.pdf").read_bytes()}, []
    monkeypatch.setattr(updates, "fetch", lambda url: asked.append(url) or site[url])
    return site, asked


@pytest.mark.parametrize("title,expected", [
    ("Income Tax Ordinance, 2001 Amended upto 30.06.2026", JUNE),
    ("Income Tax Ordinance, 2001 amended up to 30th June, 2027", date(2027, 6, 30)),
    ("Income Tax Ordinance, 2001 Amended upto 31.02.2026", None),
    ("Income Tax Rules, 2002", None),
])
def test_date_in_a_title(title, expected):
    assert updates.amended_up_to(title) == expected


def test_newest_ordinance_wins_whatever_the_order():
    page = link("https://a.pdf", "Amended upto 20.02.2026") + link("https://b.pdf", "<b>Amended</b>\n upto 30.06.2026") + link("https://c.pdf", "Form")
    assert updates.newest_ordinance(page) == (JUNE, "https://b.pdf")
    with pytest.raises(ValueError):
        updates.newest_ordinance("<p>new design</p>")


@pytest.mark.parametrize("url", ["http://download1.fbr.gov.pk/a.pdf", "https://fbr.gov.pk.example.com/a.pdf", "https://example.com/a.pdf", "file:///etc/passwd"])
def test_only_fbr_is_contacted(url):
    with pytest.raises(CheckFailed):
        updates.fetch(url)


def test_rates_read_from_both_real_ordinances_match_the_hand_checked_ones(june):
    february = updates.read_ordinance(RAW / "ordinance_2026-02-20.pdf", FEBRUARY)
    for (year, slabs, surcharge, *_), expected in ((february, 2026), (june, 2027)):
        assert (year, slabs, surcharge) == (expected, SLABS[expected], SURCHARGE_PERCENT[expected])


@pytest.mark.parametrize("old,new", [
    ("20%", "21%"),                         # the fixed tax of the next slab no longer adds up
    ("316,000", "361,000"),                 # digits swapped
    ("exceeds Rs. 3,200,000", "exceeds Rs. 3,300,000"),        # a gap between two slabs
    ("29%", "29.5%"),                       # the calculator works in whole percent
    ("0%", "2%"),                           # no tax-free slab
    ("5. Where", "6. Where"),               # a row is missing
    ("Where taxable income exceeds Rs. 7,000,000/-", "Where taxable income is over Rs. 7,000,000/-"),
])
def test_a_table_with_one_mistake_is_refused(june, old, new):
    clause = june[3]
    assert updates.read_slabs(clause) == SLABS[2027] and old in clause
    with pytest.raises(CheckFailed):
        updates.read_slabs(clause.replace(old, new, 1))


def test_an_ordinance_without_the_new_budget_is_refused():
    with pytest.raises(CheckFailed, match="Finance Act 2026"):
        updates.tax_year_of(JUNE, "as amended by the Finance Act, 2025")


def test_a_new_law_is_found_checked_and_used(knows_only_2026, fbr):
    assert updates.use_newest() == FEBRUARY and 2027 not in SLABS
    updates.check()
    assert updates.use_newest() == JUNE and "problem" not in updates.status()
    assert calculate_tax(2_100_000, 2027).total_tax == 105_000
    sources = [c for c in retrieval.load_chunks() if "tax year 2027 slabs" in c["section"] and c["doc_id"] == "ordinance"]
    assert sources and all(c["url"] == URL and c["page"] >= 526 for c in sources)       # the calculation can be checked at its source
    assert "7,000,000" in "".join(c["text"] for c in sources)
    updates.check()
    assert fbr[1] == [updates.PAGE, URL, updates.PAGE]                                   # downloaded once only


def test_a_law_that_fails_a_check_is_not_used(knows_only_2026, fbr):
    fbr[0][URL] = b"<html>Not found</html>"
    updates.check()
    updates.check()
    assert updates.use_newest() == FEBRUARY and 2027 not in SLABS
    assert updates.status()["problem"]["why"] == "the file is not a PDF" and fbr[1].count(URL) == 1


def test_an_update_that_stops_halfway_is_not_used(knows_only_2026, fbr, monkeypatch):
    def no_credit(chunks, store):
        raise RuntimeError("no credit")
    monkeypatch.setattr(retrieval, "build_vector_index", no_credit)
    with pytest.raises(RuntimeError):
        updates.check()
    assert updates.use_newest() == FEBRUARY and updates.status() == {}                   # so it is tried again


def test_rates_changed_in_the_middle_of_a_year_need_a_person(monkeypatch):
    monkeypatch.setitem(SURCHARGE_PERCENT, 2027, 5)
    with pytest.raises(CheckFailed, match="during the year"):
        updates.read_ordinance(RAW / "ordinance_2026-06-30.pdf", JUNE)


def test_the_tax_year_changes_on_1_july():
    assert [agent.current_tax_year(d) for d in (date(2027, 6, 30), date(2027, 7, 1))] == [2027, 2028]
