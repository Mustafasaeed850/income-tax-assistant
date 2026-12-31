"""Collects what the search model learns from. Runs with the app's own Python:

    python -m training.data            writes training/work/data.json (downloads the Ordinance questions, 3 MB, the first time)

What it learns from (none of it is in evaluation/):
- data/training/questions.txt: questions written for this app, each with the passages of its topic
- src/sections.py: short explanations of 17 sections in three languages, each with the passage it rests on
- the Ordinance itself: the title of a section with the text of that section
- data/training/fbr_questions.txt: Roman Urdu questions from an open dataset about FBR (MIT), used like the first ones
- the open dataset tax_ordinance_2024_qa_dataset: questions about Pakistan's Ordinance, each joined here with the passage its answer comes from
- data/training/iris_faqs.pdf: FBR's own questions and answers about its website Iris
"""
import json
import random
import re
from collections import Counter
from pathlib import Path

from src import local_mode, retrieval, sections

DATASET = dict(repo_id="HolyMorphsim/tax_ordinance_2024_qa_dataset", repo_type="dataset", revision="7b244ed3a2cf50bb6af301866d0c387a0027e007")
FAQS = Path("data/training/iris_faqs.pdf")        # https://e.fbr.gov.pk/SOP/IRIS/Iris_FAQs.pdf
WORK = Path("training/work")                     # not in git
VAGUE = re.compile(r"(?i)\b(?:provided|given|this|the) (?:document|context|text|passage|excerpt)|as described in|chapter")
HELD_OUT = 0.2                                   # of the questions, to choose when to stop


def _threes(text):
    words = re.findall(r"[a-z0-9]+", text.lower())
    return set(zip(words, words[1:], words[2:]))


def ordinance_questions():
    """{part of the dataset: [(question, passage, section)]}. The dataset does not say where an answer comes from, so it is found by the
    groups of three words that the answer shares with a passage. Questions without a clear passage are left out."""
    import pandas as pd
    from huggingface_hub import hf_hub_download
    chunks, places, found = retrieval.load_chunks(), {}, {}
    for i, c in enumerate(chunks):
        for three in _threes(c["text"]):
            places.setdefault(three, []).append(i)
    for part in ("train", "dev", "test"):
        rows = pd.read_parquet(hf_hub_download(filename=f"data/{part}-00000-of-00001.parquet", **DATASET))
        found[part] = []
        for question, answer in zip(rows["Question"], rows["Answer"]):
            threes, points = _threes(answer) | _threes(question), Counter()
            for three in threes:
                if len(at := places.get(three, ())) < 60:                          # the words of many passages say little
                    for i in at:
                        points[i] += len(at) ** -.5
            if len(threes) < 12 or not points or VAGUE.search(question):
                continue
            best, most = points.most_common(1)[0]
            section, named = chunks[best]["section"], re.search(r"(?i)section (\d+[A-Z]*)", question)
            second = max((n for i, n in points.items() if chunks[i]["section"] != section), default=0)
            shared = len(threes & _threes(chunks[best]["text"])) / len(threes)
            if shared >= .2 and most >= 1.3 * second and (not named or section.startswith(f"Section {named[1]}.")):
                found[part].append((re.sub(r"\*\*|\s+", " ", question).strip(), chunks[best]["text"], section))
    return found


def faqs():
    """[(question, answer, question)] from FBR's own list about Iris."""
    import pymupdf
    lines = [re.sub(r"\s+", " ", line).strip() for page in pymupdf.open(FAQS) for line in page.get_text().splitlines()]
    found = []
    for line in filter(None, lines):
        if line.endswith("?") and line[0].isupper():
            found.append((line, []))
        elif found:
            found[-1][1].append(line)
    return [(q, " ".join(answer), q) for q, answer in found if len(" ".join(answer)) > 40]


def titles():
    """[(title, text of the section, section)]"""
    found = []
    for c in retrieval.load_chunks():
        title = re.sub(r"^(?:Section )?\d*[A-Z]*\.?\s*", "", c["section"].split(" – ")[-1]).strip()
        if len(title.split()) >= 2:
            found.append((title, c["text"].split("\n", 1)[-1], c["section"]))
    return found


def topic_passages(topic):
    query, places = local_mode.TOPICS[topic]
    ranked = [c for c in retrieval.search_bm25(query, len(retrieval.load_chunks())) if c["section"].startswith(tuple(places))]
    first = [next((c for c in ranked if c["section"].startswith(place)), None) for place in places]
    return list({c["chunk_id"]: c["text"] for c in first + ranked[:2] if c}.values())


def explanations():
    found = []
    for number, points in sections.EXPLAINED.items():
        for words, *texts in points:
            passage = next((c["text"] for c in sections.chunks(number) if sections.find_words(words[0], c["text"])), None)
            found += [(text, passage, number) for text in texts if passage]
    return found


def rules():
    """The questions in evaluation/, only to score the finished model."""
    return [{"question": q["question"], "language": q["language"], "sections": q["expected_sections"]}
            for name in ("test_set", "fresh_set", "final_set") for q in json.loads(Path(f"evaluation/{name}.json").read_text(encoding="utf-8")) if q["type"] == "rules"]


def collect():
    WORK.mkdir(parents=True, exist_ok=True)
    with_places = lambda path: [{"question": q, "topic": topic, "sections": local_mode.TOPICS[topic][1]} for topic, _, q in local_mode.read_questions(path) if topic in local_mode.TOPICS]
    asked, law = with_places(local_mode.QUESTIONS), ordinance_questions()
    random.Random(5).shuffle(asked)
    cut = int(len(asked) * HELD_OUT)
    data = {"questions": asked[cut:] + with_places(local_mode.FBR_QUESTIONS), "held_out": asked[:cut], "passages": {t: topic_passages(t) for t in local_mode.TOPICS}, "explanations": explanations(),
            "titles": titles(), "law": law["train"] + law["dev"], "law_test": law["test"], "faqs": faqs(), "chunks": [{"text": c["text"], "section": c["section"]} for c in retrieval.load_chunks()], "test": rules()}
    (WORK / "data.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    print({name: len(rows) for name, rows in data.items()})


if __name__ == "__main__":
    collect()
