"""Filing the income tax return, step by step. The user logs in to Iris and submits; the app says what to do and which figure goes where.

Each step rests on FBR's own guide (fbr.gov.pk) or on the Income Tax Ordinance 2001. When the words are gone, the step stays without its passage.
"""
from src import retrieval, sections

IRIS = "https://iris.fbr.gov.pk"

# name: (start of the section, words), (title, what to do) in english, roman urdu and urdu
STEPS = {
    "papers": (("Section 174.", "to provide a receipt, or other record or evidence of the transaction"),
        ("Collect your papers", "Your salary certificate or slips from July to June, tax taken from phone bills, car, bank or property, receipts for school fees, Zakat, donations and pension fund, and your bank balance on 30 June this year and last year."),
        ("Kaghaz jama karein", "July se June tak ka salary certificate ya slips, phone bill, gaari, bank ya property par kata hua tax, school fees, Zakat, donation aur pension fund ki raseedein, aur is saal aur pichhle saal 30 June ka bank balance."),
        ("کاغذ جمع کریں", "جولائی سے جون تک کا سیلری سرٹیفکیٹ یا سلپس، فون بل، گاڑی، بینک یا جائیداد پر کٹا ہوا ٹیکس، اسکول فیس، زکوٰۃ، عطیات اور پنشن فنڈ کی رسیدیں، اور اس سال اور پچھلے سال 30 جون کا بینک بیلنس۔")),
    "figures": (("Section 118.", "Where salary income for the tax year is five hundred thousand rupees or more"),
        ("Work out your figures", "Open “Prepare my tax return” here and add all the papers. I work out every figure you need in the next steps."),
        ("Apne figures nikaalein", "Yahin \"Tax return tayyar karein\" kholein aur saare kaghaz daalein. Agle steps ke saare figures nikal aayenge."),
        ("اپنے اعداد نکالیں", "یہیں گوشوارے والا فیچر کھولیں اور سارے کاغذ ڈالیں۔ اگلے مراحل کے سارے اعداد نکل آئیں گے۔")),
    "register": (("Register For Income Tax", "Individual can register online through Iris Portal"),
        ("Register, if this is your first return", "Do it online on Iris. If you already have an NTN but no password, choose “E-enrollment for Registered Person”."),
        ("Pehli return hai to register karein", "Yeh Iris par online hota hai. NTN hai lekin password nahi to \"E-enrollment for Registered Person\" chunein."),
        ("پہلا گوشوارہ ہے تو رجسٹر کریں", "یہ آئرس پر آن لائن ہوتا ہے۔ NTN ہے لیکن پاس ورڈ نہیں تو \"E-enrollment for Registered Person\" چنیں۔")),
    "login": (("Password for Iris login", "you can click ‘Forgot Password’ on the Iris login screen"),
        ("Log in to Iris", "Use your NTN or registration number and your password. Forgot it? Click “Forgot Password”. Never give your password to me or to anyone else."),
        ("Iris mein login karein", "Apna NTN ya registration number aur password likhein. Bhool gaye to \"Forgot Password\" dabayein. Password mujhe ya kisi aur ko kabhi na dein."),
        ("آئرس میں لاگ ان کریں", "اپنا NTN یا رجسٹریشن نمبر اور پاس ورڈ لکھیں۔ بھول گئے تو \"Forgot Password\" دبائیں۔ پاس ورڈ مجھے یا کسی اور کو کبھی نہ دیں۔")),
    "form": (("Completing Income Tax Return", "where salary is more than 50% of Income can avail this form"),
        ("Open the right form", "Choose the tax year: the year from July 2025 to June 2026 is tax year 2026. If more than half of your income is salary, use the declaration form 114(I) for salaried people. Otherwise use the normal return."),
        ("Sahi form kholein", "Tax year chunein: July 2025 se June 2026 tak ka saal tax year 2026 hai. Agar aadhi se zyada income salary hai to salary walon ka declaration form 114(I) istemal karein. Warna aam return."),
        ("درست فارم کھولیں", "ٹیکس سال چنیں: جولائی 2025 سے جون 2026 تک کا سال ٹیکس سال 2026 ہے۔ اگر آدھی سے زیادہ آمدن تنخواہ ہے تو تنخواہ دار افراد کا ڈیکلیریشن فارم 114(I) استعمال کریں۔ ورنہ عام گوشوارہ۔")),
    "income": (("Section 168.", "shall be treated as tax paid by the person from whom the tax was collected or deducted"),
        ("Fill in income and tax", "Enter the income, then what lowers your tax, then the tax already deducted. Claim only tax that is on your certificate or bill: claiming too much brings a penalty."),
        ("Income aur tax likhein", "Pehle income, phir jo cheezein tax kam karti hain, phir jo tax pehle hi kat chuka hai. Sirf woh tax likhein jo certificate ya bill par hai: zyada claim karne par jurmana hai."),
        ("آمدن اور ٹیکس لکھیں", "پہلے آمدن، پھر جو چیزیں ٹیکس کم کرتی ہیں، پھر جو ٹیکس پہلے ہی کٹ چکا ہے۔ صرف وہ ٹیکس لکھیں جو سرٹیفکیٹ یا بل پر ہے: زیادہ کلیم کرنے پر جرمانہ ہے۔")),
    "wealth": (("Completing Income Tax Return", "by the same amount as your income has exceeded/fallen short of your expenses"),
        ("Fill in the wealth statement", "List what you own and owe on 30 June, and your household expenses. This year's wealth minus last year's must equal your income minus your expenses. If not, look for a forgotten expense, gift, loan or asset. Never invent a figure."),
        ("Wealth statement bharein", "30 June ko jo kuch aap ka hai aur jo qarz hai woh likhein, aur ghar ke kharche. Is saal ki wealth mein se pichhle saal ki nikaalein to woh income minus kharche ke barabar honi chahiye. Na ho to bhoola hua kharcha, gift, qarz ya asset dhoondein. Figure kabhi khud se na banayein."),
        ("ویلتھ اسٹیٹمنٹ بھریں", "30 جون کو جو کچھ آپ کا ہے اور جو قرض ہے وہ لکھیں، اور گھر کے خرچے۔ اس سال کی دولت میں سے پچھلے سال کی نکالیں تو وہ آمدن میں سے خرچے نکال کر بچنے والی رقم کے برابر ہونی چاہیے۔ نہ ہو تو بھولا ہوا خرچہ، تحفہ، قرض یا اثاثہ ڈھونڈیں۔ عدد کبھی خود سے نہ بنائیں۔")),
    "pay": (("Logging into efile", "You can log into efile by using the same credentials you used to log into Iris"),
        ("Pay what is left", "If tax is still due, pay it before you submit, under “e-Payments”. If too much was deducted, there is nothing to pay: you claim a refund."),
        ("Baqi tax ada karein", "Agar tax baqi hai to submit se pehle \"e-Payments\" mein ada karein. Agar zyada kata hai to kuch dena nahi: refund maangna hai."),
        ("باقی ٹیکس ادا کریں", "اگر ٹیکس باقی ہے تو جمع کرانے سے پہلے \"e-Payments\" میں ادا کریں۔ اگر زیادہ کٹا ہے تو کچھ دینا نہیں: ریفنڈ مانگنا ہے۔")),
    "submit": (("Completing Income Tax Return", "when both the forms have moved from the Draft folder to Completed Task"),
        ("Check and submit", "Read every figure once more, then submit both forms yourself. You are done when both have moved from the Draft folder to Completed Task. The last date for salaried people is 30 September, unless FBR extends it."),
        ("Check kar ke submit karein", "Har figure ek baar phir parhein, phir dono forms khud submit karein. Kaam tab mukammal hai jab dono Draft folder se Completed Task mein chale jayein. Salary walon ki aakhri tareekh 30 September hai, jab tak FBR na barhaye."),
        ("چیک کر کے جمع کریں", "ہر عدد ایک بار پھر پڑھیں، پھر دونوں فارم خود جمع کریں۔ کام تب مکمل ہے جب دونوں Draft فولڈر سے Completed Task میں چلے جائیں۔ تنخواہ دار افراد کی آخری تاریخ 30 ستمبر ہے، جب تک ایف بی آر نہ بڑھائے۔")),
    "after": (("Record keeping", "bound to keep Income Tax Return records for six (6) years"),
        ("Afterwards", "Save the return as a PDF and keep the papers for six years. Then check that your name is on the Active Taxpayers List. Filed late? An individual can get on it by paying a surcharge of Rs 25,000."),
        ("Is ke baad", "Return ki PDF save karein aur kaghaz chhe saal rakhein. Phir dekhein ke aap ka naam Active Taxpayers List mein hai. Late file ki? Individual Rs 25,000 surcharge de kar list mein aa sakta hai."),
        ("اس کے بعد", "گوشوارے کی PDF محفوظ کریں اور کاغذ چھ سال رکھیں۔ پھر دیکھیں کہ آپ کا نام ایکٹو ٹیکس پیئر لسٹ میں ہے۔ تاخیر سے فائل کیا؟ فرد 25,000 روپے سرچارج دے کر لسٹ میں آ سکتا ہے۔")),
}
FIGURES = {"income": ("salary", "rent_income", "business_income", "allowances", "taxable_income", "tax", "donation_credit", "pension_credit", "deducted_by_employer", "other_tax"),
           "pay": ("balance",)}                             # the lines of the return that belong to a step (src/tax_return.py)


def law(name):
    section, words = STEPS[name][0]
    return next(({**c, "key_line": line} for c in retrieval.load_chunks() if c["section"].startswith(section) and (line := sections.find_words(words, c["text"]))), None)
