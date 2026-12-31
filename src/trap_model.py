"""Understands a question in the chat of the tax trap finder, on this computer: what is asked, and what each amount in it is.

Four small softmax layers were trained by training/traps.py: what is asked, in which language, what an amount is (salary, rent, Zakat...),
and whether it replaces the figure, is added to it or taken off. They read the letters and words of the question, and its meaning as the fine-tuned
search model sees it (src/search_model.py). The model never works out a figure: src/traps.py does that.
"""
import re
import zlib
from functools import lru_cache
from pathlib import Path

import numpy as np

from src import fill, local_mode, search_model
from src.agent import URDU_SCRIPT

MODEL = Path("data/training/trap_model.npz")
# What can be asked: inside (am I in a trap?), why, out (the ways out), room (how far is the next one?), lowest (tax), what_if (other amounts),
# law (the tax law in general) and aside (a greeting or another subject)
WHAT = ("salary", "bonus", "other", "zakat", "tuition", "pension", "donations")
SIZE, NEAR = 4096, 5              # places for the words around an amount; how many words on each side
MEANING = 2.0                     # weight of the search model's view against the letters, chosen by five-fold training


@lru_cache(maxsize=2000)
def _meaning(text):
    return search_model.embed("query: " + text) if search_model.available() else np.zeros(384, dtype=np.float32)


def question_features(question):
    return np.concatenate([local_mode.features(question), MEANING * _meaning(question)])


def amount_features(before, after):
    """The words on both sides of an amount: which they are, how near, and their letters."""
    vector = np.zeros(SIZE, dtype=np.float32)
    left, right = re.findall(r"\w+", before.lower())[::-1][:NEAR], re.findall(r"\w+", after.lower())[:NEAR]
    for side, words in (("<", left), (">", right)):
        for n, word in enumerate(words):
            pieces = [f"{side}{n}{word}", f"{side}{word}", word, *(f"{word}"[i:i + 4] for i in range(max(0, len(word) - 3)))]
            for piece in pieces:
                vector[zlib.crc32(piece.encode()) % SIZE] += 1 / (1 + n / 3)
    return np.concatenate([vector / (np.linalg.norm(vector) or 1), _meaning(" ".join([*left[::-1], "0", *right]))])


def amounts(question):
    """The question with its number words written as figures, and [(rupees, start, end)]."""
    text = fill._clean(question)
    return text, [(n, m.start(), m.end()) for n, m in fill._amounts(text)]


@lru_cache
def _load():
    with np.load(MODEL) as f:
        return {name: f[name] if f[name].dtype.kind == "U" else f[name].astype(np.float32) for name in f.files}


def _chances(kind, x, model):
    scores = x @ model[kind + "_weights"]
    p = np.exp(scores - scores.max())
    return p / p.sum()


def _choose(kind, x, model):
    p = _chances(kind, x, model)
    return str(model[kind][int(p.argmax())]), float(p.max())


def _different(chances):
    """The likeliest name for each amount, when no two amounts of a question may be the same thing."""
    chosen, chances = [None] * len(chances), np.array(chances)
    for _ in range(min(chances.shape)):
        amount, name = np.unravel_index(chances.argmax(), chances.shape)
        chosen[amount] = name
        chances[amount], chances[:, name] = -1, -1
    return chosen


def understand(question, model=None):
    """(what is asked, how sure from 0 to 1, language, [(what, "=", "+" or "-", rupees, "monthly", "yearly" or None)])"""
    model = model or _load()
    text, found = amounts(question)
    x = question_features(question)
    asked, sure = _choose("asked", x, model)
    language = "urdu" if URDU_SCRIPT.search(question) else _choose("language", x, model)[0]
    read, chances = [], []
    for i, (n, start, end) in enumerate(found):
        before, after = text[found[i - 1][2] if i else 0:start], text[end:found[i + 1][1] if i + 1 < len(found) else len(text)]
        beside = fill._SPLIT.split(before)[-1] + " " + fill._SPLIT.split(after)[0]          # "3 lakh monthly and rent 9 lakh": monthly is about the first one
        x = amount_features(before, after)
        chances.append(_chances("what", x, model))
        read.append((_choose("change", x, model)[0], n, fill.period_of(beside)))
    names = _different(chances) if read else []
    return asked, sure, language, [(str(model["what"][name]), *rest) for name, rest in zip(names, read) if name is not None]
