"""The sentences of the tax trap finder, and its chat. No LLM is involved: src/trap_model.py understands the question,
src/traps.py works out every figure, and the sentences are written in src/tools_text.py."""
import re
from dataclasses import replace

from src import local_mode, messages, pay_items, sections, trap_model, traps
from src.tools_text import TOOLS_TEXT

MONTHLY_BELOW = 1_500_000         # a salary below this, without "a month" or "a year", is a month's salary
SMALLEST = 1_000                  # smaller numbers are sections, per cents or children


# ---------- What a report says ----------

def position(t, r):
    """Is this person in a trap now?"""
    t = t["trap"]
    lines = [t["inside"].format(what=t["what"][x.what], last=x.last, now=getattr(r.facts, x.what), lost=traps.in_hand(replace(r.facts, **{x.what: x.last})) - r.in_hand)
             for x in r.inside]
    return " ".join(lines) or t["clear"]


def room(t, r):
    t, ahead = t["trap"], {x.what: x for x in r.ahead}
    return [t["ahead"].format(what=t["what"][what], last=x.last, room=x.last - getattr(r.facts, what), loss=x.loss, until=x.until) if (x := ahead.get(what))
            else t["no_ahead"].format(what=t["what"][what], limit=traps.SCAN_TO) for what in t["what"]]


def ways(t, r):
    return [t["trap"]["ways"][w.how].format(amount=w.amount, gain=w.gain) for w in r.ways]


def legal_ways(r):
    """Every legal way to pay less, those out of a trap first: [(name, {language: sentence}, the passage of the law it rests on)]."""
    f, due, found = r.facts, r.tax.total, [(w.how, {"amount": w.amount, "gain": w.gain}) for w in r.ways]
    less = replace(f, other=f.other - f.other // 5)
    if f.other and (saved := due - traps.tax(less).total) > 0:
        found.append(("repairs", {"now": f.other, "off": f.other // 5, "left": less.other, "saved": saved}))
    for name, limit in (("pension", r.pension_limit), ("donations", r.donation_limit)):
        if (saved := due - traps.tax(replace(f, **{name: limit})).total) > 0:
            found.append((name, {"amount": limit, "saved": saved}))
    return [(name, {language: TOOLS_TEXT[language]["trap"]["ways"][name].format(**figures) for language in pay_items.LANGUAGES}, traps.law(name)) for name, figures in found]


def lowest(t, r):
    return t["trap"]["lowest"].format(now=r.tax.total, pension=r.pension_limit, first=r.lowest[0], donations=r.donation_limit, both=r.lowest[1])


def steps(r):
    """How the figures of a report come about, as (english, roman urdu, urdu) points for simple_words in src/tools.py."""
    f, x = r.facts, r.tax
    low, fixed, rate = traps.slab(f.tax_year, x.taxable, x.salary_table)
    said = []
    for language in pay_items.LANGUAGES:
        words, names = TOOLS_TEXT[language]["trap"]["steps"], TOOLS_TEXT[language]["trap"]["what"]
        points = [words["income" if f.other else "salary"].format(salary=f.salary, other=f.other, total=f.salary + f.other)]
        if x.taxable < f.salary + f.other:
            points.append(words["off"].format(off=f.salary + f.other - x.taxable, taxable=x.taxable))
        if f.other and x.taxable:
            points.append(words["low" if x.salary_table else "high"].format(share=f"{int(f.salary * 10_000 / x.taxable) / 100:g}"))
        points.append(words["rates"].format(low=low, fixed=fixed, rate=rate, rest=x.taxable - low, due=x.total - x.surcharge) if x.total else words["none"])
        if x.surcharge:
            points.append(words["surcharge"].format(surcharge=x.surcharge, total=x.total))
        points.append(words["hand"].format(income=f.salary + f.other - f.zakat, tax=x.total, hand=r.in_hand))
        if trap := next(iter(r.inside or sorted(r.ahead, key=lambda a: a.last - getattr(f, a.what))), None):
            before, after = (replace(f, **{trap.what: trap.last + n}) for n in (0, 1))
            points.append(words["inside" if r.inside else "ahead"].format(what=names[trap.what], last=trap.last, next=trap.last + 1, before=traps.tax(before).total, after=traps.tax(after).total,
                                                                          hand=traps.in_hand(before), more=traps.in_hand(before) - r.in_hand, loss=trap.loss))
        if r.ways:
            points.append(words["way"] + " " + ways(TOOLS_TEXT[language], r)[0])
        said.append(points)
    return tuple(said)


# ---------- The chat ----------

RULE_WORDS = {"share": re.compile(r"(?i)75|seventy|rent|kiray|other income|business|karobar|rates?\b|کرای|کاروبار|فیصد|شرح"),
              "surcharge": re.compile(r"(?i)surcharge|crore|karor|سرچارج|کروڑ"), "tuition": re.compile(r"(?i)school|fees?\b|tuition|فیس|اسکول|سکول")}


def changed(facts, bonus, read):
    """The facts with the amounts of a question in them, as (facts, bonus)."""
    values = {name: getattr(facts, name) for name in trap_model.WHAT if name != "bonus"} | {"salary": facts.salary - bonus, "bonus": bonus}
    for what, change, n, period in read:
        yearly = n * 12 if period == "monthly" or (what == "salary" and period is None and n < MONTHLY_BELOW) else n
        values[what] = max(0, {"=": 0, "+": values[what], "-": values[what]}[change] + (-yearly if change == "-" else yearly))
    bonus = values.pop("bonus")
    return replace(facts, **values | {"salary": values["salary"] + bonus}), bonus


def _law(rules):
    return [{**p, "number": i} for i, p in enumerate(filter(None, map(traps.law, rules)), 1)]


def ask(question, facts, bonus=0, history=()):
    """facts: what the form says; its salary is 0 if nothing was filled in. The answer has the form of local_mode.ask."""
    asked, sure, language, read = trap_model.understand(question)
    read = [(what, change, n, period) for what, change, n, period in read if n >= SMALLEST]
    if not read and (asked == "law" or sections.named(question)):
        return local_mode.ask(question, history)
    if asked == "aside" and not read:
        greeting = local_mode.understand(question)[0] == "chat"
        return {"language": language, "answer": (messages.LOCAL_CHAT if greeting else messages.OUT_OF_SCOPE)[language], "outcome": "chat" if greeting else "out_of_scope",
                "choices": [], "sources": [], "trace": [f"trap chat: aside ({sure:.0%}), {language}"]}
    t = TOOLS_TEXT[language]
    words = t["trap"]
    after, new_bonus = changed(facts, bonus, read)

    def answer(text, rules=(), outcome="answered"):
        text = text[0].upper() + text[1:]
        return {"language": language, "answer": text, "rules_answer": text, "outcome": outcome, "choices": [], "sources": _law(rules), "passages_shown": True,
                "trace": [f"trap chat: {asked} ({sure:.0%}), {language}", *(f"{change}{n:,} {what}" for what, change, n, _ in read)]}
    if not after.salary and asked != "why":
        return answer(words["need"], outcome="asked")
    r = traps.report(after, new_bonus) if after.salary else None
    nearest = [x.rule for x in (r.inside or r.ahead)] if r else []
    if read:
        old = traps.tax(facts).total
        items = ", ".join(f"{words['amounts'][name]} Rs {value:,}" for name in trap_model.WHAT
                          if (value := new_bonus if name == "bonus" else after.salary - new_bonus if name == "salary" else getattr(after, name)) and any(x[0] == name for x in read))
        said = [words["what_if"].format(items=items, tax=r.tax.total, hand=r.in_hand)]
        if facts.salary:
            said.append(words["difference"].format(tax=r.tax.total - old, hand=r.in_hand - traps.in_hand(facts)))
        return answer("\n\n".join([" ".join(said), position(t, r), *(ways(t, r) if r.inside else room(t, r) if asked in ("room", "inside") else [])]), nearest[:1] if r.inside else ())
    if asked == "why":
        rules = [rule for rule, pattern in RULE_WORDS.items() if pattern.search(question)] or nearest[:1] or ["share", "surcharge"]
        return answer("\n\n".join(words["rules"][rule] for rule in rules), rules)
    if asked == "out" and r.ways:
        return answer("\n".join([words["ways_title"] + ":", *(f"- {way}" for way in ways(t, r))]), [w.how for w in r.ways])
    if asked == "out":
        return answer("\n\n".join([position(t, r), words["no_way"] if r.inside else "", *room(t, r)]).replace("\n\n\n\n", "\n\n"), nearest[:1])
    if asked == "room":
        return answer("\n\n".join(room(t, r)), [x.rule for x in r.ahead])
    if asked == "lowest":
        return answer(lowest(t, r))
    return answer("\n\n".join([position(t, r), *([] if r.inside else room(t, r))]), nearest[:1])
