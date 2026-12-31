"""Local mode: answers without an online model. Nothing leaves this computer.

A small model trained for this app reads the question in English, Urdu or Roman Urdu and picks its topic. A salary question then
goes to the calculator, and a question about the rules gets the passages of the law on that topic, word for word. It writes no text
of its own, so it can't explain a rule in other words as the normal mode does.

The model is softmax regression on the letter groups and words of the question, trained on data/training/questions.txt:
    python -m src.local_mode          trains it and scores it on the questions in evaluation/, which it has never seen
"""
import json
import re
import sys
import zlib
from functools import lru_cache
from pathlib import Path

import numpy as np

from src import messages, pay_items, plain_words, retrieval, search_model, sections
from src.agent import URDU_SCRIPT, current_tax_year
from src.tax_calculator import SLABS, UNITS, calculate_tax, parse_amount, to_annual
from src.tools_text import TOOLS_TEXT

QUESTIONS, MODEL = Path("data/training/questions.txt"), Path("data/training/model.npz")
LEARNED = Path("data/learned/model.npz")               # the same model after the user's corrections (src/learning.py)
FBR_QUESTIONS = Path("data/training/fbr_questions.txt")  # from an open dataset about FBR
GLOSSARY = Path("data/training/glossary.txt")          # words that mean the same in the three languages
MEANING = 3            # how much a meaning counts beside the letters
SIZE = 2 ** 14
SURE = 0.1             # below this the topic is a guess, and the question is searched by its meaning
DOUBT = 0.5
SHOWN = 3              # passages

# topic: (what to search for, where the rule is)
TOPICS = {
    "return_date": ("due date return of income salaried individual 30th September", ["Section 118."]),
    "return_who": ("persons required to furnish a return of income", ["Section 114.", "Section 118."]),
    "late_penalty": ("penalty return not furnished within due date", ["Section 182.", "Section 182A."]),
    "refund": ("refund of tax paid in excess application Commissioner", ["Section 170."]),
    "revise": ("revised return omission or wrong statement", ["Section 114."]),
    "extension": ("extension of time for furnishing return", ["Section 119."]),
    "donation": ("charitable donations tax credit", ["Section 61."]),
    "pension_fund": ("contribution approved pension fund tax credit", ["Section 63."]),
    "zakat": ("Zakat deductible allowance", ["Section 60."]),
    "tuition": ("deductible allowance education expenses tuition fee", ["Section 60D."]),
    "salary_income": ("salary means any amount received by an employee allowance bonus commission", ["Section 12."]),
    "perks": ("perquisites motor vehicle accommodation loan utilities employee", ["Section 13."]),
    "salary_deduction": ("paying salary deduct tax average rate estimated income", ["Section 149."]),
    "bank_profit": ("profit on debt bank rate", ["151 Profit", "Section 151."]),
    "cash": ("advance tax cash withdrawal bank", ["231AB", "Section 231AB.", "3. Advance tax on cash"]),
    "vehicle": ("advance tax motor vehicle registration transfer", ["231B Motor", "Section 231B."]),
    "property_sale": ("advance tax sale transfer immovable property", ["236C Transfer", "Section 236C."]),
    "property_purchase": ("advance tax purchase immovable property", ["236K", "Section 236K."]),
    "cards_abroad": ("remitting abroad debit credit card", ["236Y", "Section 236Y."]),
    "filer_status": ("active taxpayers list", ["Section 181A.", "Section 182A."]),
    "register": ("register income tax Iris first time", ["Register For Income Tax"]),
    "how_to_file": ("complete income tax return Iris login password", ["Completing Income Tax Return", "Logging into Iris", "Password for Iris"]),
    "pay_tax": ("payment of tax due with return computerised payment receipt", ["Section 137.", "Completing Income Tax Return"]),
    "records": ("records maintained six years", ["Section 174.", "Record keeping"]),
    "wealth": ("wealth statement assets liabilities", ["Section 116.", "Section 182."]),
    "foreign_assets": ("foreign income and assets statement", ["Section 116A."]),
    "exemptions": ("medical allowance gratuity provident fund leave encashment exempt", ["Second Schedule – Part-I"]),
    "pension_received": ("pension former employee rupees ten million", ["2. Taxing the pension", "First Schedule – Part I, Division I", "Section 12."]),
    "residence": ("resident individual present in Pakistan days", ["Section 82."]),
    "hiding": ("concealment of income false statement unexplained income penalty", ["Section 182.", "Section 111."]),
    "surcharge": ("surcharge taxable income exceeds rupees ten million salary", ["Section 4AB.", "8. Withdrawal"]),
}


# ---------- The model ----------

@lru_cache
def _glossary():
    return [(name, re.compile(r"(?<!\w)(?:" + "|".join(map(re.escape, ways)) + ")")) for name, ways in _glossary_words()]


@lru_cache
def _glossary_words():
    lines = [line.split(": ", 1) for line in GLOSSARY.read_text(encoding="utf-8").splitlines() if line and not line.startswith("#")]
    return [(name, ways.split(", ")) for name, ways in lines]


def features(question):
    words = re.findall(r"\w+", re.sub(r"\d[\d,.]*", " 0 ", question.lower()))
    found = {}
    for word in words:
        padded = f" {word} "
        for piece in {"=" + word, *(padded[i:i + n] for n in (2, 3, 4, 5) for i in range(len(padded) - n + 1))}:
            place = zlib.crc32(piece.encode()) % SIZE
            found[place] = found.get(place, 0) + (2 if piece[0] == "=" else 1)
    vector = np.zeros(SIZE, dtype=np.float32)
    for place, n in found.items():
        vector[place] = 1 + np.log(n)
    vector /= np.linalg.norm(vector) or 1
    meanings = [name for name, ways in _glossary() if ways.search(question.lower())]
    for name in meanings:
        vector[zlib.crc32(f"meaning {name}".encode()) % SIZE] += MEANING / len(meanings) ** .5
    return vector / (np.linalg.norm(vector) or 1)


def read_questions(path=None):
    """[(topic, language, question)]"""
    topic, found = None, []
    for line in (path or QUESTIONS).read_text(encoding="utf-8").splitlines():
        if line.startswith("["):
            topic = line.strip("[]")
        elif line and not line.startswith("#"):
            found.append((topic, {"e": "english", "r": "roman_urdu", "u": "urdu"}[line[0]], line[2:]))
    return found


def fit(x, labels, steps=150, rate=0.05, keep=1e-3):
    """Softmax regression by gradient descent (Adam). keep: how strongly the weights are held small."""
    names = sorted(set(labels))
    y = np.eye(len(names), dtype=np.float32)[[names.index(label) for label in labels]]
    share = y.sum(0) / len(y)
    weight = np.sqrt((y / share).sum(1) / len(names))[:, None]     # so that a topic with many examples does not win by number
    w = np.zeros((x.shape[1], len(names)), dtype=np.float32)
    m, v = np.zeros_like(w), np.zeros_like(w)
    for step in range(1, steps + 1):
        scores = x @ w
        p = np.exp(scores - scores.max(1, keepdims=True))
        gradient = x.T @ (weight * (p / p.sum(1, keepdims=True) - y)) / len(x) + keep * w
        m, v = .9 * m + .1 * gradient, .999 * v + .001 * gradient ** 2
        w -= rate * (m / (1 - .9 ** step)) / (np.sqrt(v / (1 - .999 ** step)) + 1e-8)
    return names, w


def train(extra=(), model=None):
    """extra: the user's corrections. model: where to save it."""
    fbr = read_questions(FBR_QUESTIONS)                                                 # all in Roman Urdu, so they teach topics but not languages
    data = read_questions() + list(extra) + fbr
    x = np.array([features(q) for _, _, q in data])
    topics, topic_weights = fit(x, [t for t, _, _ in data])
    latin = [i for i, (_, language, _) in enumerate(data[:len(data) - len(fbr)]) if language != "urdu"]        # Urdu script needs no model
    languages, language_weights = fit(x[latin], [data[i][1] for i in latin])
    np.savez_compressed(model or MODEL, topics=topics, topic_weights=topic_weights.astype(np.float16),
                        languages=languages, language_weights=language_weights.astype(np.float16))
    _load.cache_clear()
    return len(data)


@lru_cache
def _load(path=None):
    with np.load(path or (LEARNED if LEARNED.exists() else MODEL)) as f:
        return {name: f[name] if name.endswith("s") and f[name].dtype.kind == "U" else f[name].astype(np.float32) for name in f.files}


def understand(question, path=None):
    """(topic, how sure from 0 to 1, language, second choice)"""
    model, x = _load(path), features(question)
    scores = x @ model["topic_weights"]
    p = np.exp(scores - scores.max())
    p /= p.sum()
    language = "urdu" if URDU_SCRIPT.search(question) else str(model["languages"][int(np.argmax(x @ model["language_weights"]))])
    best = [str(model["topics"][i]) for i in np.argsort(-p)[:2]]
    return best[0], float(p.max()), language, best[1]


# ---------- The salary in a question ----------

_WORDS = {"dedh": "1.5", "derh": "1.5", "ڈیڑھ": "1.5", "dhai": "2.5", "dhaai": "2.5", "ڈھائی": "2.5", "one": "1", "two": "2", "three": "3",
          "ek": "1", "aik": "1", "ایک": "1", "do": "2", "دو": "2", "teen": "3", "تین": "3", "chaar": "4", "char": "4", "چار": "4", "paanch": "5", "پانچ": "5"}
_UNIT = "|".join(sorted(map(re.escape, UNITS), key=len, reverse=True))
_WORD = re.compile(rf"(?i)(?<!\w)({'|'.join(_WORDS)})(?=\s+(?:{_UNIT})(?!\w))")
_AMOUNT = re.compile(rf"(?i)(?<![\w.,])\d[\d,]*(?:\.\d+)?(?:\s*(?:{_UNIT})(?!\w))?(?:\s+\d[\d,]*(?:\.\d+)?\s*(?:{_UNIT})(?!\w))?")
_YEAR = re.compile(r"(?<![\d,])20[2-9]\d(?![\d,])")
_PERIODS = {"monthly": r"month|mahana|mahina|mahine|maheena|ماہانہ|مہینے|مہینہ|p\.?m\b", "yearly": r"year|annual|annum|salana|saal\b|سالانہ|سال\b|p\.?a\b"}


def read_salary(question):
    """(amounts, period, tax years) as written in the question."""
    text = _WORD.sub(lambda m: _WORDS[m[1].lower()], question.translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")))
    years = sorted({int(y) for y in _YEAR.findall(text)})
    text = re.sub(r"(?i)tax year|ٹیکس سال|this year|is saal|اس سال", " ", _YEAR.sub(" ", text))
    amounts = [n for m in _AMOUNT.finditer(text) if (n := parse_amount(m[0])) >= 1000]
    periods = [name for name, pattern in _PERIODS.items() if re.search(rf"(?i)\b(?:{pattern})", text)]
    return amounts, periods[0] if len(periods) == 1 else None, years


BONUS = re.compile(r"(?i)\bbonus|بونس")
MONTHLY_BONUS = re.compile(rf"(?i)(?:{_PERIODS['monthly']})\w*\s+(?:ka\s+|کا\s+)?(?:bonus|بونس)")


def read_bonus(question):
    """(salary, period, bonus for the year) if the question gives a salary and a bonus, else None."""
    text = _WORD.sub(lambda m: _WORDS[m[1].lower()], question.translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")))
    text = _YEAR.sub("    ", text)
    amounts = [(parse_amount(m[0]), m) for m in _AMOUNT.finditer(text) if parse_amount(m[0]) >= 1000]
    word = BONUS.search(text)
    if len(amounts) != 2 or not word:
        return None
    gap = lambda m, place: max(m.start() - place.end(), place.start() - m.end(), 0)
    amounts.sort(key=lambda a: gap(a[1], word))
    (bonus, _), (salary, near) = amounts
    periods = [(gap(near, m), name) for name, pattern in _PERIODS.items() for m in re.finditer(rf"(?i)\b(?:{pattern})", text)]
    period = min(periods)[1] if periods and min(periods)[0] <= 12 else None
    return salary, period, bonus * 12 if MONTHLY_BONUS.search(text) else bonus


# ---------- An answer, in the same form as agent.ask ----------

def ask(question, history=(), facts=None, on_step=lambda name: None):
    on_step("route")
    amounts, period, _ = read_salary(question)
    if (place := sections.named(question)) and not amounts:
        return _section(question, *place, on_step)
    if history and history[-1].get("outcome") == "asked" and (amounts or period or len(question.split()) < 4):       # "monthly" answers the question before it
        question = f"{history[-2]['content']} {question}"
    topic, sure, language, second = understand(question)
    if not amounts and (items := _pay_items(question, topic)) is not None:
        return _allowances(question, topic, sure, language, items, on_step)
    if history and len(question.split()) < 3 and not URDU_SCRIPT.search(question):
        language = history[-1].get("language", language)
    result = {"language": language, "topic": topic, "trace": [f"local mode: {topic} ({sure:.0%}), {language}"], "choices": [], "sources": []}
    amounts, period, years = read_salary(question)
    earlier = history[-1].get("calculation") if history else None
    if earlier and years and not amounts and (topic == "calculation" or sure < DOUBT):              # "Compare this with tax year 2026"
        on_step("calculate")
        years = sorted({*years, earlier[-1].tax_year})
        return result | _calculate([earlier[-1].annual_income], "yearly", years, None, language)
    if facts and not amounts and topic == "salary_deduction":         # "Did my employer deduct the right tax?"
        topic = "calculation"
    if topic == "calculation" or (amounts and period and sure < DOUBT and topic != "out_of_scope"):
        on_step("calculate")
        with_bonus = read_bonus(question)
        if with_bonus:
            return result | _calculate([with_bonus[0]], with_bonus[1], years, None, language, bonus=with_bonus[2])
        return result | _calculate(amounts, period, years, facts, language)
    if topic in ("chat", "out_of_scope") and sure >= SURE:
        return result | {"answer": messages.LOCAL_CHAT[language] if topic == "chat" else messages.OUT_OF_SCOPE[language], "outcome": topic}
    on_step("retrieve")
    passages = find(topic, sure, question, second)
    if not passages:
        return result | {"answer": messages.NOT_FOUND[language], "outcome": "not_found"}
    sources = [{**p, "number": i} for i, p in enumerate(passages, 1)]
    if sure >= DOUBT:                    # a highlight looks certain, so there is none when the topic is in doubt
        lines = [key_line(s, in_english(question), TOPICS[topic][0]) for s in sources]
        sources = [{**s, "key_line": line if (fit, line) == max(lines) else None} for s, (fit, line) in zip(sources, lines)]
    text = messages.LOCAL_RULES[language]
    listed = "\n".join(f"[{s['number']}] {s['title']}, {s['section']}" for s in sources)
    return result | {"answer": f"{text}\n\n{listed}", "outcome": "answered", "sources": sources, "rules_answer": text, "passages_shown": True}


PAY_TOPICS = ("salary_income", "perks", "exemptions", "pension_received")
PAY_WORDS = re.compile(r"(?i)allowance|provident|\bg?pf\b|gratuity|encash|الاؤنس|پراویڈنٹ|پرویڈنٹ|گریجویٹی|انکیشمنٹ")


def _pay_items(question, topic):
    """The allowances and benefits that the question is about: [] for all of them, None if it is about something else."""
    if topic in ("calculation", "donation", "pension_fund"):
        return None
    items = pay_items.named(question)
    if items and (topic in PAY_TOPICS or PAY_WORDS.search(question)):
        return items
    return [] if topic in PAY_TOPICS and re.search(r"(?i)\ballowances?\b|الاؤنس", question) else None


def _allowances(question, topic, sure, language, items, on_step):
    on_step("retrieve")
    words, place = TOOLS_TEXT[language]["pay"], pay_items.LANGUAGES.index(language)
    passages = list({p["chunk_id"]: p for p in map(pay_items.passage, items[:4])}.values())
    number = {p["chunk_id"]: n for n, p in enumerate(passages, 1)}
    if items:
        lines = [f"- **{i.title[place]}** ({words['kinds'][i.kind]}): {i.text[place]} [{number[pay_items.passage(i)['chunk_id']]}]" for i in items[:4]]
        heading = words["answer"]
    else:
        everything = [i for group in pay_items.ITEMS.values() for i in group if i.name in pay_items.found()]
        heading, lines = words["all"], [f"- **{label}:** {'، '.join(names) if language == 'urdu' else ', '.join(names)}" for kind, label in words["kinds"].items() if (names := [i.title[place] for i in everything if i.kind == kind])]
        passages = [pay_items.passage(next(i for i in everything if i.name == name)) for name in ("house_rent", "medical") if name in pay_items.found()]
    text = "\n".join([heading, "", *lines, "", words["note"]])
    return {"language": language, "topic": topic, "trace": [f"local mode: allowances and benefits ({topic} {sure:.0%}), {language}"], "choices": [], "answer": text, "rules_answer": text,
            "outcome": "answered", "passages_shown": True, "sources": [{**p, "number": n} for n, p in enumerate(passages, 1)]}


def _section(question, number, sub, on_step):
    """The question names a section: its main points in simple words if there are any, and its text."""
    on_step("retrieve")
    language = "urdu" if URDU_SCRIPT.search(question) else "roman_urdu" if sections.ROMAN_URDU.search(question) else "english"
    result = {"language": language, "topic": None, "trace": [f"local mode: section {number}{f'({sub})' if sub else ''}, {language}"], "choices": [], "sources": []}
    everything = sections.chunks(number)
    if not everything:
        return result | {"answer": messages.NO_SECTION[language].format(number=number), "outcome": "not_found"}
    points, passages = sections.explain(number, language, sub)
    if not points and (simple := plain_words.about(f"Section {number}")):
        points, passages = [p[pay_items.LANGUAGES.index(language)] for p in simple], sections.passages(number, sub, in_english(question))
    if points:
        text = messages.SECTION_SIMPLE[language].format(title=everything[0]["section"], points="\n".join(f"- {p}" for p in points))
    else:
        passages = sections.passages(number, sub, in_english(question))
        text = messages.SECTION_WORDS[language].format(title=everything[0]["section"], shown=len(passages), total=len(everything))
    return result | {"answer": text, "rules_answer": text, "outcome": "answered", "passages_shown": True, "sources": [{**p, "number": i} for i, p in enumerate(passages, 1)]}


def find(topic, sure, question, second=None):
    """The passages on the topic. If the model is in doubt, the last one is about its second choice."""
    if topic not in TOPICS or sure < SURE:
        return by_meaning(question, SHOWN) if search_model.available() else retrieval.search_bm25(question, SHOWN)
    query, places = TOPICS[topic]
    ranked = retrieval.search_bm25(f"{query} {in_english(question)}", len(retrieval.load_chunks()))
    first = [next((c for c in ranked if c["section"].startswith(place)), None) for place in places]
    rest = [c for c in ranked if c["section"].startswith(tuple(places))]
    found = list({c["chunk_id"]: c for c in first + rest if c}.values())[:SHOWN]
    if second in TOPICS and sure < DOUBT:
        found = found[:SHOWN - 1] + find(second, 1, question)[:1]
    return list({c["chunk_id"]: c for c in found}.values())


def by_meaning(question, k):
    """The fine-tuned search model, with the English words for what the question mentions."""
    return search_model.search(in_english(question), k)


@lru_cache(maxsize=2)
def _rarity(chunks_file):
    """How rare each word is in the documents: a rare word says more about what a sentence is about."""
    documents = [set(_plain(c["text"])) for c in retrieval.load_chunks()]
    counts = {}
    for words in documents:
        for word in words:
            counts[word] = counts.get(word, 0) + 1
    return {word: np.log(len(documents) / n) for word, n in counts.items()}


def _plain(text):
    return [w[:6] for w in re.findall(r"[a-z]{3,}|\d[\d,.]*\d", text.lower())]            # "deducted" and "deduction" count as one word


def in_english(question):
    """The question with the English words for what it mentions, such as "sell, sold, sale of" for "bechna"."""
    english = [way for name, ways in _glossary_words() if dict(_glossary())[name].search(question.lower()) for way in ways[:3]]
    return " ".join([question, *english])


def key_line(passage, question, topic_words=""):
    """(how well it fits, the sentence of a passage that fits the question best, exactly as printed). It is highlighted inside the passage and never shown
    on its own: a rule without the exception that follows it can be the opposite of the answer."""
    text = passage["text"].split("\n", 1)[-1]
    parts = [p.strip() for p in re.split(r"(?<=[.;:])(?<!Rs\.)(?<!No\.)\s+(?=[A-Z(\[“\"0-9])|\n(?=[A-Z(\[“\"])", text) if len(p.split()) >= 5]
    rarity, asked, topic = _rarity(str(retrieval.CHUNKS_FILE)), set(_plain(question)), set(_plain(topic_words))

    def fit(part):
        words = set(_plain(part))
        return (sum(rarity.get(w, 0) for w in words & asked) + .4 * sum(rarity.get(w, 0) for w in words & topic - asked)) / (12 + len(part.split())) ** .5
    return max(((fit(p), p) for p in parts), default=(0, ""))


def _calculate(amounts, period, years, facts, language, bonus=0):
    def asked(text, choices=()):
        return {"answer": text, "outcome": "asked", "choices": list(choices)}

    from_file = bool(facts and facts.salary and not amounts)
    if len(amounts) > 1:
        return asked(messages.LOCAL_ONE_AMOUNT[language])
    if not amounts and not from_file:
        return asked(messages.ASK_AMOUNT[language])
    salary, period = (facts.salary, facts.salary_period) if from_file else (amounts[0], period)
    if not period:
        return asked(messages.ASK_PERIOD[language].format(amount=salary), ["monthly", "yearly"])
    years = sorted({*years, facts.tax_year} if from_file and facts.tax_year else years) or [current_tax_year()]
    if not set(years) <= set(SLABS):
        return asked(messages.YEAR_NOT_SUPPORTED[language].format(years=", ".join(map(str, SLABS))))
    results = [calculate_tax(to_annual(salary, period) + bonus, y) for y in years]
    sources = [c for y in years for c in retrieval.load_chunks() if f"tax year {y} slabs" in c["section"]]
    text, comparison = messages.calculation_text(results, language, sources), None
    if from_file and facts.tax_year in years:
        comparison = messages.comparison_text(facts, results[years.index(facts.tax_year)], language)
        text = comparison[1] + "\n\n" + text
    return {"answer": text, "outcome": "answered", "calculation": results, "comparison": comparison, "sources": sources}


# ---------- Training and scoring ----------

def score(path=None):
    """On the 100 questions in evaluation/: is the kind of question, the language, and the place in the law right?"""
    questions = [q for name in ("test_set", "fresh_set", "final_set") for q in json.loads(Path(f"evaluation/{name}.json").read_text(encoding="utf-8"))]
    kinds, languages, places, words = [], [], [], []
    for q in questions:
        topic, sure, language, second = understand(q["question"], path)
        kind = {"missing_detail": ("calculation",), "both": ("calculation", "rules")}.get(q["type"], (q["type"],))
        kinds.append((topic if topic in ("calculation", "out_of_scope", "chat") else "rules") in kind)
        languages.append(language == q["language"])
        if q["type"] == "rules":
            hit = lambda passages: any(p["section"].startswith(tuple(q["expected_sections"])) for p in passages)
            places.append((q["id"], topic, round(sure, 2), hit(find(topic, sure, q["question"], second))))
            words.append(hit(retrieval.search_bm25(q["question"], SHOWN)))
    return kinds, languages, places, words


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    print(f"Trained on {train()} questions")
    kinds, languages, places, words = score()
    print(f"Kind of question right: {sum(kinds)} of {len(kinds)}. Language right: {sum(languages)} of {len(languages)}")
    print(f"Right part of the law shown: {sum(p[3] for p in places)} of {len(places)}. Keyword search alone: {sum(words)}")
    print("Missed:", [p[:3] for p in places if not p[3]])
