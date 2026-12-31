"""A small neural network that finds the salary and the tax on a slip, trained from scratch for this app. It runs on this computer.

The rules in slip_rules.py need the right words. A blurred photo gives "lncorne Tax" or "Gros5 Salary", and an unusual slip has words of
its own. The network sees each label as groups of letters, so it copes with both. Real slips are private, so it learns from slips
that this file makes up, with the reading mistakes of a photo added on purpose.

Train it again:  python -m src.slip_model
"""
import csv
import random
import re
import zlib
from functools import lru_cache
from pathlib import Path

import numpy as np

from src.slip_rules import AMOUNT, NOTHING, TOTAL_TO_DATE, _amount, _cells, _ytd_column

MODEL = Path(__file__).parent.parent / "data" / "training" / "slip_model.npz"
ADVERTISED = Path(__file__).parent.parent / "data" / "training" / "advertised_salaries.csv"     # from real job ads in Pakistan (SkillzDunya, CC BY 4.0)
LEARNED = Path("data/learned/slip_model.npz")          # the same network after the user's corrections (src/learning.py)
KINDS = ["other", "taxable", "gross", "net", "tax"]
HASHED, HIDDEN, SURE = 2048, 48, 0.6
SLIPS, ROUNDS, RATE = 6000, 6, 0.002
REMINDER, REPEAT = 1500, 40                            # when it learns from a mistake: made-up slips to not forget the rest, and weight of the mistake


# ---------- What the network sees ----------

def rows(text):
    """[(label, amount, line)] for every label with an amount beside it, or below it."""
    lines = [line for line in text.splitlines() if line.strip()]
    ytd, found = _ytd_column(lines), []
    waiting = ""
    for line in lines:
        label, beside, any_label = waiting, [], False

        def close():
            values = [v for i, v in enumerate(beside) if not (ytd is not None and len(beside) > 1 and i == ytd)]
            if label and values:
                found.append((label, values[0], line))
        for cell in _cells(line):
            letters = re.sub(r"\s+", " ", AMOUNT.sub(" ", cell)).strip(" :.-/")
            letters = re.sub(r"(?i)^(?:rs|pkr)$", "", letters)
            if re.search(r"[^\W\d_]{2,}", letters):
                close()
                label, beside, any_label = letters[:60], [], True
            if NOTHING.match(cell):
                beside.append(0)
            elif amount := _amount(cell):
                beside.append(amount[0])
        close()
        waiting = label if any_label and not beside and len(line) < 40 else ""
    return [r for r in found if not TOTAL_TO_DATE.search(r[0])]


def _groups(label):
    text = " " + re.sub(r"[^\w]+", " ", label.lower()).strip() + " "
    return [text[i:i + n] for n in (2, 3, 4) for i in range(len(text) - n + 1)] + [f"word {w}" for w in text.split()]


def features(found):
    """One line of numbers for each row of a slip: its label, and how its amount compares with the others."""
    x = np.zeros((len(found), HASHED + 6), np.float32)
    top = max([a for _, a, _ in found] + [1])
    for n, (label, amount, _) in enumerate(found):
        for group in _groups(label):
            x[n, zlib.crc32(group.encode()) % HASHED] += 1
        x[n, :HASHED] /= np.linalg.norm(x[n, :HASHED]) or 1
        x[n, HASHED:] = (amount / top, amount == top, amount == 0, n / len(found), amount < 1000, np.log10(amount + 1) / 8)
    return x


def _forward(x, w):
    hidden = np.maximum(0, x @ w["w1"] + w["b1"])
    scores = hidden @ w["w2"] + w["b2"]
    scores = np.exp(scores - scores.max(1, keepdims=True))
    return hidden, scores / scores.sum(1, keepdims=True)


@lru_cache
def _weights():
    with np.load(LEARNED if LEARNED.exists() else MODEL) as f:
        return {name: f[name].astype(np.float32) for name in f.files}


def kinds_of(pairs, weights=None):
    """The kind of each (label, amount), or None where the network is not sure."""
    sure = _forward(features([(*pair[:2], "") for pair in pairs]), weights or _weights())[1]
    return [KINDS[int(p.argmax())] if p.max() >= SURE else None for p in sure]


def pay_in(pairs, weights=None):
    """(salary, tax) that the network alone finds in rows of (label, amount)."""
    found = _pick([(*pair[:2], "") for pair in pairs], weights or _weights())
    pay = found.get("taxable") or found.get("gross") or (None,)
    return pay[0], found.get("tax", (None,))[0]


def read(text):
    """{"taxable"|"gross"|"net"|"tax": (amount, label, line)} for what the network is sure of."""
    return _pick(rows(text), _weights())


def _pick(found, weights):
    if not found:
        return {}
    sure, result = _forward(features(found), weights)[1], {}
    for k, kind in enumerate(KINDS[1:], 1):
        best = int(sure[:, k].argmax())
        if sure[best, k] >= SURE and (kind == "tax" or found[best][1] >= 1000):
            result[kind] = (found[best][1], found[best][0], found[best][2])
    return result


# ---------- Made-up slips to learn from ----------

LABELS = {
    "gross": ["Gross Salary", "Gross Pay", "Total Earnings", "Gross Earnings", "Total Salary", "Gross Monthly Salary", "Total Gross", "Gross Amount", "Gross Income",
              "Total Pay and Allowances", "Total Emoluments", "Salary Before Deductions", "Total Remuneration", "Kul Tankhwah", "Monthly Gross", "Gross Total", "کل تنخواہ"],
    "taxable": ["Taxable Salary", "Taxable Income", "Taxable Pay", "Taxable Gross", "Salary Subject to Tax", "Total Taxable Salary", "Taxable Amount", "Taxable Earnings"],
    "net": ["Net Salary", "Net Pay", "Take Home Pay", "Net Amount Payable", "Net Payable", "Amount Transferred to Bank", "Net Salary Paid", "Total Net Pay", "Salary Credited",
            "In Hand Salary", "Net Take Home", "Payable Amount", "صافی تنخواہ"],
    "tax": ["Income Tax", "Withholding Tax", "Tax Deducted", "I. Tax", "W.H. Tax", "WHT", "Income Tax Deduction", "Tax u/s 149", "Income Tax Deducted at Source", "Salary Tax",
            "Income Tax Withheld", "Tax on Salary", "Inc. Tax", "Tax", "Less: Income Tax", "ITax", "انکم ٹیکس"],
}
EARNINGS = ["Basic Salary", "Basic Pay", "House Rent Allowance", "House Rent", "Medical Allowance", "Utilities", "Conveyance Allowance", "Special Allowance", "Overtime", "Fuel Allowance",
            "Arrears", "Bonus", "Performance Pay", "Mobile Allowance", "Cost of Living Allowance", "Leave Encashment", "Adhoc Relief", "Exempt Medical", "Tax Exempt Allowance"]
TAKEN = ["EOBI", "Provident Fund", "Loan Recovery", "Advance Salary", "Union Fund", "Group Insurance", "Late Deduction", "Lunch Deduction", "Professional Tax", "Welfare Fund", "PF Contribution",
         "Security Deposit", "Salary Advance Recovery", "Absent Deduction", "Health Insurance"]
NOISE = ["Employee No", "Days Worked", "Bank Account", "Leave Balance", "Working Days", "Grade", "Cost Centre", "PF Balance", "Tax Year", "Tax Credit", "Loan Balance", "Income Tax Slab Limit",
         "Rebate on Tax", "Sales Tax"]
ALIKE = {"I": "l1", "l": "1I", "o": "0c", "O": "0", "S": "5", "s": "5", "m": "rn", "a": "o", "e": "c", "t": "f", "x": "k", "G": "6C", "B": "8", "i": "l", "n": "r", "r": "n", "y": "v", "T": "7I"}


def misread(text, share, rng):
    """The mistakes of reading a poor photo: letters that look alike, lost letters and lost or extra spaces."""
    out = []
    for c in text:
        p = rng.random()
        if p < share:
            out.append(rng.choice([rng.choice(ALIKE[c]) if len(ALIKE.get(c, "")) != 2 or c != "m" else "rn", ""]) if c in ALIKE else "" if c == " " or p < share / 3 else c)
        else:
            out.append(c + (" " if p > 1 - share / 4 else ""))
    return "".join(out).strip() or text


def _case(label, rng):
    return rng.choice([label, label, label.upper(), label.lower(), label.replace("Salary", "Sal.").replace("Deduction", "Ded.").replace("Allowance", "Allow.")])


@lru_cache
def advertised():
    """[(job, lowest salary, highest salary)] from the job ads."""
    with ADVERTISED.open(encoding="utf-8", newline="") as f:
        return [(r["job"], int(r["low"]), int(r["high"])) for r in csv.DictReader(f)]


def make_slip(rng, labels=LABELS, clean=False):
    """(text, {kind: amount}) of a made-up slip. clean: without reading mistakes."""
    money = lambda n: rng.choice([f"{n:,}", f"{n:,}", f"{n:,}.00", f"Rs {n:,}", f"Rs. {n:,}/-", str(n), f"PKR {n:,}"])
    job, low, high = rng.choice(advertised())
    basic = rng.randrange(20, 700) * 1000 if rng.random() < .5 else round(rng.uniform(low, high) / 100) * 100         # half of them have the pay of a real job
    pay = [(rng.choice(EARNINGS[:2]), basic)] + [(e, max(1, round(basic * rng.uniform(.02, .5), -2) // 1)) for e in rng.sample(EARNINGS[2:], rng.randint(0, 5))]
    pay = [(e, int(a)) for e, a in pay]
    gross = sum(a for _, a in pay)
    tax = 0 if rng.random() < .12 else int(gross * rng.uniform(.002, .3))
    cuts = [(c, rng.randrange(1, 60) * 100) for c in rng.sample(TAKEN, rng.randint(0, 4))]
    answer, share = {"tax": tax}, 0 if clean else rng.choice([0, 0, .04, .08, .14])
    top, bottom = list(pay), [(rng.choice(labels["tax"]), tax), *cuts]
    rng.shuffle(bottom)
    net = gross - tax - sum(a for _, a in cuts)
    if rng.random() < .9:
        top.append((rng.choice(labels["gross"]), gross))
        answer["gross"] = gross
    if rng.random() < .25:
        answer["taxable"] = int(gross * rng.uniform(.7, .99))
        top.append((rng.choice(labels["taxable"]), answer["taxable"]))
    if rng.random() < .6:
        bottom.append((rng.choice(["Total Deductions", "Deductions", "Total Deduction", "Less Deductions"]), gross - net))
    if rng.random() < .8:
        bottom.append((rng.choice(labels["net"]), net))
        answer["net"] = net
    extra = [(n, rng.randrange(1, 40000)) for n in rng.sample(NOISE, rng.randint(0, 3))]
    show = lambda label: misread(_case(label, rng), share, rng)
    layout, value = rng.random(), lambda a: rng.choice(["Nil", "-", "0"]) if a == 0 else money(a)
    if layout < .3:                                                               # earnings and deductions side by side
        wide = max(len(top), len(bottom))
        lines = [" | ".join([*([show(top[i][0]), value(top[i][1])] if i < len(top) else ["", ""]), *([show(bottom[i][0]), value(bottom[i][1])] if i < len(bottom) else [])]) for i in range(wide)]
    elif layout < .4:                                                             # the amount on the line below
        lines = [part for label, a in top + bottom for part in (show(label), value(a))]
    else:
        join = rng.choice([" | ", " | ", ": ", "  "])
        lines = [show(label) + join + value(a) for label, a in top + bottom]
    lines = [f"{show(n)} | {a}" for n, a in extra[:1]] + lines + [f"{show(n)} | {a}" for n, a in extra[1:]]
    if rng.random() < .5:
        lines = [f"{show('Designation')} | {misread(job, share, rng)}", *lines]
    return "\n".join(lines), answer


def _examples(slips):
    """The rows of many slips with the right kind for each. A row is right when its amount is; two kinds with one amount are left out."""
    xs, ys = [], []
    for text, answer, names in slips:
        found = rows(text)
        if not found:
            continue
        kinds = []
        for label, amount, _ in found:
            same = [k for k, a in answer.items() if a == amount]
            kinds.append(KINDS.index(same[0]) if len(same) == 1 and (amount or names(label)) else 0 if not same else -1)
        keep = [i for i, k in enumerate(kinds) if k >= 0]
        xs.append(features(found)[keep])
        ys += [kinds[i] for i in keep]
    return np.concatenate(xs), np.array(ys)


def train(slips=SLIPS, seed=7, labels=LABELS, path=None):
    """One hidden layer, trained with Adam."""
    rng, dice = random.Random(seed), np.random.default_rng(seed)
    taxlike = lambda label: "t" in label.lower() and "eobi" not in label.lower()
    x, y = _examples([(*make_slip(rng, labels), taxlike) for _ in range(slips)])
    size = x.shape[1]
    w = {"w1": dice.normal(0, (2 / size) ** .5 * 4, (size, HIDDEN)), "b1": np.zeros(HIDDEN), "w2": dice.normal(0, .2, (HIDDEN, len(KINDS))), "b2": np.zeros(len(KINDS))}
    w = _fit({k: v.astype(np.float32) for k, v in w.items()}, x, y, ROUNDS, RATE, dice)
    if path:
        np.savez_compressed(path, **{k: a.astype(np.float16) for k, a in w.items()})
    return w


def tune(corrected, seed=11):
    """The trained network after some more training on slips it read wrongly: [([(label, amount)], [kind number or -1])]."""
    rng, dice = random.Random(seed), np.random.default_rng(seed)
    x, y = _examples([(*make_slip(rng), lambda label: "t" in label.lower()) for _ in range(REMINDER)])
    xs, ys = [x], [y]
    for pairs, kinds in corrected:
        keep = [i for i, k in enumerate(kinds) if k >= 0]
        xs += [features([(*pair, "") for pair in pairs])[keep]] * REPEAT
        ys += [np.array(kinds)[keep]] * REPEAT
    with np.load(MODEL) as f:
        start = {name: f[name].astype(np.float32) for name in f.files}
    return _fit(start, np.concatenate(xs), np.concatenate(ys), 3, RATE / 2, dice)


def _fit(w, x, y, rounds, rate, dice):
    m, v, step = {k: np.zeros_like(a) for k, a in w.items()}, {k: np.zeros_like(a) for k, a in w.items()}, 0
    for _ in range(rounds):
        order = dice.permutation(len(x))
        for start in range(0, len(x), 128):
            batch, step = order[start:start + 128], step + 1
            hidden, p = _forward(x[batch], w)
            p[np.arange(len(batch)), y[batch]] -= 1
            p /= len(batch)
            back = (p @ w["w2"].T) * (hidden > 0)
            slope = {"w2": hidden.T @ p, "b2": p.sum(0), "w1": x[batch].T @ back, "b1": back.sum(0)}
            for k in w:
                m[k], v[k] = .9 * m[k] + .1 * slope[k], .999 * v[k] + .001 * slope[k] ** 2
                w[k] -= rate * (m[k] / (1 - .9 ** step)) / (np.sqrt(v[k] / (1 - .999 ** step)) + 1e-8)
    return w


if __name__ == "__main__":
    train(path=MODEL)
    print(f"Saved {MODEL} ({MODEL.stat().st_size / 1024:.0f} KB)")
