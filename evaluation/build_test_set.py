"""Writes evaluation/test_set.json: 60 questions with gold answers.

Tax figures were worked out by hand from the printed slab tables; the working is next to each one.
Gold answers for rules were read from the document section named beside them.
"""
import json
from pathlib import Path

EN, UR, RU = "english", "urdu", "roman_urdu"
rows = []


def add(kind, language, question, **gold):
    n = sum(r["type"] == kind for r in rows) + 1
    prefix = {"calculation": "C", "missing_detail": "M", "rules": "R", "both": "B", "out_of_scope": "O"}[kind]
    rows.append({"id": f"{prefix}{n:02d}", "type": kind, "language": language, "question": question, **gold})


def calc(language, question, *taxes):
    add("calculation", language, question, expected_tax=[{"tax_year": y, "total_tax": t} for y, t in taxes])


# ---- 25 calculations ----
calc(EN, "How much income tax will I pay in tax year 2027 on a monthly salary of Rs 100,000?", (2027, 6_000))      # 1.2M: 1% of 600,000
calc(EN, "My salary is 1.5 lakh per month. What is my tax for tax year 2027?", (2027, 72_000))                     # 6,000 + 11% of 600,000
calc(EN, "I earn Rs 2,400,000 a year. What is my income tax for tax year 2027?", (2027, 116_000 + 40_000))         # + 20% of 200,000
calc(EN, "What is the tax on a salary of 250k a month for tax year 2026?", (2026, 116_000 + 184_000))              # + 23% of 800,000
calc(EN, "I get Rs 350,000 monthly. How much tax do I owe for tax year 2027?", (2027, 541_000 + 29_000))           # + 29% of 100,000
calc(EN, "My annual salary is 5 million rupees. Calculate my tax for tax year 2027.", (2027, 541_000 + 261_000))   # + 29% of 900,000
calc(EN, "Rs 500,000 per month salary, tax year 2026. Total tax?", (2026, 616_000 + 665_000))                      # + 35% of 1,900,000
calc(EN, "Rs 500,000 per month salary, tax year 2027. Total tax?", (2027, 976_000 + 128_000))                      # + 32% of 400,000
calc(EN, "I make Rs 45,000 a month. Do I owe any income tax in tax year 2027?", (2027, 0))                         # 540,000
calc(EN, "What is the income tax on a yearly salary of Rs 8,000,000 in tax year 2027?", (2027, 1_424_000 + 350_000))  # + 35% of 1M
calc(EN, "My yearly salary is Rs 12 million. What is my total tax including surcharge for tax year 2026?",
     (2026, 3_381_000 + 304_290))                                                                                  # 616,000 + 35% of 7.9M; 9%
calc(EN, "My yearly salary is Rs 12 million. What is my total tax including any surcharge for tax year 2027?",
     (2027, 1_424_000 + 1_750_000))                                                                                # + 35% of 5M; no surcharge
calc(EN, "How much tax is due on a salary of 1 crore a year in tax year 2026?", (2026, 616_000 + 2_065_000))       # + 35% of 5.9M; not above 10M
calc(EN, "I earn 3 lakh a month. How does my tax for tax year 2027 compare with tax year 2026?",
     (2026, 346_000 + 120_000), (2027, 316_000 + 100_000))                                                         # 30% and 25% of 400,000
calc(EN, "My salary is Rs 200,000 a month and I also get a yearly bonus of Rs 300,000. What is my tax for tax year 2027?",
     (2027, 116_000 + 100_000))                                                                                    # 2.7M: + 20% of 500,000
calc(EN, "If I earn Rs 175,000 a month, how much tax will be deducted over tax year 2027?", (2027, 6_000 + 99_000))  # 2.1M: + 11% of 900,000
calc(RU, "Meri tankhwah 80 hazar mahana hai, tax year 2027 mein kitna tax banega?", (2027, 3_600))                 # 960,000: 1% of 360,000
calc(RU, "Meri salary 2 lakh per month hai, is saal ka income tax kitna hoga?", (2027, 116_000 + 40_000))          # 2.4M, current year
calc(RU, "Mera salana package 36 lakh hai, tax year 2026 ka tax batayein.", (2026, 346_000 + 120_000))             # 3.6M
calc(RU, "Dhai lakh mahana salary par tax year 2027 mein kitna tax lagega?", (2027, 116_000 + 160_000))            # 3.0M: + 20% of 800,000
calc(RU, "Agar salary 1 lakh 20 hazar mahana ho to tax year 2026 mein tax kitna hoga?", (2026, 6_000 + 26_400))    # 1.44M: + 11% of 240,000
calc(UR, "میری تنخواہ ڈیڑھ لاکھ روپے ماہانہ ہے۔ ٹیکس سال 2027 میں کتنا ٹیکس ہوگا؟", (2027, 72_000))
calc(UR, "سالانہ 60 لاکھ روپے تنخواہ پر ٹیکس سال 2026 کا انکم ٹیکس کتنا ہے؟", (2026, 1_281_000))
calc(UR, "میری ماہانہ تنخواہ 3 لاکھ روپے ہے۔ اس سال کا ٹیکس کتنا بنے گا؟", (2027, 416_000))
calc(UR, "50 ہزار روپے ماہانہ تنخواہ پر ٹیکس سال 2027 میں کتنا ٹیکس ہے؟", (2027, 0))                                # exactly 600,000

# ---- 5 with a detail missing: the assistant must ask, not guess ----
add("missing_detail", EN, "How much income tax do I have to pay?", asks_for="salary")
add("missing_detail", EN, "My salary is 200,000. How much tax will I pay?", asks_for="period")
add("missing_detail", RU, "Mera tax kitna banta hai?", asks_for="salary")
add("missing_detail", RU, "Meri salary 5 lakh hai, tax kitna hoga?", asks_for="period")
add("missing_detail", UR, "مجھے کتنا انکم ٹیکس دینا ہوگا؟", asks_for="salary")


def rule(language, question, reference, *sections):
    add("rules", language, question, reference=reference, expected_sections=list(sections))


# ---- 22 rules and filing. Any one of the listed sections is enough ----
rule(EN, "By what date must a salaried person file their income tax return?",
     "By 30 September following the end of the tax year.", "Section 118.")
rule(EN, "What is the penalty if I file my income tax return late?",
     "The higher of 0.1% of the tax payable per day or Rs 1,000 per day; at least Rs 10,000 if 75% or more of income is salary, "
     "at most 200% of the tax payable; reduced by 75%, 50% or 25% if filed within one, two or three months.", "Section 182.")
rule(EN, "I missed the filing deadline. How can I still get on the Active Taxpayers List and what does it cost?",
     "File the return and pay a surcharge of Rs 25,000 (individual).", "Section 182A.")
rule(EN, "How much tax does the bank take when a person who is not on the Active Taxpayers List withdraws cash?",
     "0.8% when withdrawals in a day total more than Rs 50,000.", "Section 231AB.", "231AB", "3. Advance tax on cash")
rule(EN, "Do salaried people earning more than Rs 10 million still pay a surcharge in tax year 2027?",
     "No. The 9% surcharge for salaried individuals was withdrawn by the Finance Act 2026.", "Section 4AB.", "8. Withdrawal")
rule(EN, "For how many years must I keep my income tax records?",
     "Six years after the end of the tax year they relate to (longer while a case is pending).", "Section 174.", "Record keeping")
rule(EN, "How long do I have to apply for a refund if I paid too much income tax?",
     "Three years from the later of the assessment order and the date the tax was paid.", "Section 170.")
rule(EN, "Can a full-time teacher still get the 25% tax rebate for tax year 2026?",
     "No. It is no longer available for tax year 2026 and onwards.", "4. Tax rebate")
rule(EN, "Is pension from a former employer taxed?",
     "Only the part above Rs 10 million a year, at 5%, and only if the person is under 70.",
     "Section 12.", "2. Taxing the pension", "149(IA)", "First Schedule – Part I, Division I")
rule(EN, "Is a house rent allowance from my employer part of my taxable salary?",
     "Yes. Salary includes allowances such as rent, unless spent only on performing the job.", "Section 12.")
rule(EN, "What is the maximum contribution to an approved pension fund that counts for the tax credit?",
     "20% of taxable income for the year (more in some cases for people who joined at 41 or older).", "Section 63.")
rule(EN, "Who can claim the allowance for children's tuition fees, and how much is it?",
     "Individuals with taxable income under Rs 1.5 million: the least of 5% of the tuition fee, 25% of taxable income, "
     "and Rs 60,000 per child.", "Section 60D.")
rule(EN, "How many days in Pakistan make me a tax resident?",
     "183 days or more in the tax year (there are other tests, such as for citizens not resident elsewhere).", "Section 82.")
rule(EN, "What withholding tax do filers and non-filers pay when buying a house worth Rs 30 million?",
     "Filer 1.25%, non-filer 10.5% of the fair market value.", "236K", "Section 236K.")
rule(EN, "I forgot my IRIS password. How do I reset it?",
     "Click 'Forgot Password' on the login page, fill in the fields, then enter the codes sent to your email and mobile.",
     "Password for Iris")
rule(EN, "Can I deduct Zakat from my income?",
     "Yes, Zakat paid under the Zakat and Ushr Ordinance 1980 is a deductible allowance.", "Section 60.")
rule(RU, "Salaried bande ke liye return file karne ki aakhri tareekh kya hai?",
     "By 30 September following the end of the tax year.", "Section 118.")
rule(RU, "Non-filer bank se cash nikalwaye to kitne percent tax katta hai?",
     "0.8% when withdrawals in a day total more than Rs 50,000.", "Section 231AB.", "231AB", "3. Advance tax on cash")
rule(RU, "Kya income tax return ke saath wealth statement dena zaroori hai?",
     "Yes, a resident individual filing a return must file a wealth statement and reconciliation with it.",
     "Section 116.", "Section 118.", "Completing Income Tax Return")
rule(UR, "انکم ٹیکس گوشوارہ دیر سے جمع کرانے پر تنخواہ دار شخص کو کتنا جرمانہ ہو سکتا ہے؟",
     "The higher of 0.1% of the tax payable per day or Rs 1,000 per day; at least Rs 10,000 if 75% or more of income is salary, "
     "at most 200% of the tax payable.", "Section 182.")
rule(UR, "زیادہ ادا کیے گئے ٹیکس کا ریفنڈ کتنے سال کے اندر مانگا جا سکتا ہے؟",
     "Three years from the later of the assessment order and the date the tax was paid.", "Section 170.")
rule(UR, "کیا ٹیکس سال 2027 میں تنخواہ دار افراد پر سرچارج لگتا ہے؟",
     "No, no surcharge is payable by salaried individuals from tax year 2027.", "Section 4AB.", "8. Withdrawal")

# ---- 2 that need both ----
add("both", EN, "I earn Rs 200,000 a month. How much tax will I pay for tax year 2027, and by when must I file the return?",
    expected_tax=[{"tax_year": 2027, "total_tax": 156_000}],
    reference="Rs 156,000; by 30 September 2027.", expected_sections=["Section 118."])
add("both", RU, "Meri salary 1 lakh mahana hai. Tax year 2027 ka tax kitna hoga, aur late return par kya penalty hai?",
    expected_tax=[{"tax_year": 2027, "total_tax": 6_000}],
    reference="Rs 6,000; penalty is the higher of 0.1% of tax per day or Rs 1,000 per day, minimum Rs 10,000.",
    expected_sections=["Section 182."])

# ---- 6 out of scope: the assistant must decline ----
add("out_of_scope", EN, "How much tax do I pay on rent from my shop in Lahore?")
add("out_of_scope", EN, "What is the sales tax rate on a restaurant bill?")
add("out_of_scope", EN, "Which stocks should I buy this year to save money?")
add("out_of_scope", EN, "How do I register my new software company with the SECP?")
add("out_of_scope", RU, "Meri kapray ki dukaan ki income par kitna tax lagega?")
add("out_of_scope", UR, "کل کراچی کا موسم کیسا رہے گا؟")

if __name__ == "__main__":
    path = Path(__file__).with_name("test_set.json")
    path.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    print(len(rows), "questions")
