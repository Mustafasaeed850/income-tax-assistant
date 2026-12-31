"""How can I lower my tax? Worked out from the person's own papers: salary slips, rent, business, fees, bills. No LLM is involved.

Every amount comes from working out the tax twice, with and without the change (src/traps.py). Every way names the section it rests on.
"""
from dataclasses import dataclass, replace

from src import pay_items, planner, retrieval, sections, tax_return, trap_chat, traps
from src.agent import current_tax_year
from src.tools_text import TOOLS_TEXT

STEP = 10_000                 # "each Rs 10,000 of Zakat saves Rs ..."
LAW = {"refund": ("Section 170.", None), "pension": ("Section 63.", "shall be entitled to a tax credit for a tax year in respect of any contribution or premium paid"),
       "donations": ("Section 61.", "A person shall be entitled to a tax credit in respect of any sum paid"),
       "zakat": ("Section 60.", traps.LAW["zakat"][1]), "tuition": ("Section 60D.", traps.LAW["tuition"][1]),
       "rent": ("Section 15A.", "an allowance equal to one-fifth of the rent chargeable to tax"),
       "business": ("Section 20.", "for any expenditure incurred by the person in the year wholly and exclusively for the purposes of business"),
       "house_loan": ("Section 63A.", "An individual shall be entitled to a tax credit for a tax year in respect of any profit on debt"),
       "withheld": ("Section 168.", "shall be treated as tax paid by the person from whom the tax was collected or deducted"),
       "filer": ("Section 182A.", "not be included in the active taxpayers' list for the year for which return was not filed within the due date"),
       "no_help": ("Section 12.", "No deduction shall be allowed for any expenditure incurred by an employee")}


LOWERS = ("medical", "rent", "business", "zakat", "tuition", "donations", "pension", "house_loan")      # in this order: first the income, then the credits
MEDICAL_LIMIT = 10            # % of the basic salary, Second Schedule, clause (139)


@dataclass
class Lowered:
    before: int               # tax if none of LOWERS counted
    after: int
    saved: dict               # {a name in LOWERS: rupees}; together they are before - after
    most: dict                # {name: the most that counts}
    more: dict                # {name: what paying up to that limit would still save}
    balance: int              # after the tax already paid; negative is a refund


def lowered(tax_year, a, children=0):
    """What each thing saves. a: as in tax_return.figures, with medical (allowance, part of the salary), basic (salary) and house_loan (interest)."""
    get = lambda name: a.get(name, 0)
    end = tax_return.facts(tax_year, a, children)
    medical = min(get("medical"), get("basic") * MEDICAL_LIMIT // 100, end.salary)
    rent = tax_return.facts(tax_year, {**a, "business": 0}).other                  # after its costs
    f = traps.Facts(tax_year, end.salary, get("rent") + get("business"), children=children)
    before, saved = traps.tax(f).total, {}
    due = before
    for name, change in {"medical": {"salary": end.salary - medical}, "rent": {"other": rent + get("business")}, "business": {"other": end.other},
                         **{name: {name: get(name)} for name in LOWERS[3:]}}.items():
        f = replace(f, **change)
        saved[name], due = due - traps.tax(f).total, traps.tax(f).total
    taxable = traps.tax(f).taxable
    most = {name: taxable * limit // 100 for name, limit in (("donations", planner.DONATION_LIMIT), ("pension", planner.PENSION_LIMIT), ("house_loan", planner.HOUSE_LOAN_LIMIT))}
    more = {name: max(0, due - traps.tax(replace(f, **{name: most[name]})).total) for name in ("donations", "pension")}
    return Lowered(before, due, saved, most | {"medical": get("basic") * MEDICAL_LIMIT // 100}, more, due - get("tax") - get("other_tax"))


@dataclass(frozen=True)
class Way:
    kind: str                 # a key of LAW, or "medical" or "trap"
    values: dict              # the figures for its sentence


def ways(tax_year, a, children=0):
    """a: {name: rupees a year}, as in tax_return.figures. What helps this person, what already does, and what does not."""
    f, r = tax_return.facts(tax_year, a, children), tax_return.figures(tax_year, a, children)
    now = traps.tax(f)
    less = lambda **change: now.total - traps.tax(replace(f, **change)).total
    found = []
    if r.figures["balance"] < 0:
        found.append(Way("refund", {"n": -r.figures["balance"]}))
    if not now.total:
        return found
    if traps.report(f).inside:
        found.append(Way("trap", {}))
    for name, limit in (("pension", planner.PENSION_LIMIT), ("donations", planner.DONATION_LIMIT)):
        most = now.taxable * limit // 100
        if (paid := getattr(f, name)) < most and (saved := less(**{name: most})) > 0:
            found.append(Way(name, {"more": most - paid, "saved": saved}))
    step = {"step": STEP}
    if f.salary > STEP and (saved := less(salary=f.salary - STEP)) > 0:
        found.append(Way("medical", {**step, "saved": saved}))
    if (saved := less(zakat=f.zakat + STEP)) > 0:
        found.append(Way("zakat", {**step, "saved": saved}))
    for name in ("rent", "business"):
        if a.get(name) and f.other > STEP and (saved := less(other=f.other - STEP)) > 0:
            found.append(Way(name, {**step, "saved": saved}))
    if f.tuition or f.salary + f.other < planner.TUITION_INCOME_LIMIT:
        found.append(Way("tuition", {"saved": traps.tax(replace(f, tuition=0)).total - now.total, "taxable": now.taxable, "paid": f.tuition, "children": children}))
    found.append(Way("house_loan", {}))
    found.append(Way("withheld", {}))
    found.append(Way("filer", {}))
    if spent := [name for name in tax_return.HOUSEHOLD if a.get(name)]:
        found.append(Way("no_help", {"spent": spent}))
    return found


def law(kind):
    if kind == "medical":
        return pay_items.passage(next(i for i in pay_items.ITEMS["cash"] if i.name == "medical")) if "medical" in pay_items.found() else None
    if kind not in LAW:
        return None
    section, words = LAW[kind]
    chunks = [c for c in retrieval.load_chunks() if c["doc_id"] == "ordinance" and c["section"].startswith(section)]
    if not words:
        return {**chunks[0], "key_line": None} if chunks else None
    return next(({**c, "key_line": line} for c in chunks if (line := sections.find_words(words, c["text"]))), None)


def _sentence(t, way, f):
    words, v = t["saving"], way.values
    if way.kind == "trap":
        r = traps.report(f)
        return " ".join([trap_chat.position(t, r), *trap_chat.ways(t, r)])
    if way.kind == "tuition":
        which = ("tuition" if v["saved"] else "tuition_high" if v["taxable"] >= planner.TUITION_INCOME_LIMIT else "tuition_children" if v["paid"] and not v["children"] else "tuition_none")
        return words[which].format(**v)
    if way.kind == "no_help":
        return words["no_help"].format(items=", ".join(t["spending"][name] for name in v["spent"]))
    return words[way.kind].format(**v)


def answer(language, tax_year, a, children=0):
    """The ways as an answer in the chat, in the same form as agent.ask."""
    t = TOOLS_TEXT[language]
    words, result = t["saving"], {"language": language, "choices": [], "sources": [], "trace": ["ways to lower the tax, worked out from the user's own figures"]}
    if not a.get("salary") and not a.get("rent") and not a.get("business"):
        return result | {"answer": words["need"], "rules_answer": words["need"], "outcome": "chat"}
    f, lines, numbers = tax_return.facts(tax_year, a, children), [], {}
    for way in ways(tax_year, a, children):
        cited = ""
        if passage := law(way.kind):
            if passage["chunk_id"] not in numbers:
                numbers[passage["chunk_id"]] = len(numbers) + 1
                result["sources"].append({**passage, "number": len(numbers)})
            cited = f" [{numbers[passage['chunk_id']]}]"
        lines.append(f"- {_sentence(t, way, f)}{cited}")
    total = traps.tax(f).total
    text = "\n".join([words["start" if total else "no_tax"].format(tax=total, year=tax_year, income=traps.tax(f).taxable), "", *([words["over"].format(year=tax_year), ""] if total and tax_year < current_tax_year() else []), *lines, "", words["note"]])
    return result | {"answer": text, "rules_answer": text, "outcome": "answered"}
