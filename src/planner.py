"""Tax sums beyond one salary: job offers, tax credits, a whole year of slips, and a whole payroll. No LLM is involved.

Sources in the Income Tax Ordinance 2001: section 60 (Zakat), 60D (tuition fees), 61 (donations), 63 (pension fund),
149 (how an employer works out the tax for each month).
"""
import csv
import io
import re
from dataclasses import dataclass, field

from src import retrieval
from src.messages import ROUNDING
from src.tax_calculator import SLABS, SURCHARGE_PERCENT, SURCHARGE_THRESHOLD, calculate_tax

MONTHS = 12


# ---------- Two job offers, or before and after a raise ----------

@dataclass
class Offer:
    yearly: int
    tax: int
    take_home: int            # a month, with the bonus spread over the year


def offer(monthly, bonus, tax_year):
    yearly = monthly * MONTHS + bonus
    tax = calculate_tax(yearly, tax_year).total_tax
    return Offer(yearly, tax, round((yearly - tax) / MONTHS))


# ---------- Tax credits and allowances ----------

DONATION_LIMIT, PENSION_LIMIT = 30, 20          # % of taxable income, sections 61(2) and 63(2)
TUITION_INCOME_LIMIT = 1_500_000                # section 60D(1)


@dataclass
class Savings:
    before: int               # tax without any of these
    after: int
    taxable: int
    zakat: int                # tax saved by each one
    tuition: int
    donations: int
    pension: int
    donation_limit: int       # the most that still lowers the tax
    pension_limit: int
    donation_more: int        # what paying up to the limit would still save
    pension_more: int


def savings(yearly, tax_year, zakat=0, tuition=0, children=0, donations=0, pension=0):
    """Allowances lower the taxable income; credits lower the tax: (A/B) x C, with A = the tax, B = the taxable income, C = the amount up to its limit."""
    before = calculate_tax(yearly, tax_year)
    after_zakat = max(0, yearly - zakat)
    allowance = min(tuition * 5 // 100, after_zakat * 25 // 100, 60_000 * children) if after_zakat < TUITION_INCOME_LIMIT else 0
    taxable = after_zakat - allowance
    assessed = calculate_tax(taxable, tax_year)
    limits = taxable * DONATION_LIMIT // 100, taxable * PENSION_LIMIT // 100
    credit = [round(assessed.income_tax * min(paid, limit) / taxable) if taxable else 0 for paid, limit in zip((donations, pension), limits)]
    by_zakat = before.total_tax - calculate_tax(after_zakat, tax_year).total_tax
    more = [round(assessed.income_tax * limit / taxable) - saved if taxable else 0 for saved, limit in zip(credit, limits)]
    return Savings(before.total_tax, assessed.total_tax - sum(credit), taxable, by_zakat,
                   before.total_tax - by_zakat - assessed.total_tax, *credit, *limits, *more)


# ---------- A monthly budget ----------

LOWERS_TAX = ("zakat", "tuition", "donations", "pension")


@dataclass
class Budget:
    take_home: int            # a month, after the tax that is left once the payments below have lowered it
    spent: int
    left: int
    saved: Savings            # for the year
    needed: int               # the monthly salary before tax that covers the budget and the savings goal


def budget(monthly, spending, goal, tax_year, children=0):
    """spending: {name: rupees a month}. The names in LOWERS_TAX also change the tax, and so the take-home pay."""
    yearly = {name: spending.get(name, 0) * MONTHS for name in LOWERS_TAX}
    spent = sum(spending.values())

    def take_home(salary):
        s = savings(salary * MONTHS, tax_year, children=children, **yearly)
        return salary - round(s.after / MONTHS), s
    pay, saved = take_home(monthly)
    low, high = 0, 100                                        # in steps of Rs 100, since the tax can't be turned around by a formula
    while take_home(high)[0] < spent + goal:
        low, high = high, high * 2
    while high - low > 100:
        middle = (low + high) // 200 * 100
        low, high = (low, middle) if take_home(middle)[0] >= spent + goal else (middle, high)
    return Budget(pay, spent, pay - spent, saved, high)


def limits_are_current():
    """False if a newer Ordinance no longer has the limits used above, so that the app can say so."""
    def text(section):
        return re.sub(r"[\[\]\s]+", " ", " ".join(c["text"] for c in retrieval.load_chunks() if c["doc_id"] == "ordinance" and c["section"].startswith(section)))
    return ("thirty per cent of the taxable income" in text("Section 61.") and "twenty per cent of the eligible person" in text("Section 63.")
            and all(x in text("Section 60D.") for x in ("less than one and a half million", "five per cent", "twenty-five per cent", "sixty thousand")))


# ---------- What if the slabs were different? ----------

class SlabError(ValueError):
    """args[0] says what is wrong: start, order or rate."""


def check_slabs(slabs):
    """[(income above, rate %)] in order, or SlabError."""
    if not slabs or slabs[0][0] != 0:
        raise SlabError("start")
    if any(a[0] >= b[0] for a, b in zip(slabs, slabs[1:])):
        raise SlabError("order")
    if any(not 0 <= rate <= 100 for _, rate in slabs):
        raise SlabError("rate")
    return slabs


def tax_with(slabs, yearly, tax_year):
    """The tax for a year with these slabs. The surcharge stays as it is in tax_year."""
    tops = [low for low, _ in slabs[1:]] + [yearly]
    tax = round(sum(max(0, min(yearly, top) - low) * rate for (low, rate), top in zip(slabs, tops)) / 100 + 1e-6)
    return tax + (round(tax * SURCHARGE_PERCENT[tax_year] / 100 + 1e-6) if yearly > SURCHARGE_THRESHOLD else 0)


# ---------- A letter to the employer ----------

def employer_letter(monthly, deducted, tax_year, month):
    """In English. None if the deduction is right. month: the name of the month on the slip."""
    due = calculate_tax(monthly * MONTHS, tax_year).monthly_tax
    kind = verdict(deducted - due)
    if kind == "same":
        return None
    why = cause(monthly, deducted, tax_year)
    guess = {None: "", "none": " No income tax was deducted at all."}.get(why, f" The deduction matches the rates of tax year {why}, so the old rates may still be in use.")
    ask = ("Please check this. If you agree, please correct the deduction from the next salary and adjust the extra amount in the remaining months of the tax year."
           if kind == "more" else
           "Please check this. If you agree, please correct the deduction from the next salary, so that I do not have to pay a large amount at the end of the year.")
    return "\n\n".join([
        "The HR / Payroll Department\n[Name of the company]",
        f"Subject: Income tax deducted from my salary, {month}, tax year {tax_year}",
        "Dear Sir or Madam,",
        f"My salary for {month} was Rs {monthly:,} and Rs {deducted:,} was deducted as income tax. By my calculation, with the rates for salaried individuals in "
        f"tax year {tax_year} and this salary for all twelve months, the deduction should be about Rs {due:,} a month. That is a difference of Rs {abs(deducted - due):,}.{guess}",
        f"{ask} Section 149(1) of the Income Tax Ordinance, 2001 allows an employer to adjust an excess or a shortfall of an earlier deduction.",
        "If a bonus, an earlier month or another payment explains the difference, please tell me how the amount was worked out.",
        "Yours sincerely,\n[Your name]\n[Employee number]\n[Date]"])


# ---------- Why a deduction is wrong ----------

def cause(monthly, deducted, tax_year):
    """'none' = nothing was deducted; a year = the deduction fits that year's rates; None = unknown."""
    if deducted == 0:
        return "none"
    for year in sorted(SLABS, reverse=True):
        if year != tax_year and abs(calculate_tax(monthly * MONTHS, year).monthly_tax - deducted) <= ROUNDING:
            return year
    return None


def verdict(difference):
    return "same" if abs(difference) <= ROUNDING else "more" if difference > 0 else "less"


# ---------- A whole year, July to June ----------

@dataclass
class Month:
    number: int               # 0 = July
    salary: int
    bonus: int
    deducted: int
    due: int
    verdict: str
    cause: object = None


@dataclass
class Year:
    months: list = field(default_factory=list)
    due: int = 0              # for the whole year, or for the year as it looks so far
    deducted: int = 0
    complete: bool = False


def year_check(rows, tax_year):
    """rows: up to 12 (salary, bonus, tax deducted) from July on, or None for a month without a slip.

    Section 149: the tax of a month is the tax on the income estimated for the year, less what was deducted before, spread over
    the months that are left. So a mistake in one month is made good in the months after it, and is not counted again."""
    result, earned, bonuses = Year(), 0, 0
    last = max((i for i, row in enumerate(rows) if row), default=-1)
    for i, row in enumerate(rows[:last + 1]):
        if not row:
            continue
        salary, bonus, deducted = row
        left = MONTHS - i
        estimate = earned + bonuses + bonus + salary * left
        due = max(0, round((calculate_tax(estimate, tax_year).total_tax - result.deducted) / left))
        kind = verdict(deducted - due)
        result.months.append(Month(i, salary, bonus, deducted, due, kind, cause(salary, deducted, tax_year) if kind != "same" else None))
        earned, bonuses, result.deducted = earned + salary, bonuses + bonus, result.deducted + deducted
    if result.months:
        result.complete = last == MONTHS - 1
        result.due = calculate_tax(earned + bonuses + result.months[-1].salary * (MONTHS - 1 - last), tax_year).total_tax
    return result


# ---------- A whole payroll ----------

@dataclass
class Employee:
    name: str
    salary: int
    deducted: int
    due: int
    verdict: str
    cause: object


def audit(people, tax_year):
    """Every employee's deduction against the tax due on 12 equal salaries, the largest differences first."""
    result = []
    for name, salary, deducted in people:
        due = calculate_tax(salary * MONTHS, tax_year).monthly_tax
        kind = verdict(deducted - due)
        result.append(Employee(name, salary, deducted, due, kind, cause(salary, deducted, tax_year) if kind != "same" else None))
    return sorted(result, key=lambda e: -abs(e.deducted - e.due))


def to_csv(header, rows):
    """A CSV that Excel opens correctly. A cell that starts like a formula is stored as text."""
    out = io.StringIO()
    safe = lambda cell: f"'{cell}" if isinstance(cell, str) and cell[:1] in "=+-@\t\r" and cell else cell
    csv.writer(out).writerows([header, *([safe(c) for c in row] for row in rows)])
    return out.getvalue().encode("utf-8-sig")


# ---------- The figures for the yearly return ----------

def return_figures(year, tax_year, other_tax=0, **paid):
    """The figures a salaried person needs for the income tax return, from a whole year of slips (year_check) and what they paid
    towards credits (see savings). Returns {name: rupees}; "balance" is what is left to pay, or a refund if it is negative."""
    salary, bonus = sum(m.salary for m in year.months), sum(m.bonus for m in year.months)
    s = savings(salary + bonus, tax_year, **paid)
    full = calculate_tax(s.taxable, tax_year).total_tax
    return {"salary": salary, "bonus": bonus, "total_income": salary + bonus, "allowances": salary + bonus - s.taxable, "taxable_income": s.taxable,
            "tax": full, "donation_credit": s.donations, "pension_credit": s.pension, "tax_after_credits": s.after,
            "deducted_by_employer": year.deducted, "other_tax": other_tax, "balance": s.after - year.deducted - other_tax}
