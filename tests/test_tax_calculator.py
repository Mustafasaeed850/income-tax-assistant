import pytest

from src.tax_calculator import SLABS, calculate_tax, parse_amount, to_annual

# Worked out by hand from the printed tables
CASES = [
    # year, annual income, income tax, surcharge
    (2026, 0, 0, 0),
    (2026, 600_000, 0, 0),
    (2026, 1_000_000, 4_000, 0),
    (2026, 1_200_000, 6_000, 0),
    (2026, 1_800_000, 72_000, 0),          # 6,000 + 11% of 600,000
    (2026, 3_000_000, 300_000, 0),         # 116,000 + 23% of 800,000
    (2026, 4_000_000, 586_000, 0),         # 346,000 + 30% of 800,000
    (2026, 6_000_000, 1_281_000, 0),       # 616,000 + 35% of 1,900,000
    (2026, 10_000_000, 2_681_000, 0),      # exactly 10 million: no surcharge
    (2026, 12_000_000, 3_381_000, 304_290),  # 616,000 + 35% of 7,900,000; surcharge 9%
    (2027, 600_000, 0, 0),
    (2027, 1_800_000, 72_000, 0),
    (2027, 3_000_000, 276_000, 0),         # 116,000 + 20% of 800,000
    (2027, 4_000_000, 516_000, 0),         # 316,000 + 25% of 800,000
    (2027, 5_000_000, 802_000, 0),         # 541,000 + 29% of 900,000
    (2027, 6_000_000, 1_104_000, 0),       # 976,000 + 32% of 400,000
    (2027, 12_000_000, 3_174_000, 0),      # 1,424,000 + 35% of 5,000,000; surcharge withdrawn
]


@pytest.mark.parametrize("year,income,tax,surcharge", CASES)
def test_known_values(year, income, tax, surcharge):
    r = calculate_tax(income, year)
    assert (r.income_tax, r.surcharge, r.total_tax) == (tax, surcharge, tax + surcharge)


@pytest.mark.parametrize("year", SLABS)
def test_printed_fixed_amounts_agree_with_rates(year):
    """Each printed fixed amount must equal the tax on all the slabs below it. Catches a mistyped figure."""
    s = SLABS[year]
    for (low, fixed, rate), (next_low, next_fixed, _) in zip(s, s[1:]):
        assert fixed + (next_low - low) * rate // 100 == next_fixed


@pytest.mark.parametrize("year", SLABS)
def test_breakdown_adds_up(year):
    for income in range(0, 15_000_000, 37_501):
        r = calculate_tax(income, year)
        assert sum(b["tax"] for b in r.breakdown) == r.income_tax
        assert sum(b["amount"] for b in r.breakdown) == income


def test_rejects_bad_input():
    with pytest.raises(ValueError):
        calculate_tax(1_000_000, 2020)
    with pytest.raises(ValueError):
        calculate_tax(-1, 2027)


@pytest.mark.parametrize("text,value", [
    ("150000", 150_000), ("Rs. 1,50,000/-", 150_000), ("PKR 150,000", 150_000), ("Rs.150000", 150_000),
    ("1.5 lakh", 150_000), ("1.5 lac", 150_000), ("150k", 150_000), ("2.4 million", 2_400_000),
    ("1 crore", 10_000_000), ("1 lakh 50 hazar", 150_000), ("1.5 لاکھ", 150_000),
    ("۱۵۰۰۰۰", 150_000), ("200000 pm", 200_000), ("Rs. 200,000 p.m.", 200_000), ("24 lakh p.a.", 2_400_000), ("1.5L", 150_000),
    ("200000 mahana", 200_000), ("Rs 2 lakh per month", 200_000), ("3 لاکھ روپے ماہانہ", 300_000),
])
def test_parse_amount(text, value):
    assert parse_amount(text) == value


@pytest.mark.parametrize("text", ["", "my salary", "100000 to 200000", "100000-200000", "50 dollars", "-5000",
                                  "1.5 lakh mahana / 1.5 lakh monthly", "50 hazar 1 lakh"])
def test_parse_amount_rejects_unclear_text(text):
    with pytest.raises(ValueError):
        parse_amount(text)


def test_monthly_salary_end_to_end():
    r = calculate_tax(to_annual(parse_amount("1.5 lakh"), "monthly"), 2027)
    assert (r.annual_income, r.total_tax, r.monthly_tax) == (1_800_000, 72_000, 6_000)
