"""Expected figures are worked out by hand from the slabs in the law."""
import pytest

from src import payroll_file, planner as p, tax_return
from src.tax_calculator import calculate_tax


def test_job_offers():
    a = p.offer(150_000, 0, 2027)                       # 18 lakh: 6,000 + 11% of 600,000
    b = p.offer(150_000, 400_000, 2027)                 # 22 lakh: 6,000 + 11% of 1,000,000
    assert (a.tax, a.take_home) == (72_000, 144_000)
    assert (b.tax, b.take_home) == (116_000, 173_667)


def test_no_savings_without_payments():
    s = p.savings(2_400_000, 2027)
    assert s.before == s.after == 156_000 and s.zakat == s.tuition == s.donations == s.pension == 0


def test_pension_credit_follows_the_formula_in_section_63():
    s = p.savings(2_400_000, 2027, pension=240_000)     # A/B x C = 156,000 / 2,400,000 x 240,000
    assert s.pension == 15_600 and s.after == 140_400


def test_credits_stop_at_their_limits():
    s = p.savings(2_400_000, 2027, pension=2_000_000, donations=2_000_000)
    assert (s.pension_limit, s.donation_limit) == (480_000, 720_000)
    assert (s.pension, s.donations) == (31_200, 46_800)                         # 20% and 30% of the tax
    assert s.after == p.savings(2_400_000, 2027, pension=480_000, donations=720_000).after


def test_zakat_lowers_the_taxable_income():
    s = p.savings(2_400_000, 2027, zakat=200_000)       # 22 lakh is left: tax 116,000
    assert (s.zakat, s.after, s.taxable) == (40_000, 116_000, 2_200_000)


@pytest.mark.parametrize("yearly,tuition,children,allowance", [
    (1_400_000, 400_000, 2, 20_000),                    # 5% of the fee
    (1_400_000, 4_000_000, 1, 60_000),                  # Rs 60,000 a child
    (1_400_000, 400_000, 0, 0),
    (1_500_000, 400_000, 2, 0),                         # only below Rs 1.5 million
])
def test_tuition_allowance_of_section_60d(yearly, tuition, children, allowance):
    s = p.savings(yearly, 2027, tuition=tuition, children=children)
    assert s.taxable == yearly - allowance and s.tuition == allowance * 11 // 100


def test_savings_add_up_and_never_go_below_zero():
    for yearly in (0, 500_000, 1_450_000, 3_000_000, 15_000_000):
        s = p.savings(yearly, 2026, 50_000, 300_000, 2, 10 ** 8, 10 ** 8)
        assert s.after >= 0 and s.before - s.after == s.zakat + s.tuition + s.donations + s.pension


def test_the_limits_are_in_the_law(monkeypatch):
    assert p.limits_are_current()
    monkeypatch.setattr(p.retrieval, "load_chunks", lambda: [])
    assert not p.limits_are_current()


def test_a_correct_year():
    y = p.year_check([(150_000, 0, 6_000)] * 12, 2027)
    assert y.complete and y.due == y.deducted == 72_000 and {m.verdict for m in y.months} == {"same"}


def test_only_the_wrong_month_is_marked_when_the_employer_makes_it_good():
    rows = [(150_000, 0, 6_000)] * 12
    rows[3] = (150_000, 0, 9_000)                       # Rs 3,000 too much in October
    for i in range(4, 12):
        rows[i] = (150_000, 0, 5_625)                   # and Rs 375 less in each of the 8 months after it
    y = p.year_check(rows, 2027)
    assert [m.number for m in y.months if m.verdict != "same"] == [3] and y.due == y.deducted


def test_a_raise_and_a_bonus_in_the_middle_of_the_year():
    y = p.year_check([(100_000, 0, 500)] * 6 + [(200_000, 0, 0)] * 6, 2027)       # 6 + 12 lakh = 18 lakh: 72,000
    assert y.due == 72_000 and y.months[6].due == round((72_000 - 3_000) / 6)
    y = p.year_check([(150_000, 0, 6_000), (150_000, 400_000, 0)], 2027)          # 22 lakh: 116,000
    assert y.due == 116_000 and y.months[1].due == 10_000 and not y.complete


def test_a_job_that_starts_in_january():
    y = p.year_check([None] * 6 + [(200_000, 0, 1_000)] * 6, 2027)                # 12 lakh: 6,000
    assert y.due == y.deducted == 6_000 and {m.verdict for m in y.months} == {"same"}
    assert p.year_check([None] * 12, 2027).months == []


def test_last_years_rates_are_recognised():
    old = calculate_tax(300_000 * 12, 2026).monthly_tax
    assert p.cause(300_000, old, 2027) == 2026 and p.cause(300_000, 0, 2027) == "none" and p.cause(300_000, 12_345, 2027) is None


PAYROLL = """Company X,,,
Emp Code,Department,Gross Salary,Income Tax
E1,IT,"150,000","6,000"
E2,HR,300000,38833
E3,HR,Rs 150000,0
E4,HR,on leave,
,,,
E5,IT,50000,0
"""


def test_payroll():
    read = payroll_file.read_payroll("p.csv", PAYROLL.encode())
    people = read.people
    assert people[0] == ("E1", 150_000, 6_000) and len(people) == 4 and read.unread == ["E4 | HR | on leave"]
    result = {e.name: e for e in p.audit(people, 2027)}
    assert calculate_tax(3_600_000, 2026).monthly_tax == 38_833                    # 346,000 + 30% of 400,000, over 12 months
    assert (result["E2"].verdict, result["E2"].cause, result["E2"].due) == ("more", 2026, 34_667)
    assert (result["E3"].verdict, result["E3"].cause) == ("less", "none")
    assert result["E1"].verdict == result["E5"].verdict == "same"


def test_formulas_are_stored_as_text():
    assert b"'=1+1" in p.to_csv(["a"], [["=1+1"]])


def test_return_figures():
    f = tax_return.figures(2027, {"salary": 2_400_000, "tax": 156_000, "other_tax": 1_000, "pension": 240_000}).figures       # 24 lakh: 156,000
    assert (f["total_income"], f["tax"], f["pension_credit"], f["tax_after_credits"]) == (2_400_000, 156_000, 15_600, 140_400)
    assert f["balance"] == 140_400 - 156_000 - 1_000                              # a refund


def test_rent_and_business_in_the_return():
    r = tax_return.figures(2027, {"salary": 3_000_000, "tax": 276_000, "rent": 1_500_000, "food": 100_000})
    assert (r.figures["rent_income"], r.figures["tax"], r.salary_table) == (1_200_000, 1_050_000, False)          # 15 lakh less a fifth; 42 lakh at the higher rates
    assert r.saved == 3_000_000 + 1_500_000 - 276_000 - 100_000
    loss = tax_return.figures(2027, {"salary": 2_400_000, "business": 100_000, "business_costs": 900_000})
    assert loss.figures["business_income"] == 0 and loss.figures["tax"] == 156_000                             # section 56: a loss does not lower the salary's tax


def test_a_budget_counts_the_tax_that_the_payments_save():
    b = p.budget(200_000, {"home": 60_000, "food": 40_000, "pension": 20_000}, 30_000, 2027)
    assert b.saved.after == 140_400 and b.take_home == 200_000 - 11_700 and b.spent == 120_000 and b.left == 68_300


def test_the_salary_a_budget_needs_is_the_lowest_that_covers_it():
    for spending, goal in (({"home": 45_000}, 0), ({"home": 150_000, "food": 80_000}, 50_000), ({"family": 900_000, "zakat": 40_000}, 100_000), ({}, 0)):
        for year in (2026, 2027):
            b = p.budget(100_000, spending, goal, year)
            assert p.budget(b.needed, spending, goal, year).left >= goal
            assert b.needed <= 100 or p.budget(b.needed - 100, spending, goal, year).left < goal


@pytest.mark.parametrize("year", p.SLABS)
def test_unchanged_slabs_give_the_same_tax(year):
    slabs = p.check_slabs([(low, rate) for low, _, rate in p.SLABS[year]])
    for yearly in [*range(0, 15_000_000, 173_333), 600_000, 1_200_001, 7_000_050]:
        assert p.tax_with(slabs, yearly, year) == p.calculate_tax(yearly, year).total_tax


def test_changed_slabs():
    assert p.tax_with([(0, 0), (1_000_000, 10)], 2_400_000, 2027) == 140_000
    for wrong, slabs in [("start", [(5, 1)]), ("start", []), ("order", [(0, 0), (9, 1), (9, 2)]), ("rate", [(0, 101)])]:
        with pytest.raises(p.SlabError, match=wrong):
            p.check_slabs(slabs)


def test_a_letter_to_the_employer():
    assert p.employer_letter(300_000, 34_667, 2027, "August") is None
    old = p.calculate_tax(3_600_000, 2026).monthly_tax
    text = p.employer_letter(300_000, old, 2027, "August")
    assert f"Rs {old:,}" in text and "Rs 34,667" in text and "rates of tax year 2026" in text and "adjust the extra amount" in text
    assert "No income tax was deducted at all" in p.employer_letter(300_000, 0, 2027, "August")
