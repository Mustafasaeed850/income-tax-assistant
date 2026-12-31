"""My tax folder: what each paper is, which ones count, what is missing, and the PDF."""
import unicodedata
from pathlib import Path

import pymupdf
import pytest

from src import commands, fill, tax_folder, tax_return
from src.tools_text import MONTHS

SAMPLE = Path(__file__).parent.parent / "evaluation" / "sample_tax_folder"
CERTIFICATE = "Certificate of Collection or Deduction of Income Tax\nPeriod | 1 July 2025 to 30 June 2026\nTaxable salary for the year | 3,000,000\nIncome tax deducted | 340,000"
slip = lambda month, salary="250,000", tax="28,333": f"Salary Slip for {month}\nGross salary | {salary}\nIncome tax | {tax}"
TEXTS = {"certificate.pdf": CERTIFICATE, "may.pdf": slip("May 2026"), "may2.pdf": slip("May 2026", "300,000", "40,000"), "june.pdf": slip("June 2026"), "new.pdf": slip("November 2026"),
         "phone.pdf": "Mobile bill\nCalls | 30,000\nSales tax | 5,000\nAdvance income tax u/s 236 @15% | 4,500\nTotal payable | 39,500", "zakat.pdf": "Receipt\nZakat paid under the Zakat and Ushr Ordinance | 50,000",
         "rent.pdf": "Rent receipt\nTotal | 600,000", "fbr.pdf": "Notice under section 114(4) of the Income Tax Ordinance\nSalary slip 250,000", "blank.pdf": "", "list.pdf": "My monthly expenses\nRent 55,000\nFood 40,000\nPetrol 12,000"}


@pytest.fixture
def papers(monkeypatch):
    monkeypatch.setattr(tax_folder.file_intake, "read_text", lambda name, data: TEXTS[name])
    return lambda *names: tax_folder.read_all([(name, name.encode()) for name in names])


def test_the_sample_folder():
    papers = tax_folder.read_all([(f.name, f.read_bytes()) for f in sorted(SAMPLE.iterdir())])
    s = tax_folder.sort(papers, tax_folder.best_year(papers))
    assert tax_folder.best_year(papers) == 2026 and s.whole_year
    assert tax_folder.totals(s.rows) == {"salary": 3_000_000, "tax": 340_000, "bills": 216_000, "other_tax": 4_500, "tuition": 240_000, "zakat": 50_000}
    assert [n for _, what, n in s.rows if what is None] == [600_000]                       # rent paid or received: the user says
    assert dict(zip((p.file for p in papers), s.state))["salary_slip_may.docx"] == "not_needed" and s.state.count("copy") == 1


def test_which_salary_papers_count(papers):
    s = tax_folder.sort(papers("may.pdf", "certificate.pdf", "june.pdf"), 2026)
    assert s.state == ["not_needed", "used", "not_needed"] and tax_folder.totals(s.rows) == {"salary": 3_000_000, "tax": 340_000}
    s = tax_folder.sort(papers("may.pdf", "may2.pdf", "june.pdf", "new.pdf"), 2026)
    assert s.state == ["used", "same_month", "used", "other_year"] and s.months == {5, 6}
    assert s.rows[0] == ("may.pdf, june.pdf", "salary", 3_000_000)
    assert tax_folder.missing_months(s, MONTHS["english"]) == MONTHS["english"][:10]
    assert tax_folder.checklist(s, {})[0] == ("salary", "need")


def test_twelve_slips_add_up_to_the_year(papers, monkeypatch):
    months = [f"{name} {2025 if n < 6 else 2026}" for n, name in enumerate(MONTHS["english"])]
    monkeypatch.setattr(tax_folder.file_intake, "read_text", lambda name, data: slip(name, "300,000" if name.startswith("June") else "200,000", "10,000"))
    s = tax_folder.sort(tax_folder.read_all([(m, m.encode()) for m in months]), 2026)
    assert tax_folder.totals(s.rows) == {"salary": 2_500_000, "tax": 120_000} and tax_folder.missing_months(s, MONTHS["english"]) == []
    assert tax_folder.checklist(s, {})[0] == ("salary", "have")


def test_other_papers(papers):
    phone, zakat, rent, notice, blank, monthly = papers("phone.pdf", "zakat.pdf", "rent.pdf", "fbr.pdf", "blank.pdf", "list.pdf")
    assert phone.found["other_tax"] == 4_500 and phone.found["bills"] <= 35_000              # the tax is not spent twice, and sales tax is no income tax
    assert zakat.found == {"zakat": 50_000} and not rent.found and rent.unplaced[0][1] == 600_000
    assert notice.kind == "notice" and blank.kind == "unread"
    assert monthly.found == {"food": 480_000, "transport": 144_000} and monthly.unplaced[0][1] == 660_000
    assert fill.read_paper(TEXTS["list.pdf"], {"home", "food", "transport"})[0] == {"home": 55_000, "food": 40_000, "transport": 12_000}


def test_a_damaged_file_and_a_copy_do_not_stop_the_rest():
    papers = tax_folder.read_all([("a.pdf", b"x"), ("a (1).pdf", b"x"), ("b.xlsx", b"y")])
    assert [p.kind for p in papers] == ["unread", "copy", "unread"] and tax_folder.best_year(papers) is None
    assert tax_folder.sort(papers, 2026).rows == []


@pytest.mark.parametrize("language", ["english", "roman_urdu", "urdu"])
def test_the_pdf_has_the_figures_and_where_they_come_from(papers, language):
    s = tax_folder.sort(papers("certificate.pdf", "phone.pdf"), 2026)
    rows = [*s.rows, ("<b>x</b>.pdf", "zakat", 50_000)]
    r = tax_return.figures(2026, tax_folder.totals(rows))
    with pymupdf.open(stream=tax_folder.pdf(language, 2026, rows, 0, s), filetype="pdf") as doc:
        text = unicodedata.normalize("NFKC", "\n".join(page.get_text() for page in doc))          # "fi" is one letter in the PDF
        assert len(doc) <= 4
    assert f"{abs(r.figures['balance']):,}" in text and "certificate.pdf" in text and "3,000,000" in text and "<b>x</b>.pdf" in text and "iris.fbr.gov.pk" in text


@pytest.mark.parametrize("said, tool", [("open my tax folder", "folder"), ("mera tax folder kholo", "folder"), ("میرا فولڈر کھولو", "folder"), ("prepare my tax return", "return")])
def test_the_chat_opens_it(said, tool):
    assert commands.wanted(said) == tool
