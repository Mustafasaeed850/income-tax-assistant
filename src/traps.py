"""Finds traps in the tax law: places where one more rupee of income costs far more than a rupee of tax. No LLM is involved.

The rules are code, taken from the Income Tax Ordinance 2001: section 4AB (surcharge), 60 (Zakat), 60D (school fees), 61 (donations),
63 (pension fund), and the First Schedule, Part I, Division I (the two tables of rates, and the 75% rule that chooses between them).

The finder is not told where the traps are. It only sees amounts going in and tax coming out, and looks for jumps. So it also finds
the traps of a new law, once its rates are in use (src/updates.py).
"""
from dataclasses import dataclass, replace

from src import planner, retrieval
from src.tax_calculator import OTHER_SLABS, SLABS, SURCHARGE_PERCENT, SURCHARGE_THRESHOLD, _percent

SALARY_SHARE = 75             # %: the salary table is for people whose salary is more than this part of their taxable income
STEEPEST = 0.6                # tax on the next rupee is below this everywhere, except at a jump
SMALLEST = 10                 # rupees; anything less comes from rounding to whole rupees
POINTS = 20_000               # places looked at in one search
SCAN_TO = 20_000_000


@dataclass(frozen=True)
class Facts:
    """One person's year, in rupees."""
    tax_year: int
    salary: int               # with the bonus
    other: int = 0            # rent or business income that is taxed together with the salary
    zakat: int = 0
    tuition: int = 0
    children: int = 0
    pension: int = 0
    donations: int = 0
    house_loan: int = 0       # interest on the loan for one's own small house or flat, section 63A


@dataclass(frozen=True)
class Tax:
    total: int
    taxable: int
    salary_table: bool
    surcharge: int
    allowance: int            # for school fees


def slab(year, taxable, salary_table):
    """(where the slab starts, the tax up to there, the rate on the rest in %)"""
    return [s for s in (SLABS if salary_table else OTHER_SLABS)[year] if taxable > s[0] or s[0] == 0][-1]


def tax(f):
    income = max(0, f.salary + f.other - f.zakat)
    allowance = min(f.tuition * 5 // 100, income * 25 // 100, 60_000 * f.children) if income < planner.TUITION_INCOME_LIMIT else 0
    taxable = income - allowance
    salary_table = f.salary * 100 > SALARY_SHARE * taxable or not f.other
    low, fixed, rate = slab(f.tax_year, taxable, salary_table)
    due = fixed + _percent(taxable - low, rate)
    surcharge = _percent(due, SURCHARGE_PERCENT[f.tax_year]) if taxable > SURCHARGE_THRESHOLD else 0
    credits = sum(round(due * min(paid, taxable * limit // 100) / taxable) for paid, limit in
                  ((f.donations, planner.DONATION_LIMIT), (f.pension, planner.PENSION_LIMIT), (f.house_loan, planner.HOUSE_LOAN_LIMIT))) if taxable else 0
    return Tax(due + surcharge - credits, taxable, salary_table, surcharge, allowance)


def in_hand(f):
    return f.salary + f.other - f.zakat - tax(f).total


# ---------- The search ----------

def jumps(amount, low, high):
    """[(x, change)] where amount(x + 1) - amount(x) is a jump, with low <= x < high. amount is any function of whole rupees."""
    found = []

    def look(a, at_a, b, at_b):
        if abs(at_b - at_a) <= (b - a) * STEEPEST:
            return
        if b - a == 1:
            if abs(at_b - at_a) > SMALLEST:
                found.append((a, at_b - at_a))
            return
        middle = (a + b) // 2
        at_middle = amount(middle)
        look(a, at_a, middle, at_middle)
        look(middle, at_middle, b, at_b)
    step = max(1000, (high - low) // POINTS)
    a, at_a = low, amount(low)
    while a < high:
        b = min(a + step, high)
        at_b = amount(b)
        look(a, at_a, b, at_b)
        a, at_a = b, at_b
    return found


@dataclass(frozen=True)
class Trap:
    what: str                 # the amount that grows: "salary" or "other"
    last: int                 # the last rupee before the trap
    loss: int                 # what the next rupee costs
    until: int                # from here on you have as much as at `last` again
    rule: str                 # "share", "surcharge", "tuition" or "rates"


def _rule(before, after):
    """Which rule made the jump: the one that applies on one side only."""
    return ("share" if before.salary_table != after.salary_table else "surcharge" if bool(before.surcharge) != bool(after.surcharge)
            else "tuition" if bool(before.allowance) != bool(after.allowance) else "rates")


def _first(true_from, low):
    """The smallest amount above low where true_from(amount) holds."""
    width = 1
    while not true_from(low + width):
        width *= 2
    below, above = low + width // 2, low + width
    while above - below > 1:
        middle = (below + above) // 2
        below, above = (below, middle) if true_from(middle) else (middle, above)
    return above


def traps(f, what):
    """Every trap on the way up, when only `what` grows."""
    at = lambda x: replace(f, **{what: x})
    high = max(SCAN_TO, 2 * f.salary)
    found = []
    for x, change in jumps(lambda x: tax(at(x)).total, 0, high):
        if change > 0:
            kept = in_hand(at(x))
            found.append(Trap(what, x, kept - in_hand(at(x + 1)), _first(lambda y: in_hand(at(y)) >= kept, x), _rule(tax(at(x)), tax(at(x + 1)))))
    return found


# ---------- The legal ways out ----------

@dataclass(frozen=True)
class Way:
    how: str                  # "zakat", "raise" or "later" (a bonus paid in the next tax year)
    amount: int
    gain: int                 # what you have more this year, after paying the amount


def ways_out(f, bonus=0):
    """Small changes after which you have more than now, the best first."""
    now, found = in_hand(f), []
    due = tax(f).total
    for z, change in jumps(lambda z: tax(replace(f, zakat=f.zakat + z)).total, 0, min(due, f.salary)):
        found.append(Way("zakat", z + 1, in_hand(replace(f, zakat=f.zakat + z + 1)) - now))
    for x, change in jumps(lambda x: tax(replace(f, salary=x)).total, f.salary, f.salary + due):
        if change < 0:
            found.append(Way("raise", x + 1 - f.salary, in_hand(replace(f, salary=x + 1)) - now))
    for x, change in jumps(lambda x: tax(replace(f, salary=x)).total, f.salary - bonus, f.salary):
        if change > 0:
            found.append(Way("later", f.salary - x, in_hand(replace(f, salary=x)) - now))
    best = {}
    for way in sorted(found, key=lambda w: (-w.gain, w.amount)):
        if way.gain > 0:
            best.setdefault(way.how, way)
    return list(best.values())


# ---------- One person ----------

@dataclass(frozen=True)
class Report:
    facts: Facts
    tax: Tax
    in_hand: int
    inside: tuple             # traps this person is in now, the costliest first
    ahead: tuple              # the next trap for each amount that could grow
    ways: tuple
    pension_limit: int
    donation_limit: int
    lowest: tuple             # the tax with a pension fund used up to its limit, and with donations up to theirs as well


def report(f, bonus=0):
    result, found = tax(f), {what: traps(f, what) for what in ("salary", "other")}
    inside = [t for what, ts in found.items() for t in ts if t.last < getattr(f, what) < t.until]
    ahead = [min((t for t in ts if t.last >= getattr(f, what)), key=lambda t: t.last, default=None) for what, ts in found.items()]
    limits = {name: result.taxable * limit // 100 for name, limit in (("pension", planner.PENSION_LIMIT), ("donations", planner.DONATION_LIMIT))}
    return Report(f, result, in_hand(f), tuple(sorted(inside, key=lambda t: -t.loss)), tuple(filter(None, ahead)), tuple(ways_out(f, bonus) if inside else ()),
                  limits["pension"], limits["donations"], (tax(replace(f, pension=limits["pension"])).total, tax(replace(f, **limits)).total))


# ---------- The words of the law ----------

LAW = {"share": ("First Schedule – Part I, Division I", "exceeds seventy-five per cent of his taxable income"),
       "surcharge": ("Section 4AB.", "where the taxable income exceeds rupees ten million"),
       "tuition": ("Section 60D.", "provided that the taxable income of the individual is less than one [and a half]million rupees"),
       "zakat": ("Section 60.", "A person shall be entitled to a deductible allowance for the amount of any Zakat paid"),
       "later": ("Section 12.", "Any salary received by an employee in a tax year"),
       "repairs": ("Section 15A.", "an allowance equal to one-fifth of the rent chargeable to tax"),
       "pension": ("Section 63.", "shall be entitled to a tax credit for a tax year in respect of any contribution or premium paid"),
       "donations": ("Section 61.", "A person shall be entitled to a tax credit in respect of any sum paid")}
LAW["raise"] = LAW["share"]                    # a higher salary helps through the 75% rule


def law(rule):
    """The passage a rule rests on, with the words to highlight, or None if the law no longer has them."""
    if rule not in LAW:
        return None
    section, words = LAW[rule]
    return next(({**c, "key_line": words} for c in retrieval.load_chunks() if c["doc_id"] == "ordinance" and c["section"].startswith(section) and words in c["text"]), None)
