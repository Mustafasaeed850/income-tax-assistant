"""Collects what the search model learns from. Runs with the app's own Python:

    python -m training.data            writes training/work/data.json (downloads Belebele, 5 MB, the first time)

What it learns from (none of it is in evaluation/):
- data/training/questions.txt: questions written for this app, each with the passages of its topic
- src/sections.py: short explanations of 17 sections in three languages, each with the passage it rests on
- the Ordinance itself: the title of a section with the text of that section
- Belebele (Meta, CC BY-SA 4.0): the same questions in English, Urdu and Roman Urdu, each with an English passage
"""
import json
import random
import re
from pathlib import Path

from src import local_mode, retrieval, sections

DATASET = dict(repo_id="facebook/belebele", repo_type="dataset", revision="c8e56b6fb6e58e7000e648ffb8828375ac7c059b")
WORK = Path("training/work")                     # not in git
HELD_OUT = 0.2                                   # of the questions, to choose when to stop


def belebele():
    from huggingface_hub import hf_hub_download
    rows = {}
    for language in ("eng_Latn", "urd_Arab", "urd_Latn"):
        for line in Path(hf_hub_download(filename=f"data/{language}.jsonl", **DATASET)).read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            rows.setdefault((r["link"], r["question_number"]), {})[language] = r
    # the question alone is often vague ("Which of these is true?"), so the right answer goes with it
    return [(f"{r[language]['question']} {r[language]['mc_answer' + str(r[language]['correct_answer_num'])]}", r["eng_Latn"]["flores_passage"], key[0])
            for key, r in sorted(rows.items()) if len(r) == 3 for language in sorted(r)]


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
    asked = [{"question": q, "topic": topic, "sections": local_mode.TOPICS[topic][1]} for topic, _, q in local_mode.read_questions() if topic in local_mode.TOPICS]
    random.Random(5).shuffle(asked)
    cut = int(len(asked) * HELD_OUT)
    data = {"questions": asked[cut:], "held_out": asked[:cut], "passages": {t: topic_passages(t) for t in local_mode.TOPICS}, "explanations": explanations(),
            "titles": titles(), "general": belebele(), "chunks": [{"text": c["text"], "section": c["section"]} for c in retrieval.load_chunks()], "test": rules()}
    (WORK / "data.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    print({name: len(rows) for name, rows in data.items()})


if __name__ == "__main__":
    collect()
