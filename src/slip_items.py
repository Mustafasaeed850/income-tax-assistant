"""Every line of a salary slip: which allowance or deduction it is, and what the law makes of it. No LLM is involved, and nothing leaves this computer.

The allowances and their law are in src/pay_items.py. A line that is not recognised is named as such, never guessed.
"""
import re
from dataclasses import dataclass

from src import fill, pay_items

# deductions: name -> how slips write it. The first match counts.
TAKEN = {
    "income_tax": r"income\s*tax|with\w*\.?\s*tax|tax\s*withh\w*|\bw\.?h\.?t\b|tax\s*ded\w*|\bi\.?t\.?\s*ded\w*|^\W*tax\W*$|انکم ٹیکس|ٹیکس",
    "zakat": r"zakat|زکو",
    "donation": r"donation|charity|عطی",
    "pension_paid": r"voluntary\s*pension|\bvps\b|والنٹری پنشن",
    "own_fund": r"provident|\bg?pf\b|\bcpf\b|gp\s*fund|پراویڈنٹ|جی پی فنڈ",
    "unpaid": r"absen\w*|\blate(?:\b|\s*ded)|unpaid|without\s*pay|\blwp\b|غیر حاضر",
    "other": r"\beobi\b|loan|advance|insurance|takaful|welfare|benevolent|union|security\s*deposit|recover\w*|canteen|\bfine\b|social\s*security|\bpessi\b|\bsessi\b|قرض|ایڈوانس|انشورنس",
}
LAW = {"income_tax": "withheld", "zakat": "zakat", "donation": "donations", "pension_paid": "pension", "own_fund": "no_help", "other": "no_help", "unpaid": None}      # names in saving.LAW
# slips are shorter than questions: "Rent Portion", "Utilities", "Mobile Allow."
SHORT = {"basic": r"\bbasic\b|بنیادی", "house_rent": r"\brent\b|کرایہ", "utilities": r"utilit|electric|یوٹیلٹی", "conveyance": r"fuel|petrol|transport|travel|convey",
         "entertainment": r"\b(?:mobile|phone|internet|meal|food|lunch)\b", "education": r"education|school", "cost_of_living": r"\bcola\b|relief", "bonus": r"bonus|eid", "arrears": r"arrear"}
NOT_ON_A_SLIP = ("shares", "teachers", "newspaper")         # "Govt Share" and "Teaching allowance" are something else
_NOT_A_LINE = re.compile(r"(?i)\bgross|less\s+deductions|^\W*deductions\W*$|tax\s*year|\b(?:net|total|sum|taxable|balance|cnic|nic|ntn|account|a/c|bank|iban|period|month|date|days|hours|page|slip|sheet|certificate|year|phone\s*(?:no|number)|employee\s*(?:no|id|code))\b|\bکل\b|خالص")
_EMPLOYER = re.compile(r"(?i)employer|company")
_RUPEES = re.compile(r"(?:(?<=[a-z])Rs|(?<![A-Za-z])(?i:rs)|(?i:pkr))\.?\s*(?=\d)")          # "AllowanceRs. 232,900", "Rs30,573"


@dataclass(frozen=True)
class Line:
    label: str                # as on the slip
    amount: int
    item: object = None       # of pay_items
    taken: str = None         # a key of TAKEN


def _labelled(part):
    """[(words, rupees)]: an amount belongs to the words before it. The second column of a slip, the year so far, has no words of its own."""
    found, end, amounts = [], 0, fill._amounts(part)
    if len(amounts) == 1 and not re.search(r"[|:]", part):                                # "We deducted Rs 23,000 income tax"
        n, m = amounts[0]
        words = re.sub(r"(?i)\b(?:rs|pkr|rupees)\b|روپے", " ", part[:m.start()] + " " + part[m.end():])
        return [(" ".join(words.split()).strip(" /-–.,")[:60], n)] if re.search(r"[^\W\d_]{2}", words) else []
    for n, m in amounts:
        words, end = part[end:m.start()], m.end()
        words = re.sub(r"(?i)[|:/\-–.\s]*(?:\b(?:rs|pkr)\b\.?)?[|:/\-–.\s]*$", "", words).strip(" |:-–/.,")
        if named := [cell.strip() for cell in words.split("|") if re.search(r"[^\W\d_]{2}", cell)]:
            found.append((named[-1][:60], n))
    return found


def read(text):
    """(lines that are recognised, lines that are not), in the order of the slip."""
    known, unknown = [], []
    text = re.sub(r"\([^)\n]*\d[^)\n]*\)", " ", _RUPEES.sub(" Rs ", text))                         # "Income Tax (Sec 149)"
    for row in fill._clean(text).split("\n"):
        for part in ([row] if re.search(r"[|:]", row) else fill._SPLIT.split(row)):
            for label, n in _labelled(part):
                if _NOT_A_LINE.search(label):
                    continue
                taken = next((name for name, words in TAKEN.items() if re.search(rf"(?i){words}", label)), None)
                if taken == "own_fund" and _EMPLOYER.search(label):
                    taken = None
                item = None if taken else _item(label)
                if taken or item:
                    known.append(Line(label, n, item, taken))
                elif len(label.split()) <= 5 and "?" not in label:                        # longer ones are sentences of an email
                    unknown.append(Line(label, n))
    return known, unknown


def _item(label):
    items = {i.name: i for group in pay_items.ITEMS.values() for i in group if i.name in pay_items.found() and i.name not in NOT_ON_A_SLIP}
    short = next((items[name] for name, words in SHORT.items() if name in items and re.search(rf"(?i){words}", label)), None)
    return next((i for i in pay_items.named(label) if i.name in items and i.name != "basic"), None) or short


def medical(lines):
    """(tax-free, taxed) of the medical allowance, or None if the slip does not show both it and the basic salary."""
    paid = {name: sum(line.amount for line in lines if line.item and line.item.name == name) for name in ("medical", "basic")}
    if not all(paid.values()):
        return None
    free = min(paid["medical"], paid["basic"] // 10)
    return free, paid["medical"] - free
