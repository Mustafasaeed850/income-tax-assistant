import re
from concurrent.futures import ThreadPoolExecutor

import pytest

from src import retrieval
from src.retrieval import load_chunks, merge, search_bm25
from src.tax_calculator import SLABS

CHUNKS = load_chunks()


def text_of(section_start):
    return " ".join(c["text"] for c in CHUNKS if c["section"].startswith(section_start))


def test_chunk_ids_are_unique_and_every_chunk_is_citable():
    assert len({c["chunk_id"] for c in CHUNKS}) == len(CHUNKS)
    assert all(c["title"] and c["url"].startswith("https://") and c["section"] for c in CHUNKS)


def test_repealed_text_is_not_in_the_knowledge_base():
    ordinance = " ".join(c["text"] for c in CHUNKS if c["doc_id"] == "ordinance")
    assert "substituted by the Finance Act" not in ordinance          # footnote wording
    assert "616,000" not in ordinance                                 # tax year 2026 slab table, now replaced
    assert "one hundred and twenty days or more" not in text_of("Section 82.")   # omitted in 2021


@pytest.mark.parametrize("section,phrase", [
    ("Section 4AB.", "no surcharge shall be payable"),
    ("Section 82.", "eighty-three"),
    ("Section 118.", "30th day of September"),
    ("Section 149.", "paying salary to an employee shall"),
    ("Section 170.", "three"),
    ("Section 174.", "six"),
    ("Section 182.", "0.1% of the tax payable"),
    ("Section 182A.", "twenty-five"),
])
def test_key_sections_hold_the_current_rule(section, phrase):
    assert phrase in text_of(section)


@pytest.mark.parametrize("year,doc", [(2026, "circular-1"), (2027, "circular-2")])
def test_calculator_and_documents_agree_on_the_slabs(year, doc):
    """The calculator and the text the assistant cites must never disagree."""
    text = next(c["text"] for c in CHUNKS if c["doc_id"] == doc and f"tax year {year} slabs" in c["section"])
    lines = re.findall(r"Above Rs ([\d,]+).*?: (?:Rs ([\d,]+) \+ )?(\d+)%", text)
    found = [tuple(int((x or "0").replace(",", "")) for x in line) for line in lines]
    assert found == SLABS[year][1:]


def test_merge_ranks_chunks_found_by_both_searches_first():
    a, b, c = ({"chunk_id": x} for x in "abc")
    assert [x["chunk_id"] for x in merge([a, b], [b, c])] == ["b", "a", "c"]


# Keyword search only: checks that the documents can be found, not the final retrieval quality.
@pytest.mark.parametrize("query,section", [
    ("surcharge salaried individual taxable income exceeds ten million", "4AB"),
    ("due date return of income salaried individual 30th September", "Section 118."),
    ("active taxpayers list surcharge late return individual", "182A"),
    ("tax on cash withdrawal from bank not on active taxpayers list", "231AB"),
    ("penalty for not filing income tax return within due date", "Section 182."),
    ("tax credit contribution approved pension fund", "Section 63."),
    ("reset password Iris login", "Password for Iris"),
])
def test_keyword_search_finds_the_right_section(query, section):
    assert any(section in c["section"] for c in search_bm25(query, 5))


def test_links_open_the_page_that_holds_the_passage():
    """The date for salaried people is on the second page of section 118."""
    pages = {c["page"] for c in CHUNKS if c["section"].startswith("Section 118.")}
    salaried = next(c for c in CHUNKS if c["section"].startswith("Section 118.") and "in the case of a salaried individual" in c["text"])
    assert len(pages) > 1 and salaried["page"] == min(pages) + 1


def test_the_index_can_be_opened_by_two_users_at_once(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test")
    retrieval._open_store.cache_clear()
    with ThreadPoolExecutor(6) as pool:
        assert len({id(store) for store in pool.map(lambda _: retrieval.vector_store(), range(6))}) == 1
    retrieval._open_store.cache_clear()
