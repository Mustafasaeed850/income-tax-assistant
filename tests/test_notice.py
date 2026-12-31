"""Reading a notice and drafting the reply. The notices are made up."""
from datetime import date

import pytest

from src import notice as n

RETURN = """FEDERAL BOARD OF REVENUE
Notice under section 114(4) of the Income Tax Ordinance, 2001
Bar Code: 100000123456789 | Dated: 12-12-2026
Tax Year: 2025
You are required to furnish your return of income for the tax year 2025 within 30 days of receipt of this notice.
Failure may lead to a penalty under section 182 and an assessment under section 121."""


@pytest.mark.parametrize("text,section,cited,deadline,from_law", [
    (RETURN, "114", "114(4)", date(2027, 1, 11), False),
    ("Date: 5th January, 2027\nNotice to furnish wealth statement u/s 116(1). Furnish it on or before 20 January 2027.", "116", "116(1)", date(2027, 1, 20), False),
    ("Dated 01.12.2026 Show cause notice under section 122 (9) read with section 111(1)(b). Submit your reply by December 18, 2026.", "122", "122(9)", date(2026, 12, 18), False),
    ("NOTICE OF DEMAND Section 137(2)\nDate: 10/12/2026\nYou are required to pay Rs 145,300 as tax.", "137", "137(2)", date(2027, 1, 9), True),
    ("Notice u/s 176. Dated: 02-01-2027. Provide bank statements within fifteen (15) days.", "176", "176", date(2027, 1, 17), False),
    ("Selection for audit under section 214C for tax year 2025", "177", "214C", None, False),
    ("Your electricity bill for December", None, "", None, False),
])
def test_what_a_notice_says(text, section, cited, deadline, from_law):
    found = n.read(text)
    assert (found.section, found.cited, found.deadline, found.from_law) == (section, cited, deadline, from_law)


def test_the_other_details():
    found = n.read(RETURN)
    assert (found.dated, found.tax_year, found.reference, found.amount) == (date(2026, 12, 12), 2025, "100000123456789", None)
    assert n.read("Section 122(9), section 111 and section 177").others == ("111", "177")
    assert n.read("Section 137. Pay Rs. 145,300/- now").amount == 145_300


@pytest.mark.parametrize("section", n.KINDS)
def test_every_kind_rests_on_words_in_the_law(section):
    passage = n.law(section)
    assert passage["section"].startswith(f"Section {section}.") and passage["key_line"] in passage["text"]


@pytest.mark.parametrize("section", n.KINDS)
@pytest.mark.parametrize("stance", n.STANCES)
def test_the_reply_leaves_nothing_unfilled_by_mistake(section, stance):
    letter = n.reply(n.Notice(section, f"{section}(1)", tax_year=2025, amount=5000), stance, "I was abroad.")
    assert "{" not in letter and "None" not in letter and "I was abroad." in letter and f"section {section}(1)" in letter


def test_a_reply_never_claims_what_was_not_chosen():
    letter = n.reply(n.read(RETURN), "time")
    assert "12 December 2026" in letter and "more time" in letter and "I have" not in letter and "[Your reason" in letter
