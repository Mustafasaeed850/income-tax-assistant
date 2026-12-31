"""Fixed wording in the three languages. Tax figures are written here by code, never by the LLM."""

NOT_FOUND = {
    "english": "I can't answer that from the FBR documents I have.",
    "roman_urdu": "Mere paas maujood FBR documents mein is ka jawab nahi mila.",
    "urdu": "میرے پاس موجود ایف بی آر کی دستاویزات میں اس کا جواب نہیں ملا۔",
}
OUT_OF_SCOPE = {
    "english": "I only cover income tax for salaried people in Pakistan, so I can't help with that. "
               "You can ask me about tax on a salary, filing a return, or filer status.",
    "roman_urdu": "Main sirf Pakistan ke salaried afraad ke income tax mein madad karta hoon, is liye is sawal ka jawab "
                  "nahi de sakta. Aap salary par tax, return file karne, ya filer status ke baray mein pooch sakte hain.",
    "urdu": "میں صرف پاکستان کے تنخواہ دار افراد کے انکم ٹیکس میں مدد کرتا ہوں، اس لیے اس سوال کا جواب نہیں دے سکتا۔ "
            "آپ تنخواہ پر ٹیکس، گوشوارہ جمع کرانے یا فائلر اسٹیٹس کے بارے میں پوچھ سکتے ہیں۔",
}
ASK_AMOUNT = {
    "english": "What is your salary, and is that per month or per year?",
    "roman_urdu": "Aap ki salary kitni hai, aur yeh mahana hai ya salana?",
    "urdu": "آپ کی تنخواہ کتنی ہے، اور یہ ماہانہ ہے یا سالانہ؟",
}
ASK_PERIOD = {
    "english": "Is Rs {amount:,} your monthly or yearly salary?",
    "roman_urdu": "Rs {amount:,} aap ki mahana salary hai ya salana?",
    "urdu": "کیا {amount:,} روپے آپ کی ماہانہ تنخواہ ہے یا سالانہ؟",
}
ASK_YEAR = {
    "english": "Your file ({file}) does not show which tax year it is for. Which one is it: {years}? (Tax year 2027 is July 2026 to June 2027.)",
    "roman_urdu": "Aap ki file ({file}) mein tax year nahi likha. Yeh kaun se tax year ki hai: {years}? (Tax year 2027 July 2026 se June 2027 tak hai.)",
    "urdu": "آپ کی فائل ({file}) میں ٹیکس سال درج نہیں۔ یہ کس ٹیکس سال کی ہے: {years}؟ (ٹیکس سال 2027 جولائی 2026 سے جون 2027 تک ہے۔)",
}
YEAR_NOT_SUPPORTED = {
    "english": "I can calculate tax for tax years {years} only.",
    "roman_urdu": "Main sirf tax year {years} ka tax calculate kar sakta hoon.",
    "urdu": "میں صرف ٹیکس سال {years} کا ٹیکس نکال سکتا ہوں۔",
}

FILE_ERRORS = {
    "english": {
        "locked": "This PDF is locked with a password. Save a copy without the password and add that.",
        "type": "I can't read this type of file. Use one of: {types}.",
        "columns": "I can't find the date, description and credit columns in this CSV.",
        "no_salary": "I can't find any salary credits in this CSV.",
        "empty": "I can't find any text in this file. If it is a photo, try a sharper one.",
        "damaged": "I can't open this file. It may be damaged, or not the type its name says.",
    },
    "roman_urdu": {
        "locked": "Is PDF par password laga hai. Password ke baghair copy save kar ke woh add karein.",
        "type": "Main is qisam ki file nahi parh sakta. In mein se koi istemal karein: {types}.",
        "columns": "Is CSV mein date, description aur credit ke columns nahi mile.",
        "no_salary": "Is CSV mein salary ki koi raqam nahi mili.",
        "empty": "Is file mein koi text nahi mila. Agar yeh photo hai to zyada saaf photo lein.",
        "damaged": "Yeh file nahi khul rahi. Shayad kharab hai, ya us qisam ki nahi jo naam mein likhi hai.",
    },
    "urdu": {
        "locked": "اس پی ڈی ایف پر پاس ورڈ لگا ہے۔ پاس ورڈ کے بغیر کاپی محفوظ کر کے وہ شامل کریں۔",
        "type": "میں اس قسم کی فائل نہیں پڑھ سکتا۔ ان میں سے کوئی استعمال کریں: {types}",
        "columns": "اس CSV میں تاریخ، تفصیل اور کریڈٹ کے کالم نہیں ملے۔",
        "no_salary": "اس CSV میں تنخواہ کی کوئی رقم نہیں ملی۔",
        "empty": "اس فائل میں کوئی متن نہیں ملا۔ اگر یہ تصویر ہے تو زیادہ صاف تصویر لیں۔",
        "damaged": "یہ فائل نہیں کھل رہی۔ شاید خراب ہے، یا اس قسم کی نہیں جو نام میں لکھی ہے۔",
    },
}

CALC = {
    "english": {
        "total": "**Income tax for tax year {year}: Rs {total:,}** (about Rs {monthly:,} a month)",
        "income": "Yearly salary used: Rs {income:,}",
        "slab": "- {rate}% on Rs {amount:,} (the part above Rs {low:,}): Rs {tax:,}",
        "surcharge": "- Surcharge on income above Rs 10 million: Rs {surcharge:,}",
        "difference": "Difference between the two years: Rs {difference:,}",
        "note": "This uses the salary table, which applies when salary is more than 75% of taxable income. "
                "Tax credits are not included.",
        "source": "Source",
    },
    "roman_urdu": {
        "total": "**Tax year {year} ka income tax: Rs {total:,}** (taqreeban Rs {monthly:,} mahana)",
        "income": "Salana salary: Rs {income:,}",
        "slab": "- Rs {amount:,} par {rate}% (Rs {low:,} se oopar ka hissa): Rs {tax:,}",
        "surcharge": "- Rs 10 million se zyada income par surcharge: Rs {surcharge:,}",
        "difference": "Dono saalon ka farq: Rs {difference:,}",
        "note": "Yeh hisaab salary table se hai, jo tab lagta hai jab salary taxable income ke 75% se zyada ho. "
                "Is mein tax credits shamil nahi hain.",
        "source": "Source",
    },
    "urdu": {
        "total": "**ٹیکس سال {year} کا انکم ٹیکس: {total:,} روپے** (تقریباً {monthly:,} روپے ماہانہ)",
        "income": "سالانہ تنخواہ: {income:,} روپے",
        "slab": "- {amount:,} روپے پر {rate}% ({low:,} روپے سے اوپر کا حصہ): {tax:,} روپے",
        "surcharge": "- ایک کروڑ روپے سے زیادہ آمدنی پر سرچارج: {surcharge:,} روپے",
        "difference": "دونوں سالوں کا فرق: {difference:,} روپے",
        "note": "یہ حساب تنخواہ کے ٹیبل سے ہے، جو تب لاگو ہوتا ہے جب تنخواہ قابلِ ٹیکس آمدنی کے 75% سے زیادہ ہو۔ "
                "اس میں ٹیکس کریڈٹ شامل نہیں ہیں۔",
        "source": "ماخذ",
    },
}

PER = {"english": {"monthly": "a month", "yearly": "a year"},
       "roman_urdu": {"monthly": "mahana", "yearly": "salana"},
       "urdu": {"monthly": "ماہانہ", "yearly": "سالانہ"}}
COMPARE = {
    "english": {
        "both": "From your file ({file}): tax deducted Rs {deducted:,} {per}. Tax due on this salary: Rs {due:,} {per}.",
        "more": "**Your employer deducted Rs {difference:,} {per} more than the tax due.**",
        "less": "**Your employer deducted Rs {difference:,} {per} less than the tax due.**",
        "same": "**The deduction matches the tax due.**",
        "monthly": "One month can differ because of a bonus, a pay change or tax credits, so compare the whole year too.",
        "yearly": "Tax credits or allowances can explain a difference.",
        "no_tax": "Your file ({file}) does not show the tax deducted, so I can't compare it with the tax due.",
        "estimated": "The salary is an estimate: your file shows take-home pay, and I assumed income tax was the only deduction. "
                     "A salary slip gives an exact answer.",
    },
    "roman_urdu": {
        "both": "Aap ki file ({file}) ke mutabiq: tax kata Rs {deducted:,} {per}. Is salary par banne wala tax: Rs {due:,} {per}.",
        "more": "**Aap ki company ne banne wale tax se Rs {difference:,} {per} zyada kaata hai.**",
        "less": "**Aap ki company ne banne wale tax se Rs {difference:,} {per} kam kaata hai.**",
        "same": "**Kaata gaya tax bilkul theek hai.**",
        "monthly": "Bonus, salary mein tabdeeli ya tax credits ki wajah se kisi aik mahine mein farq aa sakta hai, is liye poore saal ka bhi dekhein.",
        "yearly": "Farq ki wajah tax credits ya allowances ho sakte hain.",
        "no_tax": "Aap ki file ({file}) mein kaata gaya tax nahi likha, is liye main muqabla nahi kar sakta.",
        "estimated": "Yeh salary aik andaza hai: file mein haath mein aane wali raqam hai, aur main ne farz kiya hai ke sirf income tax kata hai. "
                     "Salary slip se sahi jawab milega.",
    },
    "urdu": {
        "both": "آپ کی فائل ({file}) کے مطابق: کاٹا گیا ٹیکس {deducted:,} روپے {per}۔ اس تنخواہ پر بننے والا ٹیکس: {due:,} روپے {per}۔",
        "more": "**آپ کی کمپنی نے بننے والے ٹیکس سے {difference:,} روپے {per} زیادہ کاٹے ہیں۔**",
        "less": "**آپ کی کمپنی نے بننے والے ٹیکس سے {difference:,} روپے {per} کم کاٹے ہیں۔**",
        "same": "**کاٹا گیا ٹیکس بالکل درست ہے۔**",
        "monthly": "بونس، تنخواہ میں تبدیلی یا ٹیکس کریڈٹ کی وجہ سے کسی ایک مہینے میں فرق آ سکتا ہے، اس لیے پورے سال کا بھی موازنہ کریں۔",
        "yearly": "فرق کی وجہ ٹیکس کریڈٹ یا الاؤنس ہو سکتے ہیں۔",
        "no_tax": "آپ کی فائل ({file}) میں کاٹا گیا ٹیکس درج نہیں، اس لیے میں موازنہ نہیں کر سکتا۔",
        "estimated": "یہ تنخواہ ایک اندازہ ہے: فائل میں ہاتھ میں آنے والی رقم ہے، اور میں نے فرض کیا ہے کہ صرف انکم ٹیکس کاٹا گیا۔ "
                     "سیلری سلپ سے درست جواب ملے گا۔",
    },
}
ROUNDING = 10       # rupees; payroll software rounds each month


def comparison_text(pay, result, language):
    """Tax deducted in the user's file against the tax due. pay: a confirmed file_intake.PayDetails.
    Returns the verdict (same / more / less / no_tax) and the text, which starts with the verdict in words."""
    t, lines, verdict = COMPARE[language], [], "no_tax"
    if pay.tax_deducted is None:
        lines.append(t["no_tax"].format(file=pay.file))
    else:
        period = pay.tax_period or pay.salary_period or "monthly"
        due = result.monthly_tax if period == "monthly" else result.total_tax
        difference, per = pay.tax_deducted - due, PER[language][period]
        verdict = "same" if abs(difference) <= ROUNDING else "more" if difference > 0 else "less"
        lines += [t[verdict].format(difference=abs(difference), per=per),
                  t["both"].format(file=pay.file, deducted=pay.tax_deducted, due=due, per=per)]
        if verdict != "same":
            lines.append(t[period])
    if pay.estimated:
        lines.append(t["estimated"])
    return verdict, "\n".join(lines)


def calculation_text(results, language, sources):
    """results: one TaxResult per tax year, in order."""
    t, parts = CALC[language], []
    for r in results:
        lines = [t["total"].format(year=r.tax_year, total=r.total_tax, monthly=r.monthly_tax),
                 t["income"].format(income=r.annual_income)]
        lines += [t["slab"].format(rate=b["rate"], amount=b["amount"], low=b["from"], tax=b["tax"])
                  for b in r.breakdown if b["rate"]]
        if r.surcharge:
            lines.append(t["surcharge"].format(surcharge=r.surcharge))
        parts.append("\n".join(lines))
    if len(results) == 2:
        parts.append(t["difference"].format(difference=abs(results[0].total_tax - results[1].total_tax)))
    parts.append(t["note"])
    parts.append(f"{t['source']}: " + "; ".join(f"{s['title']}, {s['section']}" for s in sources))
    return "\n\n".join(parts)

# Local mode (src/local_mode.py), which writes no text of its own
LOCAL_RULES = {
    "english": "These are the parts of the law on this topic, word for word:",
    "roman_urdu": "Is mauzoo par qanoon ke yeh hisse hain, lafz ba lafz (English mein):",
    "urdu": "اس موضوع پر قانون کے یہ حصے ہیں، لفظ بہ لفظ (انگریزی میں):",
}
SECTION_SIMPLE = {
    "english": "**{title}**, in simple words:\n\n{points}\n\nThese are the main points, not the whole section. The law's own words are below.",
    "roman_urdu": "**{title}**, aasan alfaz mein:\n\n{points}\n\nYeh aham nukte hain, poora section nahi. Qanoon ke apne alfaz neeche hain (English mein).",
    "urdu": "**{title}**، آسان الفاظ میں:\n\n{points}\n\nیہ اہم نکتے ہیں، پورا سیکشن نہیں۔ قانون کے اپنے الفاظ نیچے ہیں (انگریزی میں)۔",
}
SECTION_WORDS = {
    "english": "**{title}**, word for word ({shown} of {total} parts). The models on this computer have no simple explanation of this section.",
    "roman_urdu": "**{title}**, lafz ba lafz, English mein ({total} mein se {shown} hisse). Is computer ke models ke paas is section ki aasan wazahat nahi hai.",
    "urdu": "**{title}**، لفظ بہ لفظ، انگریزی میں ({total} میں سے {shown} حصے)۔ اس کمپیوٹر کے ماڈلز کے پاس اس سیکشن کی آسان وضاحت نہیں ہے۔",
}
# Beside the map of the law (src/map_chat.py)
MAP_LINKS = {
    "english": "**{section}** refers to:\n{to}\n\nIt is mentioned in:\n{by}",
    "roman_urdu": "**{section}** mein in ka zikr hai:\n{to}\n\nAur **{section}** ka zikr in mein hai:\n{by}",
    "urdu": "**{section}** میں ان کا ذکر ہے:\n{to}\n\nاور **{section}** کا ذکر ان میں ہے:\n{by}",
}
MAP_BETWEEN = {
    "english": "**{a}** and **{b}** are linked. This is where one refers to the other, word for word:",
    "roman_urdu": "**{a}** aur **{b}** jure hue hain. Yahan ek mein doosre ka zikr hai, lafz ba lafz (English mein):",
    "urdu": "**{a}** اور **{b}** جڑے ہوئے ہیں۔ یہاں ایک میں دوسرے کا ذکر ہے، لفظ بہ لفظ (انگریزی میں):",
}
MAP_PICTURE = {
    "english": "Your picture names these sections:\n{sections}\n\nAsk about any of them. The start of each is below, word for word.",
    "roman_urdu": "Aap ki picture mein in sections ka zikr hai:\n{sections}\n\nIn mein se kisi ke bare mein bhi poochein. Har ek ka shuru ka hissa neeche hai, lafz ba lafz (English mein).",
    "urdu": "آپ کی تصویر میں ان دفعات کا ذکر ہے:\n{sections}\n\nان میں سے کسی کے بارے میں بھی پوچھیں۔ ہر ایک کا شروع کا حصہ نیچے ہے، لفظ بہ لفظ (انگریزی میں)۔",
}
MAP_NO_SECTIONS = {
    "english": "I found no section of the Income Tax Ordinance in this picture. Type your question, or try a sharper picture. To check a salary slip, use the start page.",
    "roman_urdu": "Is picture mein mujhe Income Tax Ordinance ka koi section nahi mila. Apna sawal likhein, ya zyada saaf picture dein. Salary slip check karne ke liye start page istemal karein.",
    "urdu": "اس تصویر میں مجھے انکم ٹیکس آرڈیننس کی کوئی دفعہ نہیں ملی۔ اپنا سوال لکھیں، یا زیادہ صاف تصویر دیں۔ تنخواہ کی سلپ چیک کرنے کے لیے شروع کا صفحہ استعمال کریں۔",
}
MAP_NOT_LINKED = {
    "english": "**{a}** and **{b}** don't refer to each other in the Ordinance.",
    "roman_urdu": "Ordinance mein **{a}** aur **{b}** ek doosre ka zikr nahi karte.",
    "urdu": "آرڈیننس میں **{a}** اور **{b}** ایک دوسرے کا ذکر نہیں کرتے۔",
}
NO_SECTION = {
    "english": "The Income Tax Ordinance I have has no section {number}.",
    "roman_urdu": "Mere paas maujood Income Tax Ordinance mein section {number} nahi hai.",
    "urdu": "میرے پاس موجود انکم ٹیکس آرڈیننس میں سیکشن {number} نہیں ہے۔",
}
UNPROVEN = {
    "english": "⚠ I found no words in the documents that prove this sentence. Check it before you rely on it.",
    "roman_urdu": "⚠ Is jumle ka saboot mujhe documents ke alfaz mein nahi mila. Is par amal se pehle check karein.",
    "urdu": "⚠ اس جملے کا ثبوت مجھے دستاویزات کے الفاظ میں نہیں ملا۔ اس پر عمل سے پہلے چیک کریں۔",
}
LOCAL_CHAT = {
    "english": "Hello! Give me a salary, or ask about a tax rule.",
    "roman_urdu": "Assalam o alaikum! Apni salary batayein, ya tax ka koi qanoon poochein.",
    "urdu": "السلام علیکم! اپنی تنخواہ بتائیں، یا ٹیکس کا کوئی قانون پوچھیں۔",
}
LOCAL_ONE_AMOUNT = {
    "english": "I see more than one amount. I can work with one, so write just your salary, for example: 150,000 a month.",
    "roman_urdu": "Ek se zyada raqam nazar aa rahi hai. Hisaab ek raqam se hota hai, is liye sirf salary likhein, jaise: 150,000 mahana.",
    "urdu": "ایک سے زیادہ رقمیں نظر آ رہی ہیں۔ حساب ایک رقم سے ہوتا ہے، اس لیے صرف تنخواہ لکھیں، جیسے: 150,000 ماہانہ۔",
}
