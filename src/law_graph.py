"""A map of the Ordinance: which section refers to which. One rule is often spread over several sections, and a search for
similar words misses the ones that are worded differently. Following the references finds them."""
import re
from collections import Counter
from functools import lru_cache

import networkx as nx

from src import retrieval

_NUMBER = r"\d{1,3}+[A-Z]{0,3}+(?:\s*\(\w{1,4}\))*+"
SECTIONS = re.compile(rf"(?i:(?<!sub-)\bsections?)\s+({_NUMBER}(?:(?:\s*,\s*(?:and\s+|or\s+)?|\s+(?:and|or|to)\s+)(?:section\s+)?{_NUMBER})*+)"
                      r"(?!\s+of\s+the\s+(?!Ordinance)[\w\s,()]{0,60}?(?:Act|Ordinance,|Code|Order|Rules))")
DIVISION = re.compile(r"Division\s+([IVXL]+[A-Z]{0,2})\s+of\s+Part\s+([IVX]+)\s+of\s+the\s+First\s+Schedule")


def key(section):
    """'Section 61. Charitable donations' -> 'Section 61'; schedules keep their name."""
    m = re.match(r"Section \w+", section)
    return m[0] if m else section.split(":")[0].split(", clause")[0]


def references(text):
    for m in SECTIONS.finditer(text):
        yield from (f"Section {n}" for n in re.findall(r"\b\d{1,3}[A-Z]{0,3}\b", re.sub(r"\(\w+\)", "", m[1])))
    yield from (f"First Schedule – Part {part}, Division {division}" for division, part in DIVISION.findall(text))


@lru_cache(maxsize=2)
def _graph(chunks_file):
    chunks = [c for c in retrieval.load_chunks() if c["doc_id"] == "ordinance"]
    graph = nx.DiGraph()
    for c in chunks:
        graph.add_node(key(c["section"]), title=c["section"], page=c["page"], url=c["url"]) if key(c["section"]) not in graph else None
    links = Counter((key(c["section"]), target) for c in chunks for target in references(c["text"].split("\n", 1)[-1]))
    graph.add_edges_from((a, b, {"times": n}) for (a, b), n in links.items() if a != b and b in graph)
    return graph


def law_graph():
    return _graph(str(retrieval.CHUNKS_FILE))


def linked_sections(section):
    """The sections this one refers to and is mentioned in, the closest first."""
    graph = law_graph()
    if section not in graph:
        return []
    times = Counter()
    for a, b, n in [*graph.out_edges(section, "times"), *graph.in_edges(section, "times")]:
        times[b if a == section else a] += n
    return [name for name, _ in times.most_common()]


def follow(passages, question, k=3):
    """The k passages that fit the question best among the sections that these passages refer to."""
    graph, have = law_graph(), {p["chunk_id"] for p in passages}
    targets = {b for p in passages if p["doc_id"] == "ordinance" and key(p["section"]) in graph for b in graph.successors(key(p["section"]))}
    ranked = retrieval.search_bm25(question, k=len(retrieval.load_chunks()))
    return [c for c in ranked if c["doc_id"] == "ordinance" and key(c["section"]) in targets and c["chunk_id"] not in have][:k]


def drawing(sections, limit=6):
    """The sections and their closest links in Graphviz's language."""
    graph, lines = law_graph(), []
    sections = [s for s in dict.fromkeys(sections) if s in graph]
    shown = list(dict.fromkeys(sections + [n for s in sections for n in linked_sections(s)[:limit]]))
    for name in shown:
        title = graph.nodes[name]["title"].removeprefix(name).strip(" .")
        title = title if len(title) <= 34 else title[:34].rsplit(" ", 1)[0] + " ..."
        label = f"{name}\\n{title}".replace('"', "'")
        style = 'fillcolor="#01411C" fontcolor="#FFFFFF"' if name in sections else 'fillcolor="#EEF6F0" fontcolor="#14241A"'
        lines.append(f'"{name}" [label="{label}" {style}]')
    lines += [f'"{a}" -> "{b}"' for a, b in graph.subgraph(shown).edges if a in sections or b in sections]
    return ('digraph {rankdir=LR; bgcolor="transparent"; node [shape=box style="rounded,filled" color="#01602B" fontname="sans-serif" fontsize=11]; '
            'edge [color="#6FA085"]; ' + "; ".join(lines) + "}")
