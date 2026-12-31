"""Salary income tax for Pakistan, tax years 2026 and 2027. No LLM is involved.

Sources (slab tables checked against the page images, not only the text layer):
- Tax year 2026: Income Tax Ordinance 2001 amended up to 20.02.2026, First Schedule, Part I,
  Division I, clause (2); FBR Circular No. 1 of 2025-26, page 4.
- Tax year 2027: Ordinance amended up to 30.06.2026, same clause; FBR Circular No. 2 of 2026-27, page 4.
- Surcharge: section 4AB (9% of tax above Rs 10 million in 2026; none for salaried people from 2027).
"""
import re
from dataclasses import dataclass
from decimal import Decimal

# (taxable income above, fixed tax in Rs, % of the amount above it), as printed in the law
SLABS = {
    2026: [(0, 0, 0), (600_000, 0, 1), (1_200_000, 6_000, 11), (2_200_000, 116_000, 23),
           (3_200_000, 346_000, 30), (4_100_000, 616_000, 35)],
    2027: [(0, 0, 0), (600_000, 0, 1), (1_200_000, 6_000, 11), (2_200_000, 116_000, 20),
           (3_200_000, 316_000, 25), (4_100_000, 541_000, 29), (5_600_000, 976_000, 32),
           (7_000_000, 1_424_000, 35)],
}
# Division I, clause (1): for people whose salary is 75% of their taxable income or less. Only src/traps.py uses it.
OTHER_SLABS = {year: [(0, 0, 0), (600_000, 0, 15), (1_200_000, 90_000, 20), (1_600_000, 170_000, 30), (3_200_000, 650_000, 40),
                      (5_600_000, 1_610_000, 45)] for year in SLABS}
SURCHARGE_PERCENT = {2026: 9, 2027: 0}
SURCHARGE_THRESHOLD = 10_000_000

ASSUMPTION = ("Uses the salary table, which applies when salary is more than 75% of taxable income. "
              "The amount entered is treated as taxable income, before any tax credits.")


@dataclass
class TaxResult:
    tax_year: int
    annual_income: int
    income_tax: int
    surcharge: int
    total_tax: int
    monthly_tax: int
    breakdown: list      # one dict per slab reached: from, to, rate, amount, tax
    assumption: str = ASSUMPTION


def _percent(amount, rate):
    """rate% of amount, rounded half up to a whole rupee, in exact integer arithmetic."""
    return (amount * rate + 50) // 100


def calculate_tax(annual_income: int, tax_year: int) -> TaxResult:
    if tax_year not in SLABS:
        raise ValueError(f"Tax year {tax_year} is not supported. Choose one of {sorted(SLABS)}.")
    if annual_income < 0:
        raise ValueError("Income cannot be negative.")
    slabs = SLABS[tax_year]

    lower, fixed, rate = [s for s in slabs if annual_income > s[0] or s[0] == 0][-1]
    income_tax = fixed + _percent(annual_income - lower, rate)

    breakdown = []
    for i, (low, _, pct) in enumerate(slabs):
        if annual_income <= low:
            break
        high = slabs[i + 1][0] if i + 1 < len(slabs) else None
        amount = (annual_income if high is None else min(annual_income, high)) - low
        breakdown.append({"from": low, "to": high, "rate": pct, "amount": amount, "tax": _percent(amount, pct)})

    surcharge = _percent(income_tax, SURCHARGE_PERCENT[tax_year]) if annual_income > SURCHARGE_THRESHOLD else 0
    total = income_tax + surcharge
    return TaxResult(tax_year, annual_income, income_tax, surcharge, total, (total + 6) // 12, breakdown)


def before_tax_salary(monthly_take_home: int, tax_year: int) -> int:
    """The monthly salary that leaves this take-home pay when income tax is the only deduction."""
    low, high = monthly_take_home, monthly_take_home * 2
    while low < high:
        middle = (low + high) // 2
        if middle - calculate_tax(middle * 12, tax_year).monthly_tax >= monthly_take_home:
            high = middle
        else:
            low = middle + 1
    return low


UNITS = {"k": 1_000, "thousand": 1_000, "hazar": 1_000, "hazaar": 1_000, "ہزار": 1_000,
         "lakh": 100_000, "lac": 100_000, "lakhs": 100_000, "lacs": 100_000, "l": 100_000, "لاکھ": 100_000,
         "m": 1_000_000, "mn": 1_000_000, "million": 1_000_000,
         "crore": 10_000_000, "crores": 10_000_000, "karor": 10_000_000, "کروڑ": 10_000_000}
_IGNORED = re.compile(r"(?i)\b(?:(?:rs|pkr|rupees|rupay|monthly|yearly|annual|mahana|salana|p\.?[ma]|(?:per|a) (?:month|year))\b\.?"
                      r"|روپے|ماہانہ|سالانہ)|/-")      # currency and period words around the number
_AMOUNT = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*([^\W\d_]+)?")


def parse_amount(text: str) -> int:
    """'1.5 lakh', 'Rs. 1,50,000', '150k' or '1 lakh 50 hazar' -> whole rupees."""
    cleaned = _IGNORED.sub(" ", text)
    parts = _AMOUNT.findall(cleaned)
    if not parts or "-" in cleaned:
        raise ValueError(f"No single amount found in {text!r}.")
    total, previous = Decimal(0), None
    for number, unit in parts:
        if unit and unit.lower() not in UNITS:
            raise ValueError(f"Unknown unit {unit!r} in {text!r}.")
        if not unit and len(parts) > 1:
            raise ValueError(f"More than one amount in {text!r}.")
        size = UNITS.get(unit.lower(), 1)
        if previous and size >= previous:        # "1 lakh 50 hazar" is one amount; "1.5 lakh / 1.5 lakh" is two
            raise ValueError(f"More than one amount in {text!r}.")
        total, previous = total + Decimal(number.replace(",", "")) * size, size
    return int(total)


def to_annual(amount: int, period: str) -> int:
    """period is 'monthly' or 'yearly'."""
    return amount * {"monthly": 12, "yearly": 1}[period]
