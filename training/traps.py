"""Trains the model of the trap finder's chat (src/trap_model.py) on data/training/trap_questions.txt. Runs with the app's own Python:

    python -m training.traps              trains it and saves data/training/trap_model.npz
    python -m training.traps test         scores the saved model on evaluation/trap_questions.txt, which it never saw
"""
import random
import re
import sys
from pathlib import Path

import numpy as np

from src import local_mode, trap_model as model

QUESTIONS, TEST = Path("data/training/trap_questions.txt"), Path("evaluation/trap_questions.txt")
MARK = re.compile(r"<(\w+)([+-]?) ([^>]+)>")
LANGUAGES = {"e": "english", "r": "roman_urdu", "u": "urdu"}
VARIANTS = 3
REAL = 3                          # a written question counts as much as this many built ones
AMOUNTS = {"e": ["40,000", "1.5 lakh", "250000", "3 lakh", "1 million", "75,000"], "r": ["40 hazar", "1.5 lakh", "250000", "3 lakh", "dhai lakh", "75000"],
           "u": ["40 ہزار", "1.5 لاکھ", "250000", "3 لاکھ", "75 ہزار"]}


def read(path):
    """[(what is asked, language, question with its amounts marked)]"""
    asked, found = None, []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("["):
            asked = line.strip("[]")
        elif line and not line.startswith("#"):
            found.append((asked, line[0], line[2:]))
    return found


def marked(question):
    """(the plain question, [(what, change, the words before, the words after)]); the words end at the next amount."""
    marks = list(MARK.finditer(question))
    around = [(m[1], m[2] or "=", question[marks[i - 1].end() if i else 0:m.start()], question[m.end():marks[i + 1].start() if i + 1 < len(marks) else len(question)])
              for i, m in enumerate(marks)]
    return MARK.sub(lambda m: m[3], question), around


# Words for each amount and ways to say that it changes, combined into short training sentences: e = English, r = Roman Urdu, u = Urdu script.
NAMES = {"salary": {"e": "salary|pay|my monthly pay|wage|basic salary", "r": "salary|tankhwah|tankhuwa|pay|meri mahana salary", "u": "تنخواہ|میری تنخواہ|ماہانہ تنخواہ"},
         "bonus": {"e": "bonus|yearly bonus|performance bonus", "r": "bonus|salana bonus|eidi bonus", "u": "بونس|سالانہ بونس"},
         "other": {"e": "rent|rental income|business income|shop income|side income|income from my house|other income", "r": "rent|kiraya|dukan ki income|karobar ki amdani|makaan ka kiraya|side income|doosri income", "u": "کرایہ|مکان کا کرایہ|دکان کی آمدنی|کاروبار کی آمدنی|دوسری آمدنی"},
         "zakat": {"e": "zakat|my zakat", "r": "zakat|meri zakat", "u": "زکوٰۃ|میری زکوٰۃ"},
         "tuition": {"e": "school fees|tuition fee|children's fees|university fee", "r": "school fees|bachon ki fees|tuition fee|college ki fees", "u": "اسکول کی فیس|بچوں کی فیس|ٹیوشن فیس"},
         "pension": {"e": "pension fund|voluntary pension payment", "r": "pension fund|pension mein jama", "u": "پنشن فنڈ|پنشن میں رقم"},
         "donations": {"e": "donation|charity|donations", "r": "donation|khairat|atiya", "u": "عطیہ|خیرات|عطیات"}}
SAID = {"=": {"e": "{w} {a}|my {w} is {a}|if {w} becomes {a}|{a} {w}|{a} of {w}|{a} from {w}|what if the {w} is {a}", "r": "{w} {a}|{w} {a} hai|agar {w} {a} ho jaye|{a} {w}|{w} se {a} milte hain|{a} {w} dun to", "u": "{w} {a}|{w} {a} ہے|اگر {w} {a} ہو جائے|{a} {w}|{w} سے {a} ملتے ہیں"},
        "+": {"e": "{w} goes up by {a}|{a} more {w}|if {w} increases by {a}|{w} rises {a}|extra {a} in {w}", "r": "{w} {a} barh jaye|{w} {a} aur barhe|{a} aur {w} mile|{w} mein {a} ka izafa", "u": "{w} {a} بڑھ جائے|{w} {a} اور بڑھے|{w} میں {a} کا اضافہ"},
        "-": {"e": "{w} falls by {a}|{w} is cut by {a}|{a} less {w}|if {w} drops {a}", "r": "{w} {a} kam ho jaye|{w} mein {a} ki kami|{w} {a} ghat jaye", "u": "{w} {a} کم ہو جائے|{w} میں {a} کی کمی|{w} {a} گھٹ جائے"}}


def built(n=700):
    """Sentences with one or two amounts, put together from the words above."""
    rng = random.Random(3)

    def part(language, change):
        what = rng.choice(list(NAMES))
        return rng.choice(SAID[change][language].split("|")).format(w=rng.choice(NAMES[what][language].split("|")), a=f"<{what}{change.strip('=')} 0>")
    join = {"e": " and ", "r": " aur ", "u": " اور "}
    return [("what_if", language, join[language].join(part(language, rng.choice("==+-")) for _ in range(rng.choice((1, 1, 2)))))
            for language in rng.choices("eru", k=n)]


def law_questions():
    """Questions about the law in general, greetings and other subjects, from the training questions of the topic model."""
    skip = {"calculation", "chat", "out_of_scope", "surcharge"}
    known = local_mode.read_questions()
    law = random.Random(1).sample([q for q in known if q[0] not in skip], 90)
    return [("law", language[0], q) for _, language, q in law] + [("aside", language[0], q) for topic, language, q in known if topic in ("chat", "out_of_scope")]


def examples(questions, rng):
    """The same questions with other amounts, so that the size of an amount teaches nothing."""
    return [(asked, language, MARK.sub(lambda m: f"<{m[1]}{m[2]} {rng.choice(AMOUNTS[language])}>", q) if n else q)
            for asked, language, q in questions for n in range(VARIANTS if "<" in q else 1)]


def fit(questions):
    data = examples(questions, random.Random(0))
    x = np.array([model.question_features(marked(q)[0]) for _, _, q in data])
    asked, asked_weights = local_mode.fit(x, [a for a, _, _ in data])
    latin = [i for i, (_, language, _) in enumerate(data) if language != "u"]                   # Urdu script needs no model
    language, language_weights = local_mode.fit(x[latin], [LANGUAGES[data[i][1]] for i in latin])
    around = [a for _, _, q in questions * REAL + built() for a in marked(q)[1]]
    x = np.array([model.amount_features(before, after) for _, _, before, after in around])
    what, what_weights = local_mode.fit(x, [a[0] for a in around])
    change, change_weights = local_mode.fit(x, [a[1] for a in around])
    return {"asked": np.array(asked), "asked_weights": asked_weights, "language": np.array(language), "language_weights": language_weights, "what": np.array(what), "what_weights": what_weights,
            "change": np.array(change), "change_weights": change_weights}


def score(questions, trained, show=False):
    """(questions understood, languages right, questions, amounts with the right name and change, amounts)"""
    right = spoken = amounts = named = 0
    for asked, language, q in questions:
        plain, around = marked(q)
        got, sure, said, found = model.understand(plain, trained)
        want = [(what, change) for what, change, *_ in around]
        have = [(what, change) for what, change, *_ in found]
        right, spoken, amounts, named = right + (got == asked), spoken + (said == LANGUAGES[language]), amounts + len(want), named + sum(a == b for a, b in zip(want, have))
        if show and (got != asked or want != have):
            print(f"  {plain}\n     wanted {asked} {want}, got {got} ({sure:.0%}) {have}")
    return right, spoken, len(questions), named, amounts


def five_fold(questions):
    order = random.Random(2).sample(questions, len(questions))
    return np.sum([score(order[n::5], fit([q for i, q in enumerate(order) if i % 5 != n])) for n in range(5)], axis=0)


if __name__ == "__main__":
    if "test" in sys.argv:
        print("understood {0}/{2}, language {1}/{2}, amounts {3}/{4}".format(*score(read(TEST), model._load(), show=True)))
    else:
        questions = read(QUESTIONS) + law_questions()
        print("five-fold on the training questions: understood {0}/{2}, language {1}/{2}, amounts {3}/{4}".format(*five_fold(questions)))
        trained = fit(questions)
        np.savez_compressed(model.MODEL, **{n: a if a.dtype.kind == "U" else a.astype(np.float16) for n, a in trained.items()})
        print(f"saved {model.MODEL}, {model.MODEL.stat().st_size // 1024} KB")
