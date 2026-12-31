"""The search model in the app on the 62 rule questions in evaluation/, with and without the English words of the glossary.

Run:  python -m evaluation.run_search_test        (training/finetune.py scores the model before and after the fine-tuning)
"""
import json
from pathlib import Path

from src import local_mode, retrieval, search_model


def questions():
    return [q for name in ("test_set", "fresh_set", "final_set") for q in json.loads(Path(f"evaluation/{name}.json").read_text(encoding="utf-8")) if q["type"] == "rules"]


if __name__ == "__main__":
    asked = questions()
    for name, find in (("keywords", retrieval.search_bm25), ("search model", search_model.search), ("search model with glossary", local_mode.by_meaning)):
        hits = [(q["language"], [c["section"].startswith(tuple(q["expected_sections"])) for c in find(q["question"], 8)]) for q in asked]
        for language in ("all", "english", "roman_urdu", "urdu"):
            rows = [h for spoken, h in hits if language in ("all", spoken)]
            print(f"{name:27} {language:11} first 3: {sum(any(h[:3]) for h in rows)}/{len(rows)}   first 8: {sum(map(any, rows))}/{len(rows)}")
