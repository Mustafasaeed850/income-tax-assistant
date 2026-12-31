"""Slips read by rules, without the LLM: the 10 sample files, and other layouts written before the rules were tried on them."""
import json
from pathlib import Path

import pytest

from src import agent
from src.file_intake import find_by_rules, read_pay_file

FILES = Path("evaluation/files")
EXPECTED = json.loads((FILES / "expected.json").read_text(encoding="utf-8"))


@pytest.fixture(autouse=True)
def no_llm(monkeypatch):
    monkeypatch.setattr(agent, "get_llm", lambda *a, **k: pytest.fail("the LLM was used"))


@pytest.mark.parametrize("name", EXPECTED)
def test_sample_files(name):
    pay = read_pay_file(name, (FILES / name).read_bytes(), private=True)
    assert {k: getattr(pay, k) for k in ("salary", "salary_period", "tax_deducted", "tax_year")} == \
        {k: EXPECTED[name][k] for k in ("salary", "salary_period", "tax_deducted", "tax_year")} and pay.sent == ""


# text, salary, period, tax, tax year, month
LAYOUTS = {
    "two halves": ("PAYSLIP\nPay Period: Dec-2026\nEarnings | Amount | Deductions | Amount\nBasic Pay | 120,000 | Income Tax | 9,300\n"
                   "House Rent | 60,000 | EOBI | 400\nGross Earnings | 180,000 | Total Deductions | 9,700\nNet Pay | 170,300", 180_000, "monthly", 9_300, 2027, 12),
    "year to date first": ("Pay Slip - January 2027\nDescription | YTD | Current\nGross Salary | 1,050,000 | 150,000\nIncome Tax | 42,000 | 6,000", 150_000, "monthly", 6_000, 2027, 1),
    "colons and rupee signs": ("Salary slip for the month of March 2026\nGross Salary: Rs. 210,000/-\nIncome Tax: Rs. 14,333/-\nNet: Rs. 195,667/-", 210_000, "monthly", 14_333, 2026, 3),
    "tax nil": ("Salary Slip July 2026\nTotal Earnings | 48,000\nIncome tax | Nil\nNet pay | 48,000", 48_000, "monthly", 0, 2027, 7),
    "tax dash": ("Pay slip: Aug 2026\nGross pay | 50,000\nWithholding tax | -\nNet pay | 50,000", 50_000, "monthly", 0, 2027, 8),
    "offer letter": ("Dear candidate,\nWe are pleased to offer you a gross salary of PKR 275,000 per month, starting 1 September 2026.", 275_000, "monthly", None, 2027, 9),
    "yearly package": ("Offer of employment\nYour annual package will be Rs 4.2 million per annum from October 2026.", 4_200_000, "yearly", None, 2027, 10),
    "joining and print dates": ("Date of Joining: 15/03/2019\nPrinted on 02/12/2026\nPay slip for November 2026\nGross salary | 130,000\nTax deducted | 4,300", 130_000, "monthly", 4_300, 2027, 11),
    "take-home pay only": ("Salary slip October 2026\nNet salary | 144,000", 150_000, "monthly", None, 2027, 10),
    "take-home pay and tax": ("Salary slip October 2026\nNet salary | 144,000\nIncome tax | 6,000", 150_000, "monthly", 6_000, 2027, 10),
    "certificate by tax year": ("Tax Deduction Certificate\nTax Year: 2026\nGross salary | 2,400,000\nTax deducted at source | 162,000", 2_400_000, "yearly", 162_000, 2026, 6),
    "figure below label": ("Payslip\n11/2026\nGross Salary\n165,000\nIncome Tax\n7,650\nNet Salary\n157,350", 165_000, "monthly", 7_650, 2027, 11),
    "tax credit and exempt pay": ("Salary Slip Feb 2027\nMedical (exempt) | 15,000\nGross Salary | 200,000\nTax credit | 1,000\nIncome Tax | 12,000", 200_000, "monthly", 12_000, 2027, 2),
    "roman urdu": ("November 2026 ki tankhwah\nMahana tankhwah: 1.4 lakh\nTax: 5,200", 140_000, "monthly", 5_200, 2027, 11),
    "no figures": ("Dear all, the office is closed on Friday.", None, None, None, None, None),
}


@pytest.mark.parametrize("name", LAYOUTS)
def test_other_layouts(name):
    text, *expected = LAYOUTS[name]
    pay = find_by_rules("slip.pdf", text)
    assert [pay.salary, pay.salary_period, pay.tax_deducted, pay.tax_year, pay.month] == expected
