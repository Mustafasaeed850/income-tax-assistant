"""A folder with all the papers of a year: what each paper is, what is missing, and a PDF to fill in the return from.

No LLM is involved and nothing is sent or saved: photos are read on this computer. The user corrects the table, logs in to Iris and submits.
"""
import hashlib
import html
import io
import re
from dataclasses import dataclass, field

import pymupdf

from src import file_intake, filing, fill, planner, saving, slip_model, tax_return
from src.tax_calculator import SLABS
from src.tools_text import MONTHS, TOOLS_TEXT

FIELDS = {"salary", "tax", "rent", "rent_costs", "business", "business_costs", "other_tax", *planner.LOWERS_TAX, *tax_return.HOUSEHOLD}
MOST = 150                    # files; whoever picks "Documents" by mistake does not wait for an hour
LOWEST_SALARY = 60_000        # a year; less is a number that was read wrongly
# the sections of the Ordinance behind each figure of tax_return.figures
SECTIONS = {"salary": "12", "rent_income": "15, 15A", "business_income": "18, 20", "total_income": "10", "allowances": "60, 60D", "taxable_income": "9", "tax": "4",
            "donation_credit": "61", "pension_credit": "63", "tax_after_credits": "4", "deducted_by_employer": "149, 168", "other_tax": "168", "balance": "137"}
_NOTICE = re.compile(r"(?is)\bnotice\b.{0,80}\b(?:section|u/s)|(?:section|u/s)\s*\d+.{0,40}\bnotice\b")
_PAY = re.compile(r"(?i)salar|\bpay\b|payslip|payroll|wage|employ|tankh|تنخواہ")
_TAX_LINE = re.compile(r"(?i)\b(?:advance|adjustable|with-?holding|income|w\.?\s?h\.?)\s*(?:income\s*)?tax\b")
_NOT_AN_AMOUNT = re.compile(r"(?i)\b(?:section|sec\.?|u/s)\s*\d+\s*[A-Z]{0,2}\b|\b2[0-4]\d\s*[A-Z]{1,2}\b|\d+(?:\.\d+)?\s*%")


@dataclass
class Paper:
    file: str
    kind: str                                       # certificate / slip / bank / paper / notice / copy / unread
    found: dict = field(default_factory=dict)       # {a name in FIELDS: rupees a year}
    unplaced: list = field(default_factory=list)    # [(words, rupees)] the user says what they are
    year: int | None = None
    month: int | None = None
    guessed: bool = False                           # the salary was worked back from take-home pay


@dataclass
class Sorted:
    rows: list                # [(files, a name in FIELDS or None, rupees a year)]
    state: list               # for each paper: used / other_year / same_month / not_needed / notice / copy / unread
    months: set               # with a slip
    whole_year: bool          # there is a salary certificate
    guessed: bool


# ---------- Reading ----------

def tax_on_bill(text):
    """Income tax inside a phone, electricity, bank or car bill. It counts as tax already paid (section 168)."""
    total = 0
    for line in text.split("\n"):
        if (m := _TAX_LINE.search(line)) and not re.search(r"(?i)sales tax|\bgst\b", line[:m.start()]):
            if amounts := fill._amounts(_NOT_AN_AMOUNT.sub(" ", line[m.end():])):
                total += amounts[-1][0]
    return total


def read(name, data):
    if name.lower().endswith(".csv"):
        d = file_intake.read_bank_statement(name, data)
        return Paper(name, "bank", {"salary": d.salary * 12} if d.salary else {}, year=d.tax_year, guessed=True)
    text = file_intake.read_text(name, data)
    if _NOTICE.search(text):
        return Paper(name, "notice")
    if fill._SLIP.search(text) and _PAY.search(text):
        d = file_intake.find_by_rules(name, text)
        yearly = lambda n, period: n if period == "yearly" else n * 12
        if d.salary and yearly(d.salary, d.salary_period) >= LOWEST_SALARY:
            found = {"salary": yearly(d.salary, d.salary_period)}
            if d.tax_deducted is not None:
                found["tax"] = yearly(d.tax_deducted, d.tax_period or d.salary_period)
            return Paper(name, "certificate" if d.salary_period == "yearly" else "slip", found, year=d.tax_year, month=d.month, guessed=d.estimated)
    found, unplaced = fill.read_paper(text, FIELDS - {"salary", "tax"}, "yearly", slip_model.read)
    if paid := tax_on_bill(text):
        if len(found) == 1:                         # the tax is part of the bill, and is not spent twice
            found = {what: max(0, n - paid) for what, n in found.items()}
        unplaced = [(words, n) for words, n in unplaced if n != paid]
        found["other_tax"] = paid
    if not found and len(unplaced) == 1:            # "Zakat paid under the Zakat and Ushr Ordinance": the amount stands far from its word
        about = [what for what in ("zakat", "donations", "pension") if re.search(rf"(?i)(?<!\w)(?:{fill.WORDS[what]})", text)]
        if len(about) == 1:
            found, unplaced = {about[0]: unplaced[0][1]}, []
    return Paper(name, "paper" if found or unplaced else "unread", found, unplaced)


def read_all(files, progress=lambda done: None):
    """files: [(name, bytes)]"""
    papers, seen = [], set()
    for n, (name, data) in enumerate(files):
        progress(n)
        mark = hashlib.sha256(data).digest()
        if mark in seen:
            papers.append(Paper(name, "copy"))
            continue
        seen.add(mark)
        try:
            papers.append(read(name, data))
        except Exception:                           # damaged, locked, or a bank statement without a salary
            papers.append(Paper(name, "unread"))
    return papers


# ---------- Sorting ----------

def best_year(papers):
    """The tax year that most of the salary papers are from, or None."""
    votes = {}
    for p in papers:
        if p.year in SLABS:
            votes[p.year] = votes.get(p.year, 0) + {"certificate": 12, "slip": 1, "bank": 1}[p.kind]
    return max(votes, key=lambda year: (votes[year], year), default=None)


def sort(papers, year):
    """The figures of one tax year. A salary certificate counts before monthly slips, and slips before a bank statement."""
    rows, state, slips, certificates, banks = [], ["used"] * len(papers), {}, [], []
    for n, p in enumerate(papers):
        if p.kind in ("notice", "copy", "unread"):
            state[n] = p.kind
        elif p.year not in (year, None):
            state[n] = "other_year"
        elif p.kind == "certificate":
            if any(papers[m].found == p.found for m in certificates):
                state[n] = "copy"
            else:                                   # two that differ: the job changed during the year
                certificates.append(n)
        elif p.kind == "slip":
            if p.month and p.month in slips:
                state[n] = "copy" if papers[slips[p.month]].found == p.found else "same_month"
            else:
                slips[p.month or -n - 1] = n
        elif p.kind == "bank":
            banks.append(n)
        else:
            rows += [(p.file, what, amount) for what, amount in p.found.items()] + [(p.file, None, amount) for _, amount in p.unplaced]
    pay = [[n] for n in certificates] or [list(slips.values())] * bool(slips) or [[n] for n in banks[:1]]
    for n in (*slips.values(), *banks):
        if [n] not in pay and n not in pay[0]:
            state[n] = "not_needed"
    first = []
    for group in pay:
        files = ", ".join(papers[n].file for n in group)
        for what in ("salary", "tax"):
            if values := [papers[n].found[what] for n in group if what in papers[n].found]:
                first.append((files, what, round(sum(values) / len(values))))
    months = {month for month, n in slips.items() if month > 0} if not certificates else set()
    return Sorted(first + rows, state, months, bool(certificates), any(papers[n].guessed for group in pay for n in group))


def totals(rows):
    a = {}
    for _, what, amount in rows:
        if what:
            a[what] = a.get(what, 0) + amount
    return a


def checklist(s, a):
    """[(name, "have" / "need" / "maybe")]: the papers for a return. "maybe": only if the user paid such a thing."""
    have = lambda name: "have" if a.get(name) else "maybe"
    return [("salary", "have" if s.whole_year or len(s.months) == 12 else "need"), ("balance", "need"), ("other_tax", have("other_tax")),
            *([("rent_costs", have("rent_costs"))] if a.get("rent") else []), *((name, have(name)) for name in planner.LOWERS_TAX)]


def missing_months(s, names):
    """names: from July on, as the tax year runs."""
    return [] if s.whole_year or not s.months else [name for n, name in enumerate(names) if (n + 6) % 12 + 1 not in s.months]


# ---------- The PDF ----------

_CSS = """body {font-family: sans-serif; font-size: 10pt; color: #14241A;} h1 {font-size: 18pt; color: #01602B; margin: 0;} h2 {font-size: 12.5pt; color: #01602B; margin: 14pt 0 4pt 0;}
p {margin: 3pt 0;} table {width: 100%;} td {padding: 3pt 5pt; border-bottom: 0.5pt solid #C9DCD0;} .head {background-color: #EEF6F0; font-weight: bold;}
.big {font-size: 13pt; font-weight: bold;} .small {font-size: 8.5pt; color: #4A5D51;}"""


def pdf(language, year, rows, children, s):
    """The figures, the paper behind each one, what is missing, and the steps on Iris. It holds no name, CNIC or password."""
    t, place = TOOLS_TEXT[language], ("english", "roman_urdu", "urdu").index(language) + 1
    words, a = t["folder"], totals(rows)
    r, right = tax_return.figures(year, a, children), language == "urdu"
    safe = lambda text: re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", html.escape(str(text)))
    side = ' dir="rtl"' if right else ""
    para = lambda text, kind="": f'<p class="{kind}"{side}>{safe(text)}</p>'
    title = lambda text: f"<h2{side}>{safe(text)}</h2>"

    def table(head, lines):
        at = lambda text: side if re.search("[\u0600-\u06ff]", text) else ' style="text-align: right"' * right         # "slip (1).pdf" is not turned around
        cells = lambda line, kind="": "<tr>" + "".join(f'<td class="{kind}"{at(c)}>{safe(c)}</td>' for c in (reversed(line) if right else line)) + "</tr>"
        return "<table>" + cells(head, "head") + "".join(map(cells, lines)) + "</table>"
    label = {**t["return"]["income"], **{name: t[name] for name in planner.LOWERS_TAX}, **t["spending"]}
    label = {name: re.sub(r"\s*\((?:Rs|روپے)\)", "", text) for name, text in label.items()}
    balance = r.figures["balance"]
    parts = [f"<h1{side}>{safe(words['pdf_title'].format(year=year))}</h1>", para(words["pdf_note"], "small"),
             para(f"{t['refund'] if balance < 0 else t['figures']['balance']}: Rs {abs(balance):,}", "big"),
             title(words["pdf_figures"]),
             table([*t["figure"], words["pdf_section"]], [(t["refund"] if name == "balance" and value < 0 else t["figures"][name], f"{abs(value):,}", "170" if name == "balance" and value < 0 else SECTIONS[name])
                                                         for name, value in r.figures.items() if value or name in ("salary", "tax", "deducted_by_employer", "balance")]),
             title(words["pdf_sources"]), table([words["columns"][1], words["columns"][2], words["columns"][0]], [(label[what], f"{amount:,}", files or words["typed"]) for files, what, amount in rows if what])]
    if s.guessed:
        parts.append(para(words["guessed"], "small"))
    if r.spent:
        spent = {**t["spending"], **t["lowers_tax_items"]}
        parts += [title(t["return"]["wealth_heading"]), table(t["figure"], [(spent[name], f"{value:,}") for name, value in r.spent.items()] + [(t["return"]["spent_total"], f"{sum(r.spent.values()):,}")])]
    parts += [para(t["return"]["grew" if r.saved >= 0 else "overspent"].format(n=abs(r.saved))),
              title(words["missing"]), *(para(line) for line in checklist_lines(language, s, a))]
    ways = saving.answer(language, year, a, children)
    parts += [title(t["papers"]["heading"]), *(para(line.replace("- ", "• ", 1) if line.startswith("- ") else line) for line in ways["answer"].split("\n") if line.strip()),
              *(para(f"[{p['number']}] {p['section'].split(' > ')[-1]}", "small") for p in ways["sources"])]
    steps = [step for name, step in filing.STEPS.items() if name not in ("papers", "figures")]
    parts += [title(words["pdf_steps"]), para(filing.IRIS), *(para(f"☐ **{n}. {step[place][0]}** – {step[place][1]}") for n, step in enumerate(steps, 1)), para(t["file"]["note"], "small")]
    return _write("<body>" + "".join(parts) + "</body>")


def checklist_lines(language, s, a):
    words = TOOLS_TEXT[language]["folder"]
    lines = []
    for name, state in checklist(s, a):
        what, hint = words["papers"][name]
        if name == "salary" and state == "need" and (gone := missing_months(s, MONTHS[language])):
            hint = words["months"].format(n=len(s.months), months=", ".join(gone))
        lines.append(f"{ {'have': '✓', 'need': '✗', 'maybe': '○'}[state]} **{what}**" + ("" if state == "have" else f" – {hint}"))
    return lines


def _write(body):
    story, out, page = pymupdf.Story(body, user_css=_CSS), io.BytesIO(), pymupdf.paper_rect("a4")
    writer, more = pymupdf.DocumentWriter(out), 1
    while more:
        device = writer.begin_page(page)
        more, _ = story.place(page + (45, 45, -45, -45))
        story.draw(device)
        writer.end_page()
    writer.close()
    with pymupdf.open(stream=out.getvalue(), filetype="pdf") as doc:
        doc.subset_fonts()
        return doc.tobytes(garbage=3, deflate=True)
