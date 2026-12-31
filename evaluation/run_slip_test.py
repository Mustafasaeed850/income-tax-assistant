"""Slip photos of bad quality, read by the app's own OCR, then by the rules, by the network and by both together (what local mode uses).
The slips are made up here, with labels that are not in the network's training data. The blur, tilt and low resolution are real image changes.

Run:  python -m evaluation.run_slip_test            (uses the text saved from the photos)
      python -m evaluation.run_slip_test --photos   (makes and reads the photos again, about 4 minutes)
"""
import io
import json
import random
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from src import slip_model, slip_rules
from src.file_intake import read_text

NEW_LABELS = {"gross": ["Gross Wages", "Total Monthly Earnings", "Gross Package", "Total Gross Pay", "Earnings Total", "Gross Salary (A)", "Total Salary & Allowances"],
              "taxable": ["Taxable Wages", "Taxable Monthly Salary"], "net": ["Net Wages", "Net Payment", "Net Disbursed", "Bank Transfer"],
              "tax": ["Tax Withheld", "Income Tax (Sec 149)", "Monthly Income Tax", "FBR Income Tax", "Tax Ded.", "Inc Tax Deducted", "With. Tax", "IT Deduction"]}
LEVELS = {"clear": (22, 0, 90), "poor": (15, 0.8, 50), "very poor": (12, 0.9, 35)}         # letter height, blur, JPEG quality
TEXTS = Path(__file__).parent / "slip_photo_texts.json"
RESULT = Path(__file__).parent / "slip_test_results.json"


def photo(text, level, rng):
    size, blur, quality = LEVELS[level]
    font, rows = ImageFont.load_default(size), [line.split(" | ") for line in text.splitlines()]
    image = Image.new("RGB", (size * 46, int(size * 2.1 * (len(rows) + 1))), "white")
    draw = ImageDraw.Draw(image)
    for y, row in enumerate(rows):
        for x, cell in enumerate(row):
            draw.text((size * (1 + x * 11.2), size * (1 + 2.1 * y)), cell, fill=(60, 60, 60), font=font)
    image = image.rotate(rng.uniform(-1, 1), fillcolor="white").filter(ImageFilter.GaussianBlur(blur))
    data = io.BytesIO()
    image.save(data, "JPEG", quality=quality)
    return data.getvalue()


def slips(count, seed):
    rng, made = random.Random(seed), []
    while len(made) < count:
        text, answer = slip_model.make_slip(rng, NEW_LABELS, clean=True)
        if ("taxable" in answer or "gross" in answer) and " | " in text:
            made.append((text, answer.get("taxable") or answer["gross"], answer["tax"]))
    return made


def read_photos(level, count=30, seed=23):
    rng = random.Random(seed)
    return [(read_text("slip.jpg", photo(text, level, rng)), salary, tax) for text, salary, tax in slips(count, seed)]


def score(jobs):
    totals = {name: {"salary": 0, "tax": 0} for name in ("rules", "network", "both")}
    for text, salary, tax in jobs:
        network = slip_model.read(text)
        pay = network.get("taxable") or network.get("gross") or (None,)
        rules, both = slip_rules.find(text), slip_rules.find(text, slip_model.read)
        for name, found in (("rules", (rules["salary"], rules["tax"])), ("network", (pay[0], network.get("tax", (None,))[0])), ("both", (both["salary"], both["tax"]))):
            totals[name]["salary"] += found[0] == salary
            totals[name]["tax"] += found[1] == tax
    return {"slips": len(jobs), **totals}


if __name__ == "__main__":
    if "--photos" in sys.argv:
        with ProcessPoolExecutor(3) as pool:
            TEXTS.write_text(json.dumps(dict(zip(LEVELS, pool.map(read_photos, LEVELS))), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    results = {level: score(jobs) for level, jobs in json.loads(TEXTS.read_text(encoding="utf-8")).items()}
    RESULT.write_text(json.dumps(results, indent=1) + "\n", encoding="utf-8")
    for level, r in results.items():
        print(f"{level:10}", *(f"{name}: salary {r[name]['salary']}/{r['slips']}, tax {r[name]['tax']}/{r['slips']}" for name in ("rules", "network", "both")), sep="   ")
