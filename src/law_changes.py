"""What changed between two versions of the Income Tax Ordinance, section by section. No LLM is involved."""
import re
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from functools import lru_cache

from src.build_knowledge_base import RAW, ordinance_sections
from src.updates import FOLDER

INCLUDED = [("20.02.2026", RAW / "ordinance_2026-02-20.pdf"), ("30.06.2026", RAW / "ordinance_2026-06-30.pdf")]
# The parts of the law that a salaried person meets
PERSONAL = {"Section " + s for s in ("4AB 12 13 14 39 60 60D 61 63 82 111 114 114B 116 116A 118 119 147 149 151 170 174 182 182A 231AB 231B "
                                     "236C 236K 236Y").split()} | {"First Schedule – Part I, Division I", "Tenth Schedule"}
CONTEXT = 8            # words shown on each side of a change
CLOSE = 3              # changes with at most this many words between them are shown as one
MIN_LENGTH = 120       # shorter entries are the table of contents

NUMBERS = re.compile("one|two|three|four|five|six|seven|eight|nine|ten|eleven|twel|thir|fort|fif|hundred|thousand|million")      # always a real change


@dataclass
class Change:
    section: str                 # "Section 114"
    title: str
    kind: str                    # changed / new / removed
    page: int                    # in the new version; in the old one if the section was removed
    edits: list = field(default_factory=list)      # (words before, old words, new words, words after)

    @property
    def personal(self):
        return self.section in PERSONAL


def versions():
    """The two newest versions on this computer, oldest first, as (amended up to, file)."""
    downloaded = [(".".join(reversed(p.parent.name.split("-"))), p.parent / "ordinance.pdf") for p in sorted(FOLDER.glob("*/law.json"))]
    return (INCLUDED + downloaded)[-2:]


def _sections(pdf):
    found = {}
    for label, pages, text in ordinance_sections(pdf):
        if len(text) < MIN_LENGTH:
            continue
        key = m[0] if (m := re.match(r"Section \w+", label)) else label
        title, page, before = found.get(key, (label, pages[0][1], ""))
        found[key] = (title, page, f"{before} {text}")
    return found


def _words(text):
    """The words as printed. Square brackets only mark where the text was amended before."""
    return re.sub(r"[\[\]]|\s+", " ", text).split()


def _trivial(old, new):
    """A lone list marker, a plural, or one letter of a misspelt word."""
    if not old or not new:
        return bool(re.fullmatch(r"\(\w{1,4}\)", " ".join(old + new)))
    if len(old) != 1 or len(new) != 1:
        return False
    short, long = sorted((re.sub(r"\W", "", w).lower() for w in old + new), key=len)
    return (len(short) >= 5 and short.isalpha() and long.isalpha() and len(long) == len(short) + 1 and not NUMBERS.match(short)
            and any(long[:i] + long[i + 1:] == short for i in range(len(long))))


def _edits(old, new):
    plain = lambda words: [re.sub(r"\W", "", w).lower() for w in words]          # a comma or a dash is not a change
    spans = []
    for tag, a, b, c, d in SequenceMatcher(None, plain(old), plain(new), autojunk=False).get_opcodes():
        if tag == "equal" or not any(plain(old[a:b]) + plain(new[c:d])) or _trivial(old[a:b], new[c:d]):
            continue
        if spans and c - spans[-1][3] <= CLOSE and a - spans[-1][1] <= CLOSE:
            spans[-1] = (spans[-1][0], b, spans[-1][2], d)
        else:
            spans.append((a, b, c, d))
    said = lambda words: " ".join(words) if any(plain(words)) else ""          # not a full stop on its own
    return [(" ".join(new[max(0, c - CONTEXT):c]), said(old[a:b]), said(new[c:d]), " ".join(new[d:d + CONTEXT])) for a, b, c, d in spans]


@lru_cache
def compare(old_pdf, new_pdf):
    old, new = _sections(old_pdf), _sections(new_pdf)
    changes = []
    for key, (title, page, text) in new.items():
        if key not in old:
            changes.append(Change(key, title, "new", page, [("", "", " ".join(_words(text)), "")]))
        elif edits := _edits(_words(old[key][2]), _words(text)):
            changes.append(Change(key, title, "changed", page, edits))
    changes += [Change(key, title, "removed", page, [("", " ".join(_words(text)), "", "")])
                for key, (title, page, text) in old.items() if key not in new]
    return sorted(changes, key=lambda c: not c.personal)
