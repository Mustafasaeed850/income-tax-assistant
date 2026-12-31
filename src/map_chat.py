"""Questions asked beside the map of the law, answered on this computer by the models of local_mode.

It adds what only the map knows to local_mode.ask: the section the user has open ("explain this section"), which sections a
section is linked to, and the words in which one section refers to another.
"""
import re

from src import law_graph, local_mode, messages, notice, retrieval, sections
from src.agent import URDU_SCRIPT

LINK = re.compile(r"(?i)\b(?:link|relat|connect|refer|mention|ta+l+u+q|jur|ju[dr]a|jod|rishta)|تعلق|جڑ|ربط|حوالہ|ذکر")
THIS = re.compile(r"(?i)\b(?:this|is|iss|yeh?)\s+(?:section|dafa|division|rule|qanoon|notice|picture|tasveer|page)\b|\b(?:this|it) (?:say|mean)|\bwhat(?:'s| is) this\b|\byeh?\s+kya\b|یہ کیا|\bis\s?k[aei]\s+(?:matlab|mutlab|maani|kya)"
                  r"|^\W*(?:explain|samjha\w*)(?:\s+(?:this|it|isay|ise|do|dein|karo|please))*\W*$|اس\s+(?:دفعہ|سیکشن|قانون|کا\s+مطلب)")
NUMBER = re.compile(r"(?<![\w,.])\d{1,3}[A-Za-z]{0,3}(?![\w,]|\.\d)")
SHOWN = 4
SHORT = 300                   # letters; a picture of a question, not of a page


def ask(question, section, history=()):
    """section: the one open on the map. The answer has the form of local_mode.ask, with "sections": what the map should show."""
    graph, text = law_graph.law_graph(), question.translate(sections.URDU_DIGITS)
    named = list(dict.fromkeys(s for n in NUMBER.findall(text) if (s := f"Section {n.upper()}") in graph))
    language = language_of(question)
    about_this = section in question or THIS.search(question)
    if LINK.search(question) and (len(named) == 2 or named and about_this and named != [section]):
        result = _between(language, *(named if len(named) == 2 else [section, *named]))
    elif LINK.search(question) and (named or about_this):
        result = _links(language, named[0] if named else section)
    elif about_this and not named:
        result = _explain(language, section)
    else:
        result = local_mode.ask(question, history)
    found = [law_graph.key(s["section"]) for s in result["sources"] if s.get("doc_id") == "ordinance"]
    return {"sections": list(dict.fromkeys(s for s in found if s in graph))} | result


def ask_picture(text, question, section, history=(), language="english"):
    """text: what a picture or file says. Its sections are the ones the question is about; without a question they are explained."""
    graph = law_graph.law_graph()
    named = [f"Section {m[1].upper()}" for m in notice.SECTION.finditer(text)] + list(law_graph.references(text))
    named = [s for s in dict.fromkeys(named) if s in graph]
    if question.strip():
        language = language_of(question)
        result = ask(question, named[0] if named else section, history)
        if result["outcome"] == "answered" or not named:
            return result
    if len(named) == 1:
        return _explain(language, named[0]) | {"sections": named}
    if named:
        first = [_passages(s)[0] for s in named[:SHOWN]]
        return _answer(language, messages.MAP_PICTURE, first, "sections in the picture", sections="\n".join(f"- {graph.nodes[s]['title']}" for s in named)) | {"sections": named[:SHOWN - 1]}
    if 0 < len(text.strip()) <= SHORT:
        return ask(" ".join(text.split()), section, history)
    return _answer(language, messages.MAP_NO_SECTIONS, [], "no section in the picture") | {"sections": [], "outcome": "not_found"}


def _answer(language, text, passages, step, **more):
    return {"language": language, "answer": text[language].format(**more), "rules_answer": text[language].format(**more), "outcome": "answered", "choices": [],
            "trace": [f"map: {step}"], "sources": [{**p, "number": i} for i, p in enumerate(passages, 1)], "passages_shown": True}


def language_of(question):
    return "urdu" if URDU_SCRIPT.search(question) else "roman_urdu" if sections.ROMAN_URDU.search(question) else "english"


def _passages(section):
    return [c for c in retrieval.load_chunks() if c["doc_id"] == "ordinance" and law_graph.key(c["section"]) == section]


def _explain(language, section):
    if number := re.fullmatch(r"Section (\w+)", section):
        return local_mode.ask({"english": "Explain section {}", "roman_urdu": "Section {} samjhao", "urdu": "سیکشن {} سمجھائیں"}[language].format(number[1]))
    everything = _passages(section)
    return _answer(language, messages.SECTION_WORDS, everything[:SHOWN], section, title=everything[0]["section"], shown=len(everything[:SHOWN]), total=len(everything))


def _links(language, section):
    graph = law_graph.law_graph()
    names = lambda found: "\n".join(f"- {graph.nodes[n]['title']}" for n in law_graph.linked_sections(section) if n in found) or "- –"
    return _answer(language, messages.MAP_LINKS, [], f"links of {section}", section=section, to=names(set(graph.successors(section))),
                   by=names(set(graph.predecessors(section)))) | {"sections": [section]}


def _between(language, a, b):
    """The passages in which one of the two sections refers to the other, with those words highlighted."""
    found = []
    for one, other in ((a, b), (b, a)):
        for passage in _passages(one):
            line = next((part for part in passage["text"].split("\n")[1:] if other in law_graph.references(part)), None)
            if line or other in law_graph.references(passage["text"].split("\n", 1)[-1]):
                found.append({**passage, "key_line": line})
    text = messages.MAP_BETWEEN if found else messages.MAP_NOT_LINKED
    return _answer(language, text, found[:SHOWN], f"{a} and {b}", a=a, b=b) | {"sections": [a, b]}
