"""Reads the 10 made-up files, compares the details with the expected ones, then asks the agent about each file.

Run:  python -m evaluation.run_file_test        (needs OPENAI_API_KEY; writes evaluation/file_results.json)
"""
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from src import agent, messages, retrieval
from src.file_intake import ocr_engine, read_pay_file

FILES = Path(__file__).parent / "files"
QUESTIONS = {"english": "Did my employer deduct the right tax?",
             "roman_urdu": "Kya meri company ne sahi tax kaata hai?",
             "urdu": "کیا میری کمپنی نے درست ٹیکس کاٹا ہے؟"}


def run_one(job):
    (name, expected), language = job
    details = read_pay_file(name, (FILES / name).read_bytes())
    fields = {k: getattr(details, k) == expected[k] for k in ("salary", "salary_period", "tax_deducted", "tax_year")}
    r = agent.ask(QUESTIONS[language], facts=details)
    difference = expected["difference"]
    if difference is None:
        start = messages.COMPARE[language]["no_tax"].format(file=name)
    else:
        kind = "same" if difference == 0 else "more" if difference > 0 else "less"
        start = messages.COMPARE[language][kind].format(difference=abs(difference), per=messages.PER[language][expected["salary_period"]])
    return {"file": name, "language": language, "fields_correct": fields, "details": vars(details),
            "answer_correct": r["answer"].startswith(start), "answer": r["answer"]}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    expected = json.loads((FILES / "expected.json").read_text(encoding="utf-8"))
    retrieval.load_chunks(), ocr_engine()
    jobs = [(item, list(QUESTIONS)[i % 3]) for i, item in enumerate(expected.items())]
    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(run_one, jobs))
    for r in results:
        wrong = [k for k, ok in r["fields_correct"].items() if not ok]
        print(f"{r['file']:26} details: {'all correct' if not wrong else 'WRONG ' + str(wrong) + str(r['details'])}   "
              f"answer ({r['language']}): {'correct' if r['answer_correct'] else 'WRONG ' + r['answer'][:200]}")
    print(f"\nDetails read correctly: {sum(all(r['fields_correct'].values()) for r in results)}/{len(results)} files; "
          f"answers correct: {sum(r['answer_correct'] for r in results)}/{len(results)}")
    (Path(__file__).parent / "file_results.json").write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
