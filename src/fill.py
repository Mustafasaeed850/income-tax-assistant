"""Fills a form from a sentence ("rent 60 hazar, food 45,000"), a voice note, or photos of bills, receipts, lists and slips.

No LLM is involved: photos are read on this computer. The figures only fill in the form; the user checks them and presses Calculate.
"""
import re

from src import memory
from src.local_mode import _AMOUNT, _PERIODS, _WORD, _WORDS, _YEAR
from src.slip_rules import find as read_slip
from src.tax_calculator import UNITS, parse_amount

WORDS = {
    "house_loan": r"(?:home|house|housing|flat|ghar\w*|makaan)\s+(?:k[aei]\s+)?(?:loan|qarz\w*)(?:\s+(?:k[aei]\s+)?(?:interest|sood|mark-?up))?|گھر\s+کے\s+قرض\w*(?:\s+کا\s+سود)?",
    "medical": r"medical\s+allowance|میڈیکل\s+الاؤنس",
    "basic": r"basic(?:\s+(?:salary|pay))?|بنیادی\s+تنخواہ",
    "rent": r"rent(?:al)?\s+(?:income|received|from)|(?:rent|kiray\w*)\s+(?:ki\s+(?:income|aamdani)|mil\w*|a+y[ae]|a+t[ai]|wasool)\b|کرای\w*\s+(?:کی\s+آمدن\w*|ملا|ملتا|آیا|آتا)",
    "business_costs": r"(?:business|shop|office|karobar\w*|dukaan)\s+(?:k[aei]\s+)?(?:expens\w*|costs?|kharch\w*)|کاروبار\w*\s+(?:کا\s+|کے\s+)?خرچ\w*",
    "business": r"business|karobar\w*|freelanc\w*|consultan\w*|dukaan|کاروبار\w*|فری\s?لانس\w*|دکان",
    "tuition": r"tuition|school|college|university|academy|fees?\b|سکول|اسکول|فیس|ٹیوشن",
    "zakat": r"zakat|zakaat|زکو[ٰۃةات]+",
    "donations": r"donat\w*|charity|sadqa\w*|khairat|atiy\w*|عطی\w*|صدق\w*|خیرات",
    "pension": r"pension|vps\b|پنشن",
    "goal": r"sav(?:e|ing|ings)\b|bachat|bacha\w*\s+(?:hai|chah)\w*|goal|target|بچت|بچان\w*",
    "bonus": r"bonus|بونس",
    "home": r"rent|kiray\w*|kiraa?\b|house|home loan|maintenance|makaan|کرای\w*|مکان",
    "food": r"food|grocer\w*|rashan|ration|kirana|khan[ae]\b|super\s?market|supermart|mart\b|restaurant|cafe|bakery|milk|doodh|sabzi|meat|chicken|راشن|کھان\w*|سودا|دودھ|سبزی",
    "bills": r"electric\w*|bijli|sui\b|s[ns]gpl|ssgc|gas\b|water|internet|wifi|broadband|phone|mobile|ptcl|lesco|k-?electric|iesco|mepco|fesco|gepco|pesco|hesco|\bbills?\b|بجلی|گیس|پانی|انٹرنیٹ|فون|موبائل|بل\b",
    "transport": r"petrol|fuel|diesel|cng|transport|uber|careem|indrive|yango|bus\b|taxi|rickshaw|commut\w*|safar|travel|پیٹرول|پٹرول|سفر|کرایہ گاڑی|ٹرانسپورٹ",
    "health": r"medic\w*|pharmacy|doctor|hospital|clinic|lab(?:oratory)?\b|dawa\w*|دوا\w*|ڈاکٹر|ہسپتال",
    "family": r"family|parents|clothes|clothing|kapr\w*|shopping|gift|entertainment|other|misc\w*|gharwal\w*|والدین|گھر والوں|کپڑ\w*|دیگر",
    "other_tax": r"other tax|withh\w*|advance tax|bank tax|دوسرا ٹیکس",
    "tax": r"tax\w*|deduct\w*|kat[ai]\w*|kaat\w*|ٹیکس|کٹ\w*",
    "salary": r"salary|salaries|income|pay\b|tankh\w*|tankhuwah|earn\w*|aamdani|تنخواہ|آمدن\w*",
}
ONLY_SOMETIMES = ("house_loan", "medical", "basic")        # a form without these fields has a place for their words elsewhere, such as "home"
TENS = {"ten": 10, "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90, "fifteen": 15, "twelve": 12,
        "das": 10, "pandrah": 15, "bees": 20, "pachees": 25, "tees": 30, "paintees": 35, "chalees": 40, "paintalees": 45, "pachaas": 50, "pachas": 50, "saath": 60, "sattar": 70, "assi": 80, "nabbay": 90,
        "دس": 10, "پندرہ": 15, "بیس": 20, "پچیس": 25, "تیس": 30, "پینتیس": 35, "چالیس": 40, "پینتالیس": 45, "پچاس": 50, "ساٹھ": 60, "ستر": 70, "اسی": 80, "نوے": 90}
ONES = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9}
_unit = "|".join(sorted(map(re.escape, UNITS), key=len, reverse=True))
_SPOKEN = re.compile(rf"(?i)(?<!\w)(?:({'|'.join(TENS)})(?:[\s-]+({'|'.join(ONES)}))?|({'|'.join(ONES)}))(?=\s+(?:{_unit})(?!\w))")
_SPLIT = re.compile(r"\n|;|(?<!\d),|,(?!\d)|[.،۔](?=\s|$)|\s(?:and|aur|plus|اور)\s")
_DATE = re.compile(r"\b\d{1,4}[-/.]\d{1,2}[-/.]\d{1,4}\b|\b\d{1,2}:\d{2}\b")
_TOTALS = [r"within\s*due\s*date", r"grand\s*total", r"net\s*(?:total|payable|amount|bill)", r"(?:amount|total)\s*(?:due|payable|paid)|payable", r"(?<!sub)(?<!sub )(?<!sub-)\btotal\b|کل رقم|ٹوٹل"]
_SLIP = re.compile(r"(?i)pay\s*slip|salary\s*(?:slip|certificate)|taxable\s*salary|certificate\s*of\s*(?:collection|deduction|tax)|gross|basic\s*(?:pay|salary)|net\s*(?:pay|salary)\b|offer(?:ed)? letter|take[\s-]?home")
CHILDREN = re.compile(r"(?i)(\d{1,2})\s*(?:children|child|kids|bach\w*|بچ\w*)")
LOWEST, HIGHEST = 100, 100_000_000
_HOUSEHOLD = re.compile("(?i)(?<!\\w)(?:" + "|".join(WORDS[name] for name in ("food", "bills", "transport", "health")) + ")")


def _words():
    """WORDS with the words the user has taught (src/learning.py)."""
    known = dict(WORDS)
    for word, name in memory.words().items():
        if name in known:
            known[name] += r"|\b" + r"\s+".join(map(re.escape, word.split())) + r"\b"
    return known


def _clean(text):
    text = re.sub(r"(?<=[^\W\d_]{3})(?=\d{2})", " ", text.translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")))       # OCR reads "Rent55,000"
    text = _SPOKEN.sub(lambda m: str(TENS.get((m[1] or "").lower(), 0) + ONES.get((m[2] or m[3] or "").lower(), 0)), text)
    text = _WORD.sub(lambda m: _WORDS[m[1].lower()], text)
    return _YEAR.sub(" ", _DATE.sub(" ", text))


def _amounts(text):
    """[(rupees, match)]"""
    found = []
    for m in _AMOUNT.finditer(text):
        try:
            n = parse_amount(m[0])
        except ValueError:
            continue
        if LOWEST <= n <= HIGHEST:
            found.append((n, m))
    return found


def period_of(text):
    named = [name for name, pattern in _PERIODS.items() if re.search(rf"(?i)\b(?:{pattern})", text)]
    return named[0] if len(named) == 1 else None


def _convert(n, said, form):
    return n if said in (None, form) else round(n / 12) if said == "yearly" else n * 12


def is_household(words):
    """"gas 7,500": an everyday expense, which a form without such fields does not need."""
    return bool(_HOUSEHOLD.search(words))


def is_rent(words):
    """Rent can be earned, which is income, or paid, which is an expense. Only the user knows."""
    return bool(re.search(r"(?i)\brent\b|\bkiray|\bkiraa?\b|کرای", words))


def is_paid(words):
    return bool(re.search(r"(?i)\b(?:paid|pay|paying|diya|dete|deta|deti|dena|ada)\b|دیا|دیتے|دیتا|دیتی|دینا|ادا", words))


def read_sentence(text, fields, period="monthly", yearly=("bonus",)):
    """({field: rupees}, [(words, rupees)] that fit no field). An amount goes with the word before it ("rent 60,000"), or after it ("60,000 rent").
    period: what the form asks for. "salana" beside an amount in a monthly form divides it by 12.
    yearly: the fields that hold a whole year in every form."""
    found, unplaced, known = {}, [], {name: pattern for name, pattern in _words().items() if name in fields or name not in ONLY_SOMETIMES}
    for part in _SPLIT.split(_clean(text)):
        amounts = _amounts(part)
        words, taken = [], []
        for name in known:
            for m in re.finditer(rf"(?i)(?<!\w)(?:{known[name]})", part):
                if not any(m.start() < end and start < m.end() for start, end in taken):       # "school fee": one word is enough
                    words.append((m.start(), m.end(), name))
                    taken.append(m.span())
        amount_first = bool(words) and len(words) >= len(amounts) > 0 and amounts[0][1].start() < min(words)[0]
        partner, used = {}, set()
        for follows in ((True, False) if amount_first else (False, True)):
            for n, m in amounts:
                near = [w for w in words if w not in used and (w[0] >= m.end() if follows else w[1] <= m.start())]
                if m not in partner and near:
                    partner[m] = min(near) if follows else max(near)
                    used.add(partner[m])
        for n, m in amounts:
            word = partner.get(m)
            if word and word[2] in fields and not (word[2] == "home" and "rent" in fields and is_rent(part) and not is_paid(part)):
                found[word[2]] = found.get(word[2], 0) + _convert(n, period_of(part), "yearly" if word[2] in yearly else period)
            else:
                unplaced.append((part.strip()[:60], n))
    return found, unplaced


def two_halves(text):
    """"First 150,000, second 2 lakh" -> the words about each salary."""
    m = re.search(r"(?i)\b(?:second|2nd|other|new|doosr\w*|dusr\w*|nay[ia]|nai)\b|دوسر\w*|نئی|\s(?:vs\.?|versus|or|ya)\s", text)
    return [text[:m.start()], text[m.start():]] if m else [text]


def total_of(text, patterns=_TOTALS):
    """The amount to pay on a bill or receipt, or None."""
    lines = _clean(text).split("\n")
    for pattern in patterns:
        for i in reversed(range(len(lines))):
            if re.search(rf"(?i){pattern}", lines[i]) and not re.search(r"(?i)after\s*due", lines[i]):
                if amounts := _amounts(lines[i]) or _amounts(" ".join(lines[i + 1:i + 2])):
                    return amounts[-1][0]
    return None


def read_paper(text, fields, period="monthly", network=None):
    """The same for the text of a photo or file: a pay slip, a list of expenses, or one bill or receipt with a total."""
    if {"salary", "salary0"} & set(fields) and _SLIP.search(text):
        slip = read_slip(text, network)
        if slip["salary"]:
            found = {"salary": _convert(slip["salary"], slip["salary_period"], period)}
            if "tax" in fields and slip["tax"] is not None:
                found["tax"] = _convert(slip["tax"], slip["tax_period"] or slip["salary_period"], period)
            return found, []
    lines = [line for line in text.split("\n") if not re.search(r"(?i)total|due date", line)]
    listed, others = read_sentence("\n".join(lines), fields, period)
    if len(listed) >= 2 and total_of(text, _TOTALS[:-1]) is None:          # "Total payable" is on a bill, so its lines are not separate expenses
        said = period_of("\n".join(line for line in lines if not re.search(r"\d", line)))                   # "My monthly expenses" stands above the whole list
        return {what: _convert(n, said, period) for what, n in listed.items()}, [(words, _convert(n, said, period)) for words, n in others if is_rent(words)]
    total = total_of(text)
    if total is None:
        return listed, [] if listed else [(text.strip().split("\n")[0][:60], n) for n, _ in _amounts(_clean(text))[-1:]]
    votes = {name: len(re.findall(rf"(?i)(?<!\w)(?:{pattern})", text)) for name, pattern in _words().items() if name in fields and name not in ("salary", "tax", "goal")}
    best = max(votes, key=votes.get, default=None)
    if best == "home" and "rent" in fields and re.search(rf"(?i)\b(?:rent|kiray\w*)|کرای", text):
        return {}, [(text.strip().split("\n")[0][:60], total)]            # a rent receipt: the user says if it was paid or received
    if best and votes[best]:
        return {best: total}, []
    return {}, [(text.strip().split("\n")[0][:60], total)]
