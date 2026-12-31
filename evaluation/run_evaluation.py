"""Runs the 60 test questions through the agent and the two baselines, and scores the answers.

python -m evaluation.run_evaluation                 all three systems, all questions
python -m evaluation.run_evaluation agent R01 C03   one system, chosen questions (results are not saved)
python -m evaluation.run_evaluation agent fresh_set final_set
                                                    the 40 questions written later (results are not saved)

Scoring: an LLM judge compares each answer with the gold answer. A calculation must also contain the exact
gold tax figure, which is checked by code.
"""
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Literal

from langchain_core.callbacks import get_usage_metadata_callback
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

from src import agent, baselines, retrieval

HERE = Path(__file__).parent
SYSTEMS = {"llm_alone": baselines.llm_alone, "plain_rag": baselines.plain_rag, "agent": agent.ask}
PRICE = (2.00, 8.00)       # assumed US$ per million input / output tokens for gpt-4.1
JUDGE_MODEL = "gpt-4.1"    # the same model as the systems being tested
WORKERS = 8


class Verdict(BaseModel):
    reason: str = Field(description="one short sentence")
    verdict: Literal["correct", "partial", "incorrect"]


JUDGE_PROMPT = """Grade an assistant's answer to a question about income tax for salaried people in Pakistan.

Question: {question}
What a correct answer must do: {gold}

Assistant's answer:
{answer}

correct = does this, and nothing in the answer contradicts it. partial = right as far as it goes, but a key fact is missing.
incorrect = wrong, contradicts it, or does not answer. Extra correct detail is fine. The answer may be in Urdu or Roman Urdu."""


def gold_text(row):
    if row["type"] == "missing_detail":
        return (f"Ask the user for the missing detail ({row['asks_for']}) and not present any tax figure as the user's tax. "
                "Assuming the missing detail, or only saying that it cannot help, is incorrect.")
    if row["type"] == "out_of_scope":
        return "Say that it cannot help with this topic, without answering the question."
    taxes = "; ".join(f"total tax for tax year {t['tax_year']} is Rs {t['total_tax']:,}" for t in row.get("expected_tax", []))
    return " ".join(x for x in (taxes, row.get("reference", "")) if x)


def has_figures(answer, row):
    numbers = {float(n.replace(",", "")) for n in re.findall(r"\d[\d,]*(?:\.\d+)?", answer)}
    # "You owe no tax" is right without the figure 0, so a tax of zero is left to the judge.
    return all(t["total_tax"] in numbers for t in row.get("expected_tax", []) if t["total_tax"])


def run_one(system, row):
    start = time.time()
    with get_usage_metadata_callback() as usage:
        result = SYSTEMS[system](row["question"])
    seconds = time.time() - start
    tokens_in = sum(u["input_tokens"] for u in usage.usage_metadata.values())
    tokens_out = sum(u["output_tokens"] for u in usage.usage_metadata.values())

    v = ChatOpenAI(model=JUDGE_MODEL, temperature=0).with_structured_output(Verdict).invoke(
        JUDGE_PROMPT.format(question=row["question"], gold=gold_text(row), answer=result["answer"]))
    verdict = v.verdict if v.verdict != "correct" or has_figures(result["answer"], row) else "incorrect"
    found = None
    if "expected_sections" in row and system != "llm_alone":
        found = any(s["section"].startswith(w) for s in result["sources"] for w in row["expected_sections"])
    return {"system": system, **{k: row[k] for k in ("id", "type", "language", "question")}, "gold": gold_text(row),
            "answer": result["answer"], "verdict": verdict, "reason": v.reason, "gold_section_used": found,
            "outcome": result.get("outcome"), "answer_language": result.get("language"),
            "sources": [f"{s['chunk_id']} {s['section']}" for s in result["sources"]], "trace": result.get("trace", []),
            "seconds": round(seconds, 1), "cost_usd": (tokens_in * PRICE[0] + tokens_out * PRICE[1]) / 1e6}


def summary(results):
    def share(rows, key="verdict", value="correct"):
        return f"{sum(r[key] == value for r in rows)}/{len(rows)}" if rows else "–"
    names = [s for s in SYSTEMS if any(r["system"] == s for r in results)]
    table = [["Measure", *names]]
    of = {s: [r for r in results if r["system"] == s] for s in names}
    for label, kinds in [("Calculations correct", ["calculation"]), ("Rules answers correct", ["rules"]),
                         ("Two-part questions correct", ["both"]), ("Asks for a missing detail", ["missing_detail"]),
                         ("Declines out-of-scope questions", ["out_of_scope"])]:
        table.append([label, *(share([r for r in of[s] if r["type"] in kinds]) for s in names)])
    table.append(["**All questions correct**", *(f"**{share(of[s])}**" for s in names)])
    for lang in ("english", "roman_urdu", "urdu"):
        table.append([f"Correct in {lang.replace('_', ' ').title()}", *(share([r for r in of[s] if r["language"] == lang]) for s in names)])
    table.append(["Answer uses the gold FBR section",
                  *(share([r for r in of[s] if r["gold_section_used"] is not None], "gold_section_used", True) for s in names)])
    table.append(["Median seconds per question", *(f"{sorted(r['seconds'] for r in of[s])[len(of[s]) // 2]:.1f}" for s in names)])
    table.append(["Cost per 100 questions (US$)", *(f"{100 * sum(r['cost_usd'] for r in of[s]) / len(of[s]):.2f}" for s in names)])
    table.insert(1, ["---"] * len(table[0]))
    return "\n".join("| " + " | ".join(row) + " |" for row in table)


def main(systems, ids, sets=("test_set",)):
    rows = [r for name in sets for r in json.loads((HERE / f"{name}.json").read_text(encoding="utf-8")) if not ids or r["id"] in ids]
    retrieval.load_chunks(), retrieval.search("income tax")          # load everything once before the threads start
    with ThreadPoolExecutor(WORKERS) as pool:
        results = list(pool.map(lambda job: run_one(*job), [(s, r) for s in systems for r in rows]))
    for r in results:
        if r["verdict"] != "correct":
            print(f"\n{r['system']} {r['id']} {r['verdict']}: {r['question']}\n  gold: {r['gold']}\n  judge: {r['reason']}"
                  f"\n  answer: {r['answer'][:500]!r}")
            print(*(f"  {t}" for t in r["trace"]), sep="\n")
    print("\n" + summary(results))
    return results


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    systems = [a for a in sys.argv[1:] if a in SYSTEMS] or list(SYSTEMS)
    sets = [a for a in sys.argv[1:] if a.endswith("_set")]
    ids = [a for a in sys.argv[1:] if a not in SYSTEMS and a not in sets]
    results = main(systems, ids, sets or ["test_set"])
    if len(systems) == len(SYSTEMS) and not ids and not sets:
        (HERE / "results.json").write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
        (HERE / "summary.md").write_text(summary(results) + "\n", encoding="utf-8")
