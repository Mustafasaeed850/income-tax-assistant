"""Learning from mistakes. Each correction is stored in MongoDB (src/memory.py), and then:

- a misunderstood question trains the topic model again (src/local_mode.py)
- a misread slip trains the slip network a little more (src/slip_model.py)
- a word the forms did not know is known from then on (src/fill.py)
- a wrong answer comes with the user's note when the same question is asked again (src/agent.py); the law still decides

A new model is used only if it is right about the correction and at least as good as the old one on the test questions or test photos.
"""
import json
import re
import threading
from pathlib import Path

import numpy as np

from src import local_mode, memory, slip_model
from src.file_intake import mask_private_numbers

TOPICS = ["calculation", *local_mode.TOPICS, "out_of_scope"]
REPEAT = 3             # a correction counts as much as this many training questions
PHOTOS = Path("evaluation/slip_photo_texts.json")
LARGEST = 100_000      # the largest amount of a stored slip, so that nobody's salary is stored
SMALL_WORDS = set("for the and from with this that per rs pkr rupees rupee total amount bill paid ko ke ka ki se mein main par liye diye diya kharcha kharch hai hain "
                  "monthly month mahana mahina yearly year lakh lac hazar thousand million crore کے کی کا کو میں پر لیے روپے ہے ہزار لاکھ".split())
_busy = threading.Lock()


# ---------- A question understood wrongly ----------

def _points(path):
    kinds, languages, places, _ = local_mode.score(path)
    return sum(kinds) + sum(languages) + sum(p[3] for p in places)


def _train_topics(known):
    """Trains with these corrections. True if the new model is good enough, and so is now in use."""
    learned = local_mode.LEARNED
    learned.parent.mkdir(parents=True, exist_ok=True)
    new, current = learned.with_name("candidate.npz"), learned if learned.exists() else local_mode.MODEL
    local_mode.train([(m["right"], m["language"], m["text"]) for m in known] * REPEAT, new)
    better = local_mode.understand(known[-1]["text"], new)[0] == known[-1]["right"] and _points(new) >= _points(current)
    if better:
        new.replace(learned)
    else:
        new.unlink()
    local_mode._load.cache_clear()
    return better


def learn(question, topic):
    """True if the app now understands the question. Amounts and private numbers are removed before it is stored."""
    if topic not in TOPICS:
        raise ValueError(topic)
    question = memory.without_amounts(question)
    mistake = {"text": question, "right": topic, "language": local_mode.understand(question)[2]}
    with _busy:
        better = _train_topics([m for m in memory.every("topic", learned=True) if m["text"] != question] + [mistake])
        memory.add("topic", **mistake, learned=better)
    return better


# ---------- A slip read wrongly ----------

def _kinds(rows, salary, tax):
    """What each row of a slip really is, from the figures the user confirmed. None: not known, so nothing is learned from it."""
    seen, kinds = slip_model.kinds_of(rows), []
    has_taxable = any(amount == salary and "taxable" in label.lower() for label, amount in rows)
    for (label, amount), guess in zip(rows, seen):
        if amount == salary:
            kinds.append("taxable" if "taxable" in label.lower() else "gross")
        elif amount == tax and (tax or re.search(r"(?i)tax|wht|ٹیکس", label)):
            kinds.append("tax")
        elif guess in ("tax", "taxable") or (guess == "gross" and not has_taxable):
            kinds.append("other")
        else:
            kinds.append(guess)
    return kinds


def _slip_points(weights):
    """How many salaries and taxes the network alone reads from the 90 test photos."""
    right = 0
    for photos in json.loads(PHOTOS.read_text(encoding="utf-8")).values():
        for text, salary, tax in photos:
            pay = slip_model.pay_in(slip_model.rows(text), weights)
            right += (pay[0] == salary) + (pay[1] == tax)
    return right


def _train_slips(known):
    slips = [([(label, amount) for label, amount, _ in m["right"]], [slip_model.KINDS.index(kind) if kind else -1 for *_, kind in m["right"]]) for m in known]
    new, learned = slip_model.tune(slips), slip_model.LEARNED
    if _slip_points(new) < _slip_points(slip_model._weights()):
        return False
    learned.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(learned, **{name: a.astype(np.float16) for name, a in new.items()})
    slip_model._weights.cache_clear()
    return True


def is_misread(rows, salary, tax):
    """Does the network read these rows differently from what the user confirmed, although the right figures are on the slip?"""
    amounts = [amount for _, amount in rows]
    if salary not in amounts or (tax is not None and tax not in amounts):
        return False                                  # an unreadable digit, or a figure that is not printed: no label to learn
    read = slip_model.pay_in(rows)
    return read[0] != salary or (tax is not None and read[1] != tax)


def learn_slip(rows, salary, tax):
    """rows: [(label, amount)] of the slip. True if the network now reads it right."""
    top = max(amount for _, amount in rows)
    small = lambda amount: round(amount * LARGEST / top)
    right = [[label, small(amount), kind] for (label, amount), kind in zip(rows, _kinds(rows, salary, tax))]
    scaled = [(label, amount) for label, amount, _ in right]
    mistake = {"text": " · ".join(label for label, _, kind in right if kind not in (None, "other")), "right": right}
    with _busy:
        good = _train_slips([m for m in memory.every("slip", learned=True) if m["text"] != mistake["text"]] + [mistake])
        good = good and not is_misread(scaled, small(salary), None if tax is None else small(tax))
        memory.add("slip", **mistake, learned=good)
    return good


# ---------- A word, and an answer ----------

def name_of(words):
    """What to remember of "Rs 7,500 for Ali": Ali."""
    left = [w for w in re.findall(r"[^\W\d_]{2,}", words.lower()) if w not in SMALL_WORDS]
    return " ".join(left[:4])


def learn_word(words, field):
    if name := name_of(words):
        memory.add("word", name, field)
    return name


def learn_answer(question, note, language):
    memory.add("answer", memory.without_amounts(question), mask_private_numbers(" ".join(note.split())[:300], typed=True), language)


# ---------- Forgetting ----------

def forget(mistake):
    """Removes a correction and trains again without it."""
    memory.remove(mistake)
    train, model, cache = {"topic": (_train_topics, local_mode.LEARNED, local_mode._load), "slip": (_train_slips, slip_model.LEARNED, slip_model._weights)}.get(mistake["kind"], (None,) * 3)
    if not train or not mistake["learned"]:
        return
    with _busy:
        model.unlink(missing_ok=True)
        cache.cache_clear()
        if left := memory.every(mistake["kind"], learned=True):
            train(left)
