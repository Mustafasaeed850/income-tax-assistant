"""Reads a notice from FBR: which section it is under, the last day to reply, what the law says about it, and a draft reply.

A notice has the taxpayer's name, CNIC and NTN on it, so no LLM is involved and nothing leaves this computer.
"""
import re
from dataclasses import dataclass
from datetime import date, timedelta

from src import retrieval

# section: (name in tools_text.py, words in the law that the notice rests on)
KINDS = {
    "114": ("return", "within thirty days from the date of service of such notice"),
    "116": ("wealth", "by notice in writing, require any person"),
    "120": ("incomplete", "the return furnished shall be treated as an invalid return"),
    "122": ("amend", "opportunity of being heard"),
    "111": ("unexplained", "offers no explanation"),
    "176": ("information", "by notice in writing, require any person"),
    "177": ("audit", "may call for any record or documents"),
    "137": ("demand", "days from the date of service of the notice"),
    "138": ("recovery", "requiring him to pay the said amount within such time"),
}
SAME = {"214C": "177", "214D": "177"}                       # selection for audit
DAYS = {"114": 30, "137": 30}                               # the time the section itself gives, from the day the notice is served
SECTION = re.compile(r"(?i)(?:\bsections?|\bsec\.?|\bu/s\.?|دفعہ)\s*(\d{2,3}[A-Z]{0,2})\b((?:\s?\(\s?\w{1,3}\s?\))*)")

_MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()
_M = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?"
_DATE = re.compile(rf"(?i)\b(?:(\d{{1,2}})\s?[-/.]\s?(\d{{1,2}})\s?[-/.]\s?(20\d\d)|(\d{{1,2}})(?:st|nd|rd|th)?[\s,-]+(?:of\s+)?{_M}[\s,-]*(20\d\d)|{_M}\s+(\d{{1,2}})(?:st|nd|rd|th)?,?\s+(20\d\d))")
_BY = re.compile(r"(?i)\b(?:by|on\s+or\s+before|not\s+later\s+than|latest\s+by|due\s+date|till|until|before|fixed\s+for|hearing\s+on)\b[^.\n]{0,40}$")
_WITHIN = re.compile(r"(?i)\bwithin\s+(?:a\s+period\s+of\s+)?(?:\w+\s*\(\s*)?(\d{1,3}|seven|ten|fifteen|twenty|thirty)\)?\s*\)?\s*days")
_NUMBER = {"seven": 7, "ten": 10, "fifteen": 15, "twenty": 20, "thirty": 30}


@dataclass
class Notice:
    section: str | None = None            # "114", one of KINDS
    cited: str = ""                       # as printed: "114(4)"
    others: tuple = ()                    # other sections of KINDS that it mentions
    dated: date | None = None
    deadline: date | None = None
    from_law: bool = False                # the notice gives no date, so the deadline is the one in the section
    tax_year: int | None = None
    reference: str = ""
    amount: int | None = None


def _dates(text):
    """[(date, where it starts)]"""
    found = []
    for m in _DATE.finditer(text):
        if m[1]:
            day, month, year = int(m[1]), int(m[2]), int(m[3])
        elif m[4]:
            day, month, year = int(m[4]), _MONTHS.index(m[5].lower()) + 1, int(m[6])
        else:
            day, month, year = int(m[8]), _MONTHS.index(m[7].lower()) + 1, int(m[9])
        try:
            found.append((date(year, month, day), m.start()))
        except ValueError:
            continue
    return found


def read(text):
    text = re.sub(r"[ \t|]+", " ", text)
    cited = [(SAME.get(m[1].upper(), m[1].upper()), re.sub(r"\s", "", m[1].upper() + m[2])) for m in SECTION.finditer(text)]
    known = [(s, c) for s, c in cited if s in KINDS]
    n = Notice()
    if known:
        (n.section, n.cited), n.others = known[0], tuple(dict.fromkeys(s for s, _ in known if s != known[0][0]))
    dates = _dates(text)
    by = [d for d, at in dates if _BY.search(text[max(0, at - 60):at])]
    other = [d for d, _ in dates if d not in by]
    n.dated = next((d for d, at in dates if d in other and re.search(r"(?i)\bdated?\b[\s:.-]*$", text[max(0, at - 15):at])), other[0] if other else None)
    if by:
        n.deadline = max(by)
    elif n.dated and (m := _WITHIN.search(text)):
        n.deadline = n.dated + timedelta(int(_NUMBER.get(m[1].lower(), m[1])))
    elif n.dated and n.section in DAYS:
        n.deadline, n.from_law = n.dated + timedelta(DAYS[n.section]), True
    if m := re.search(r"(?i)tax\s*year\s*:?\s*(20\d\d)", text):
        n.tax_year = int(m[1])
    if m := re.search(r"(?i)\b(?:bar\s?code|reference|ref|notice|document)\.?\s*(?:no|number|#)?\.?\s*[:#]\s*([\w/-]*\d[\w/-]{3,})", text):
        n.reference = m[1]
    if n.section in ("137", "138") and (m := re.search(r"(?i)\b(?:rs|pkr)\.?\s*(\d[\d,]{3,})", text)):
        n.amount = int(m[1].replace(",", ""))
    return n


def law(section):
    """The passage of the Ordinance that this kind of notice rests on, with the words to highlight, or None if the law no longer has them."""
    pattern = re.compile(r"[\W_]+".join(map(re.escape, re.findall(r"\w+", KINDS[section][1]))))
    for c in retrieval.load_chunks():
        if c["doc_id"] == "ordinance" and c["section"].startswith(f"Section {section}.") and (m := pattern.search(c["text"])):
            return {**c, "key_line": m[0]}
    return None


# ---------- The draft reply, in English because FBR's officers write in it ----------

DONE = {
    "return": "I have now furnished my return of income{year} through Iris on [date]. A copy is attached.",
    "wealth": "I have now furnished the wealth statement through Iris on [date]. A copy is attached.",
    "incomplete": "I have now provided the missing information in Iris on [date]. A copy of the completed return is attached.",
    "amend": "My answer to each point in the notice is given below, and the documents that support it are attached.",
    "unexplained": "The source of each amount in the notice is given below, and the documents that show it are attached.",
    "information": "The information and documents you asked for are attached.",
    "audit": "The records you asked for are attached.",
    "demand": "I have paid the amount in the notice{amount} on [date]. The payment receipt (CPR) is attached.",
    "recovery": "I have paid the amount in the notice{amount} on [date]. The payment receipt (CPR) is attached.",
}
DISAGREE = {
    "return": "In my opinion I was not required to furnish a return of income{year}, for the reason below. The documents that show this are attached.",
    "demand": "I do not agree with the amount in the notice{amount}, for the reason below. [I have filed an appeal on [date]. A copy is attached.]",
}
STANCES = ("done", "disagree", "time")


def reply(n, stance, reason=""):
    """A letter with [brackets] where only the taxpayer knows what to write. It states nothing the taxpayer has not chosen."""
    kind = KINDS[n.section][0]
    parts = {"year": f" for tax year {n.tax_year}" if n.tax_year else "", "amount": f" (Rs {n.amount:,})" if n.amount else ""}
    if stance == "done":
        body = DONE[kind].format(**parts)
    elif stance == "disagree":
        body = DISAGREE.get(kind, "I do not agree with the notice, for the reason below. The documents that show this are attached. "
                                  "Please give me an opportunity of being heard before any order is made.").format(**parts)
    else:
        body = "I need more time to reply, for the reason below. Please extend the date for my reply to [date]."
    return "\n\n".join([
        "The Commissioner Inland Revenue\n[Unit, zone and city, as printed on the notice]",
        f"Subject: Reply to the notice under section {n.cited or n.section} of the Income Tax Ordinance, 2001" + (f", tax year {n.tax_year}" if n.tax_year else ""),
        "Respected Sir or Madam,",
        "I refer to the notice" + (f" no. {n.reference}" if n.reference else "") + (f" dated {n.dated.day} {n.dated:%B %Y}" if n.dated else "") + ". " + body,
        reason.strip() or "[Your reason, or your answer to each point]",
        "Please confirm that you have received this reply.",
        "Yours faithfully,\n[Your name]\n[Your CNIC or NTN]\n[Your phone number and address]\n[Date]"])
