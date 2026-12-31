"""The gold answers must agree with the calculator and point at sections that exist."""
import json
from collections import Counter

import pytest

from evaluation.run_evaluation import has_figures
from src.retrieval import load_chunks
from src.tax_calculator import calculate_tax

ROWS = json.load(open("evaluation/test_set.json", encoding="utf-8"))
SECTIONS = {c["section"] for c in load_chunks()}
# yearly salary for each question, typed in separately from the gold tax
INCOME = {"C01": 1_200_000, "C02": 1_800_000, "C03": 2_400_000, "C04": 3_000_000, "C05": 4_200_000, "C06": 5_000_000,
          "C07": 6_000_000, "C08": 6_000_000, "C09": 540_000, "C10": 8_000_000, "C11": 12_000_000, "C12": 12_000_000,
          "C13": 10_000_000, "C14": 3_600_000, "C15": 2_700_000, "C16": 2_100_000, "C17": 960_000, "C18": 2_400_000,
          "C19": 3_600_000, "C20": 3_000_000, "C21": 1_440_000, "C22": 1_800_000, "C23": 6_000_000, "C24": 3_600_000,
          "C25": 600_000, "B01": 2_400_000, "B02": 1_200_000}


def test_size_and_mix():
    assert len(ROWS) == 60 and len({r["question"] for r in ROWS}) == 60
    assert Counter(r["type"] for r in ROWS) == {"calculation": 25, "rules": 22, "out_of_scope": 6, "missing_detail": 5, "both": 2}
    assert {r["id"] for r in ROWS if "expected_tax" in r} == set(INCOME)


@pytest.mark.parametrize("row", [r for r in ROWS if "expected_tax" in r], ids=lambda r: r["id"])
def test_hand_worked_tax_matches_the_calculator(row):
    for gold in row["expected_tax"]:
        assert calculate_tax(INCOME[row["id"]], gold["tax_year"]).total_tax == gold["total_tax"]


@pytest.mark.parametrize("row", [r for r in ROWS if "expected_sections" in r], ids=lambda r: r["id"])
def test_gold_sections_exist(row):
    for wanted in row["expected_sections"]:
        assert any(s.startswith(wanted) for s in SECTIONS), wanted


def test_no_tax_in_words_is_not_marked_wrong():
    row = {"expected_tax": [{"tax_year": 2027, "total_tax": 0}]}
    assert has_figures("You do not owe any income tax.", row)
    assert not has_figures("You do not owe any income tax.", {"expected_tax": [{"tax_year": 2027, "total_tax": 6000}]})
