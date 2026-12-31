"""Finds the salary and the tax in the text of a slip without the LLM, for local mode: by rules, with the network of slip_model.py. src/file_intake.py does the same with the LLM,
which copes with more layouts. Either way the user checks the figures before they are used."""
import re

from src.tax_calculator import SLABS, UNITS, parse_amount

_UNIT = "|".join(sorted(map(re.escape, UNITS), key=len, reverse=True))
AMOUNT = re.compile(rf"(?i)(?<![\w.,/-])(?:(?:rs|pkr)\.?\s*)?(\d[\d,]*(?:\.\d+)?(?:\s*(?:{_UNIT})(?!\w))?)(?:/-)?(?![\w%/]|-\d|\s*%)")
YEAR = re.compile(r"(?:19|20)\d\d")
NOTHING = re.compile(r"(?i)^\W*(?:rs\.?\s*)?(?:nil|[-–])\W*$")

_NOUN = r"(?:salary|salaries|pay|earnings?|income|amount|remuneration|wages?|emoluments?|package|compensation)"
# the best label first; a slip often shows several of them
SALARY = [re.compile(p, re.I) for p in (
    rf"(?<!non-)(?<!non )\btaxable\s+{_NOUN}",
    rf"\bgross\b(?:\s+(?:monthly|annual|yearly|total))?(?:\s+{_NOUN})?|\btotal\s+(?:monthly\s+|gross\s+)?(?:salary|earnings?|pay|emoluments?|remuneration|allowances?\s+and\s+salary)\b",
    rf"\b(?:monthly|annual|yearly|consolidated|total)\s+(?:salary|package|remuneration|compensation|ctc)\b|\b(?:salary|package|remuneration|ctc|tankh?wah?)\b")]
NOT_SALARY = re.compile(r"(?i)\b(?:basic|net|advance|arrears?|deductions?|loan|exempt)\b|take.?home|salary\s+slip|pay\s*slip")
NET = re.compile(rf"(?i)\bnet\s+{_NOUN}|take.?home|\b(?:salary|amount)\s+(?:credited|transferred|paid)\b")
TAX = re.compile(r"(?i)\b(?:income|withholding|w\.?h\.?)[\s-]*tax\b|\bi\.?\s?tax\b|\bwht\b|\btax\s+(?:deduct\w*|withh?eld|deduction)|\btax\b(?!\s*(?:year|payer|slab|rate|no\b|number|period|certificate|credit))")
NOT_TAX = re.compile(r"(?i)\b(?:sales|professional)\s+tax|before\s+tax|after\s+tax|tax\s+(?:credit|exempt)")
TOTAL_TO_DATE = re.compile(r"(?i)\bytd\b|year\s*to\s*date|cumulative|to\s*date\b")

_MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()
_NAME = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*"
_DATES = [(re.compile(rf"(?i)\b{_NAME}[\s,.'’-]*(20\d\d)\b"), lambda m: (int(m[2]), _MONTHS.index(m[1].lower()) + 1)),
          (re.compile(rf"(?i)\b{_NAME}\s*[-'’]\s*(\d\d)\b"), lambda m: (2000 + int(m[2]), _MONTHS.index(m[1].lower()) + 1)),
          (re.compile(rf"(?i)\b{_NAME}\s+\d{{1,2}},?\s+(20\d\d)\b"), lambda m: (int(m[2]), _MONTHS.index(m[1].lower()) + 1)),
          (re.compile(r"\b(20\d\d)[-/](\d{1,2})\b"), lambda m: (int(m[1]), int(m[2]))),
          (re.compile(r"\b(?:\d{1,2}[-/.])?(\d{1,2})[-/.](20\d\d)\b"), lambda m: (int(m[2]), int(m[1])))]
_OTHER_DATE = re.compile(r"(?i)joining|birth|\bdob\b|print|issue|generated|appoint|valid|expiry")
_PAY_DATE = re.compile(r"(?i)month|period|slip|salary|\bpay\b|year\s+end|\bfor\b")


def find(text, network=None):
    """network: slip_model.read, which copes better with a poor photo; the rules cover sentences and take-home pay.
    {kind, salary, salary_label, salary_period, take_home, tax, tax_label, tax_period, month: (year, month) or None}"""
    lines = [line for line in text.splitlines() if line.strip()]
    kind = ("tax_certificate" if re.search(r"(?i)certificate", text) else
            "salary_slip" if re.search(r"(?i)salary\s+slip|pay\s*-?slip|pay\s*stub|for\s+the\s+month|net\s+(?:pay|salary)", text) else
            "salary_letter" if re.search(r"(?i)\boffer|appointment|letter|increment|pleased", text) else "other")
    usual = {"salary_slip": "monthly", "tax_certificate": "yearly"}.get(kind)
    ytd = _ytd_column(lines)

    seen = network(text) if network else {}
    rule = lambda pattern: _first(lines, pattern, NOT_SALARY, ytd)
    salary = rule(SALARY[0]) or seen.get("taxable") or seen.get("gross") or rule(SALARY[1]) or rule(SALARY[2])
    take_home = None if salary else _first(lines, NET, None, ytd) or seen.get("net")
    salary = salary or take_home
    tax = seen.get("tax") or _first(lines, TAX, NOT_TAX, ytd, zero=True)
    date = _date(lines)
    result = {"kind": kind, "salary": None, "salary_label": "", "salary_period": None, "take_home": bool(take_home),
              "tax": None, "tax_label": "", "tax_period": None, "month": date}
    if salary:
        result |= {"salary": salary[0], "salary_label": salary[1], "salary_period": _period(salary[2]) or usual or (date and "monthly")}
    if tax:
        result |= {"tax": tax[0], "tax_label": tax[1], "tax_period": _period(tax[2]) or usual or result["salary_period"]}
    return result


def _cells(line):
    return [c.strip() for c in line.split("|")]


def _ytd_column(lines):
    """The column with the total of the year so far, counted among the amounts; the month's own figure is in the other one."""
    for line in lines:
        cells = _cells(line)
        if len(cells) > 2 and not AMOUNT.search(line) and any(map(TOTAL_TO_DATE.search, cells)):
            return next(i for i, c in enumerate(cells) if TOTAL_TO_DATE.search(c)) - 1
    return None


def _amount(cell):
    """The first amount in a cell, leaving out years and lone small numbers such as a row number."""
    for m in AMOUNT.finditer(cell):
        if YEAR.fullmatch(m[1]) and "rs" not in m[0].lower() and "pkr" not in m[0].lower():
            continue
        try:
            return parse_amount(m[1]), m
        except ValueError:
            continue
    return None


def _first(lines, wanted, unwanted, ytd, zero=False):
    """(amount, label, line) of the first row with this label."""
    for line in lines:
        cells = _cells(line)
        for i, cell in enumerate(cells):
            m = wanted.search(cell)
            if not m or TOTAL_TO_DATE.search(cell) or (unwanted and unwanted.search(cell[max(0, m.start() - 12):m.end() + 6])):
                continue
            label = re.split(r"[:=]", cell[:60])[0].strip()
            if after := _amount(cell[m.end():]):                       # "Gross salary: Rs 150,000", or a sentence
                if zero or after[0] >= 1000:
                    return after[0], m[0].strip(), line
            if zero and (before := list(AMOUNT.finditer(cell[:m.start()]))) and m.start() - before[-1].end() < 12:
                return parse_amount(before[-1][1]), m[0].strip(), line           # "We deducted Rs 23,000 income tax"
            beside = []
            for other in cells[i + 1:]:
                if NOTHING.match(other):
                    beside.append(0)
                elif (found := _amount(other)) and not re.search(r"[^\W\d_]{3,}", AMOUNT.sub("", other)):
                    beside.append(found[0])
                elif other:
                    break                                               # the next label of a slip with two halves
            if ytd is not None and len(beside) > 1 and ytd < len(beside):
                beside.pop(ytd)
            if beside and (zero or beside[0] >= 1000):
                return beside[0], label, line
    # some files put the figure on the line below its label
    for line, below in zip(lines, lines[1:]):
        if len(line) < 40 and wanted.search(line) and not AMOUNT.search(line) and not (unwanted and unwanted.search(line)) \
                and re.fullmatch(r"(?i)[\s\d,./-]*(?:(?:rs|pkr)\.?\s*)?[\d,./ -]+", below) and (found := _amount(below)) and (zero or found[0] >= 1000):
            return found[0], line.strip(" :"), line
    return None


def _period(line):
    yearly = re.search(r"(?i)\b(?:annual|annum|yearly|per\s+year|a\s+year|for\s+the\s+year|p\.?a\b)|سالانہ|salana", line)
    monthly = re.search(r"(?i)\b(?:monthly|per\s+month|a\s+month|p\.?m\b)|ماہانہ|mahana", line)
    return "yearly" if yearly and not monthly else "monthly" if monthly and not yearly else None


def _date(lines):
    """(year, month) the pay is for; the last month if it is for a whole year."""
    def dates(line):
        found = [read(m) for pattern, read in _DATES for m in pattern.finditer(line)]
        return [d for d in found if 1 <= d[1] <= 12 and 2015 <= d[0] <= max(SLABS) + 5]
    usable = [line for line in lines if not _OTHER_DATE.search(line)]
    for group in ([line for line in usable if _PAY_DATE.search(line)], usable):
        for line in group:
            if found := dates(line):
                return max(found)
    for line in usable:                                                 # "Tax year 2026" on a certificate
        if m := re.search(r"(?i)tax\s+year\s*:?\s*\|?\s*(20\d\d)", line):
            return int(m[1]), 6
    return None
