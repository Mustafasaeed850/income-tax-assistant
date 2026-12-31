"""The figures for the yearly return: salary, rent, business income, what lowers the tax, and the household expenses for the wealth
statement. No LLM is involved.

Sources in the Income Tax Ordinance 2001: section 12(4) (no expense is taken off a salary), 15A (what is taken off rent), 20 (business
expenses), 56 (a loss is not set off against a salary), 60, 60D, 61, 63, 116 (wealth statement). The tax itself is in src/traps.py.
"""
from dataclasses import dataclass, replace

from src import traps
from src.planner import LOWERS_TAX

REPAIRS = 5                   # section 15A(1)(a): one-fifth of the rent, whatever was really spent
HOUSEHOLD = ("home", "food", "bills", "transport", "health", "family")


@dataclass
class Return:
    figures: dict             # {name: rupees}; "balance" is what is left to pay, or a refund if it is negative
    salary_table: bool        # False: rent or business income is so large that the higher rates apply
    spent: dict               # for the wealth statement
    saved: int                # by how much the wealth should have grown in the year


def _others(a):
    """What is left of the rent and of the business income after their costs."""
    get = lambda name: a.get(name, 0)
    return max(0, get("rent") - get("rent") // REPAIRS - get("rent_costs")), max(0, get("business") - get("business_costs"))


def facts(tax_year, a, children=0):
    return traps.Facts(tax_year, a.get("salary", 0), sum(_others(a)), children=children, **{name: a.get(name, 0) for name in LOWERS_TAX})


def figures(tax_year, a, children=0):
    """a: {name: rupees for the year}. Every name may be missing: salary (with the bonus), tax (deducted by the employer), rent (received),
    rent_costs, business (sales or fees), business_costs, other_tax, the names in LOWERS_TAX and in HOUSEHOLD."""
    get = lambda name: a.get(name, 0)
    (rent, business), f = _others(a), facts(tax_year, a, children)
    due = traps.tax(f)
    credit = {name: traps.tax(replace(f, **{name: 0})).total - due.total for name in ("donations", "pension")}
    total = f.salary + f.other
    spent = {name: get(name) for name in (*HOUSEHOLD, "tuition", "zakat", "donations") if get(name)}
    return Return({"salary": f.salary, "rent_income": rent, "business_income": business, "total_income": total, "allowances": total - due.taxable,
                   "taxable_income": due.taxable, "tax": due.total + sum(credit.values()), "donation_credit": credit["donations"], "pension_credit": credit["pension"],
                   "tax_after_credits": due.total, "deducted_by_employer": get("tax"), "other_tax": get("other_tax"), "balance": due.total - get("tax") - get("other_tax")},
                  due.salary_table, spent,
                  f.salary + get("rent") - get("rent_costs") + get("business") - get("business_costs") - get("tax") - get("other_tax") - sum(spent.values()))
