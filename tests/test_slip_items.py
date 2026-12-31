"""The lines of a salary slip: which allowance or deduction each one is. A line that is not known is said to be unknown."""
from pathlib import Path

import pytest

from src import saving, slip_items, traps
from src.file_intake import read_text
from src.tools_text import TOOLS_TEXT

FILES = Path(__file__).parents[1] / "evaluation" / "files"


def names(text):
    known, unknown = slip_items.read(text)
    return {(line.item.name if line.item else line.taken): line.amount for line in known}, [line.label for line in unknown]


@pytest.mark.parametrize("file,expected", [
    ("word_1_slip.docx", {"basic": 100_000, "house_rent": 45_000, "medical": 10_000, "utilities": 5_000, "own_fund": 8_000, "income_tax": 7_100}),
    ("pdf_1_slip.pdf", {"basic": 250_000, "house_rent": 75_000, "medical": 25_000, "income_tax": 40_917, "other": 10_000}),
    ("email_2_attachment.eml", {"basic": 110_000, "house_rent": 50_000, "conveyance": 20_000, "income_tax": 12_300, "other": 400}),
    ("image_2_photo.jpg", {"basic": 180_000, "house_rent": 70_000, "conveyance": 25_000, "income_tax": 31_500, "other": 20_000}),
    ("email_1_body.eml", {"income_tax": 23_000})])
def test_the_lines_of_the_sample_slips(file, expected):
    assert names(read_text(file, (FILES / file).read_bytes())) == (expected, [])


@pytest.mark.parametrize("text,expected", [
    ("Basic 1 lakh, house rent 45,000, medical 15 hazar, income tax 7,100, EOBI 400", {"basic": 100_000, "house_rent": 45_000, "medical": 15_000, "income_tax": 7_100, "other": 400}),
    ("بنیادی تنخواہ 1 لاکھ، ہاؤس رینٹ 45,000، میڈیکل 10,000، انکم ٹیکس 7,100", {"basic": 100_000, "house_rent": 45_000, "medical": 10_000, "income_tax": 7_100}),
    ("With. Tax | Rs30,573\nMedical AllowanceRs. 232,900/-\nIncome Tax (Sec 149): 57926", {"income_tax": 57_926, "medical": 232_900}),
    ("Absent Deduction | 3,900\nZakat | 2,000\nVPS contribution | 5,000\nEmployer PF contribution | 8,000", {"unpaid": 3_900, "zakat": 2_000, "pension_paid": 5_000, "provident": 8_000}),
    ("Gross salary | 100,000\nTotal deductions | 9,000\nLess Deductions | 9,000\nNet pay | 91,000\nBank account | 23776", {})])
def test_how_slips_write_it(text, expected):
    assert names(text) == (expected, [])


def test_what_is_not_known_is_not_guessed():
    assert names("Govt Share | 21,500\nTeaching allowance | 9,000\nTax Exempt Allowance | 87,700") == ({}, ["Govt Share", "Teaching allowance", "Tax Exempt Allowance"])


def test_the_tax_free_part_of_the_medical_allowance():
    assert slip_items.medical(slip_items.read("Basic salary | 100,000\nMedical allowance | 15,000")[0]) == (10_000, 5_000)
    assert slip_items.medical(slip_items.read("Medical allowance | 15,000")[0]) is None


def test_every_deduction_has_words_in_three_languages_and_a_law():
    for language in TOOLS_TEXT:
        assert set(TOOLS_TEXT[language]["pay"]["taken"]) == set(slip_items.TAKEN) == set(slip_items.LAW)
    assert all(saving.law(law) if law else traps.law("later") for law in slip_items.LAW.values())
