"""Filling a form from a sentence or the text of a photo."""
import pytest

from src import fill

BUDGET = {"salary", "goal", "home", "food", "bills", "transport", "health", "family", "tuition", "zakat", "donations", "pension"}


@pytest.mark.parametrize("text,expected", [
    ("Salary 2 lakh, rent 60,000, food 45 hazar and petrol 15,000", {"salary": 200_000, "home": 60_000, "food": 45_000, "transport": 15_000}),
    ("60000 rent 45000 food", {"home": 60_000, "food": 45_000}),
    ("Meri tankhwah dedh lakh hai aur kiraya pachaas hazar, bijli ka bill 12 hazar", {"salary": 150_000, "home": 50_000, "bills": 12_000}),
    ("تنخواہ ۲ لاکھ، کرایہ ساٹھ ہزار، راشن 45 ہزار", {"salary": 200_000, "home": 60_000, "food": 45_000}),
    ("I earn forty five thousand and want to save five thousand", {"salary": 45_000, "goal": 5_000}),
    ("electricity 9,000 and gas 3,000", {"bills": 12_000}),
    ("Zakat 60,000 yearly", {"zakat": 5_000})])
def test_a_sentence(text, expected):
    assert fill.read_sentence(text, BUDGET) == (expected, [])


def test_an_amount_without_a_name_is_not_guessed():
    assert fill.read_sentence("rent 60,000 and 7,500 for Ali", BUDGET) == ({"home": 60_000}, [("7,500 for Ali", 7_500)])


def test_a_monthly_amount_in_a_yearly_form():
    assert fill.read_sentence("salary 2 lakh monthly", {"salary"}, "yearly")[0] == {"salary": 2_400_000}


@pytest.mark.parametrize("text,expected", [
    ("K-ELECTRIC\nBill month Nov 2026\nElectricity charges 8,120\nGST 1,380\nPayable within due date 9,500\nPayable after due date 10,450", {"bills": 9_500}),
    ("CITY SUPERMARKET\n12-12-2026 18:40\nMilk 2 x 280 560\nRice 5kg 2,400\nSub Total 2,960\nGrand Total 3,015\nCash 5,000", {"food": 3_015}),
    ("Monthly expenses\nRent 55,000\nFood 40,000\nPetrol 12,000\nTotal 107,000", {"home": 55_000, "food": 40_000, "transport": 12_000}),
    ("PAY SLIP\nMonth November 2026\nGross salary 275,000\nIncome tax 31,500\nNet pay 243,500", {"salary": 275_000})])
def test_a_photo(text, expected):
    assert fill.read_paper(text, BUDGET) == (expected, [])


def test_a_receipt_of_an_unknown_kind_is_left_to_the_user():
    assert fill.read_paper("ABC TRADERS\nItem 1,200\nTotal 1,200", BUDGET) == ({}, [("ABC TRADERS", 1_200)])


def test_two_salaries():
    assert [h.strip() for h in fill.two_halves("First 150,000, second 2 lakh")] == ["First 150,000,", "second 2 lakh"]


def test_the_parts_of_one_bill_stay_together_and_joined_words_are_read():
    assert fill.read_paper("BRIGHT SCHOOL\nFee challan\nTuition fee | 18,000\nLab charges | 2,000\nTotal payable | 20,000", BUDGET) == ({"tuition": 20_000}, [])
    assert fill.read_paper("Expenses\nRent55,000\nFood 40,000\nTotal95,000", BUDGET) == ({"home": 55_000, "food": 40_000}, [])
