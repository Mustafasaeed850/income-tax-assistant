"""A question that names a section, such as "Explain section 149" or "section 182 samjhao".

The passages are found by the number, not by a search. The simple explanations below are for local mode, which has no LLM. Each point
rests on words of the law: when a new Ordinance no longer has those words, the point is left out instead of being wrong.
"""
import re

from src import retrieval

URDU_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")
NAMED = re.compile(r"(?i)(?:\bsections?|\bsec\b\.?|\bu/s\b\.?|\bdaf[ae]?h?\b|سیکشن|دفعہ)\s*(?:no\.?|number|نمبر)?\s*(\d{1,3})\s?([a-z]{1,3}\b)?((?:\s?\(\s?\w{1,4}\s?\))*)")
ANOTHER_LAW = re.compile(r"(?i)sales\s*tax|customs|companies act|penal|\bppc\b|\bcrpc\b|excise|سیلز ٹیکس|کسٹم")
ROMAN_URDU = re.compile(r"(?i)\b(samjh\w*|kya|hai|hain|karo|karein|bata\w*|keht[ai]|mein|ka|ki|ke|matlab|mujhe|dafa)\b")

# section: [(words of the law it rests on), english, roman urdu, urdu]
EXPLAINED = {
    "12": [
        (["any pay, wages or other remuneration provided to an employee, including leave pay"],
         "Almost everything you get from your job is salary: pay, overtime, bonus, commission, leave pay and gratuity.",
         "Naukri se milne wali taqreeban har cheez salary hai: pay, overtime, bonus, commission, chhutti ke paise aur gratuity.",
         "ملازمت سے ملنے والی تقریباً ہر چیز تنخواہ ہے: پے، اوور ٹائم، بونس، کمیشن، چھٹی کے پیسے اور گریجویٹی۔"),
        (["shall not include any allowance solely expended in the performance of the employee’s duties"],
         "Allowances for rent, utilities, education or travel count too, unless they are spent only on doing your job.",
         "Rent, bijli gas, taleem ya safar ke allowance bhi shamil hain, siwaye us ke jo sirf naukri ke kaam par kharch ho.",
         "کرایے، بجلی گیس، تعلیم یا سفر کے الاؤنس بھی شامل ہیں، سوائے اس کے جو صرف ملازمت کے کام پر خرچ ہو۔"),
        (["golden handshake payments"],
         "Money you get for leaving a job, such as a golden handshake, is also salary.",
         "Naukri khatam hone par milne wali raqam, jaise golden handshake, bhi salary hai.",
         "ملازمت ختم ہونے پر ملنے والی رقم، جیسے گولڈن ہینڈ شیک، بھی تنخواہ ہے۔")],
    "60": [
        (["deductible allowance for the amount of any Zakat paid by the person in a tax year under the Zakat and Ushr Ordinance"],
         "Zakat paid under the Zakat and Ushr Ordinance is taken off your income before the tax is worked out.",
         "Zakat and Ushr Ordinance ke tehat di gayi Zakat tax lagne se pehle aap ki income se nikal di jati hai.",
         "زکوٰۃ و عشر آرڈیننس کے تحت دی گئی زکوٰۃ ٹیکس لگنے سے پہلے آپ کی آمدن سے نکال دی جاتی ہے۔"),
        (["shall not be refunded, carried forward to a subsequent tax year"],
         "What you can't use in that year is not refunded and does not move to another year.",
         "Jo hissa us saal istemal na ho, woh na wapas milta hai na agle saal jata hai.",
         "جو حصہ اس سال استعمال نہ ہو، وہ نہ واپس ملتا ہے نہ اگلے سال جاتا ہے۔")],
    "60D": [
        (["the taxable income of the individual is less than one and a half million rupees"],
         "It is an allowance for tuition fees you paid, if your taxable income is below Rs 1.5 million.",
         "Yeh tuition fee par riayat hai, agar aap ki taxable income Rs 15 lakh se kam ho.",
         "یہ ٹیوشن فیس پر رعایت ہے، اگر آپ کی قابلِ ٹیکس آمدن 15 لاکھ روپے سے کم ہو۔"),
        (["five per cent of the total tuition fee paid", "twenty-five per cent of the person’s taxable income", "multiplying sixty thousand with number of children"],
         "The limit is the lowest of three: 5% of the fees, 25% of your taxable income, or Rs 60,000 for each child.",
         "Had in teen mein se sab se kam hai: fees ka 5%, taxable income ka 25%, ya har bachay ke Rs 60,000.",
         "حد ان تین میں سے سب سے کم ہے: فیس کا 5٪، قابلِ ٹیکس آمدن کا 25٪، یا ہر بچے کے 60,000 روپے۔"),
        (["shall not be taken into account for computation of tax deduction under section 149"],
         "Your employer does not count it when deducting tax each month.",
         "Company har mahine tax kaatte waqt isay shamil nahi karti.",
         "کمپنی ہر مہینے ٹیکس کاٹتے وقت اسے شامل نہیں کرتی۔")],
    "61": [
        (["shall be entitled to a tax credit in respect of any sum paid, or any property given"],
         "A donation to one of the organisations in this section lowers your tax.",
         "Is section mein diye gaye idaron ko donation dene se aap ka tax kam hota hai.",
         "اس سیکشن میں دیے گئے اداروں کو عطیہ دینے سے آپ کا ٹیکس کم ہوتا ہے۔"),
        (["thirty per cent of the taxable income of the person for the year", "fifteen percent of the taxable income of the person for the year"],
         "It counts up to 30% of your taxable income, or 15% if you give it to an associate.",
         "Yeh taxable income ke 30% tak shamil hoti hai, ya 15% agar kisi associate ko di jaye.",
         "یہ قابلِ ٹیکس آمدن کے 30٪ تک شمار ہوتا ہے، یا 15٪ اگر کسی متعلقہ شخص (associate) کو دیا جائے۔"),
        (["only if it was paid by a crossed cheque drawn on a bank"],
         "A cash amount counts only if it was paid by a crossed cheque.",
         "Raqam sirf tab shamil hoti hai jab crossed cheque se di gayi ho.",
         "رقم صرف تب شمار ہوتی ہے جب کراسڈ چیک سے دی گئی ہو۔")],
    "63": [
        (["shall be entitled to a tax credit for a tax year in respect of any contribution or premium paid in the year"],
         "Money you pay into an approved pension fund lowers your tax.",
         "Approved pension fund mein raqam dene se aap ka tax kam hota hai.",
         "منظور شدہ پنشن فنڈ میں رقم دینے سے آپ کا ٹیکس کم ہوتا ہے۔"),
        (["twenty per cent of the eligible person’s taxable income"],
         "It counts up to 20% of your taxable income for the year.",
         "Yeh saal ki taxable income ke 20% tak shamil hoti hai.",
         "یہ سال کی قابلِ ٹیکس آمدن کے 20٪ تک شمار ہوتی ہے۔")],
    "111": [
        (["the person offers no explanation about the nature and source of the amount credited or the investment"],
         "It applies when you have money, an investment, a valuable item or spending, and can't explain where the money came from.",
         "Yeh tab lagta hai jab aap ke paas raqam, investment ya qeemti cheez ho, ya kharcha hua ho, aur paise kahan se aaye yeh sabit na ho.",
         "یہ تب لگتا ہے جب آپ کے پاس رقم، سرمایہ کاری یا قیمتی چیز ہو، یا خرچ ہوا ہو، اور پیسے کہاں سے آئے یہ ثابت نہ ہو۔"),
        (["shall be included in the person’s income chargeable to tax under the head “Income from Other Sources”"],
         "The part that is not explained is added to your income and taxed.",
         "Jis hisse ki wazahat na ho, woh aap ki income mein jama ho jata hai aur us par tax lagta hai.",
         "جس حصے کی وضاحت نہ ہو، وہ آپ کی آمدن میں جمع ہو جاتا ہے اور اس پر ٹیکس لگتا ہے۔"),
        (["through normal banking channels not exceeding five million Rupees in a tax year"],
         "Up to Rs 5 million a year sent from abroad through banks is left out, if the bank gives a certificate.",
         "Bahar se bank ke zariye saal mein Rs 50 lakh tak aayi raqam is se bahar hai, agar bank certificate de.",
         "باہر سے بینک کے ذریعے سال میں 50 لاکھ روپے تک آئی رقم اس سے باہر ہے، اگر بینک سرٹیفکیٹ دے۔")],
    "114": [
        (["whose taxable income for the year exceeds the maximum amount that is not chargeable to tax"],
         "You must file a return if your taxable income is above the tax-free limit.",
         "Agar aap ki taxable income tax-free had se zyada hai to return file karna zaroori hai.",
         "اگر آپ کی قابلِ ٹیکس آمدن ٹیکس فری حد سے زیادہ ہے تو گوشوارہ جمع کرانا ضروری ہے۔"),
        (["owns a motor vehicle having engine capacity above 1000 CC", "has obtained National Tax Number"],
         "Some people must file even with a lower income, for example if they own a car above 1000 CC or have an NTN.",
         "Kuch logon ko kam income par bhi file karna hota hai, jaise jin ke paas 1000 CC se bari gaari ya NTN ho.",
         "کچھ لوگوں کو کم آمدن پر بھی جمع کرانا ہوتا ہے، جیسے جن کے پاس 1000 سی سی سے بڑی گاڑی یا این ٹی این ہو۔"),
        (["shall be filed electronically on IRIS"],
         "The return is filed online on IRIS.", "Return online IRIS par file hoti hai.", "گوشوارہ آن لائن آئرس (IRIS) پر جمع ہوتا ہے۔"),
        (["within thirty days from the date of service of such notice"],
         "If FBR sends a notice for a missing return, you have 30 days, unless the notice gives another period.",
         "Return na hone par FBR notice bheje to 30 din milte hain, siwaye is ke ke notice mein koi aur muddat ho.",
         "گوشوارہ نہ ہونے پر ایف بی آر نوٹس بھیجے تو 30 دن ملتے ہیں، سوائے اس کے کہ نوٹس میں کوئی اور مدت ہو۔")],
    "116": [
        (["filing a return of income for any tax year shall furnish a wealth statement"],
         "Every resident individual who files a return must file a wealth statement with it.",
         "Return file karne wale har resident fard ko saath wealth statement bhi deni hoti hai.",
         "گوشوارہ جمع کرانے والے ہر رہائشی فرد کو ساتھ ویلتھ اسٹیٹمنٹ بھی دینی ہوتی ہے۔"),
        (["the person’s total assets including foreign assets and liabilities"],
         "It lists what you own and what you owe, in Pakistan and abroad.",
         "Is mein aap ke tamam asaase aur qarze likhe jate hain, Pakistan mein bhi aur bahar bhi.",
         "اس میں آپ کے تمام اثاثے اور قرضے لکھے جاتے ہیں، پاکستان میں بھی اور باہر بھی۔"),
        (["wealth statement cannot be revised after the expiry of five years"],
         "A mistake can be corrected with a revised statement, but not after five years from the return's due date.",
         "Ghalati revised statement se theek ho sakti hai, lekin return ki aakhri tareekh ke paanch saal baad nahi.",
         "غلطی نظرثانی شدہ اسٹیٹمنٹ سے ٹھیک ہو سکتی ہے، لیکن گوشوارے کی آخری تاریخ کے پانچ سال بعد نہیں۔")],
    "119": [
        (["may apply, in writing, to the Commissioner for an extension of time", "shall be made by the due date"],
         "You can ask the Commissioner in writing for more time to file, before the due date has passed.",
         "File karne ke liye mazeed waqt Commissioner se likh kar maanga ja sakta hai, aakhri tareekh guzarne se pehle.",
         "جمع کرانے کے لیے مزید وقت کمشنر سے لکھ کر مانگا جا سکتا ہے، آخری تاریخ گزرنے سے پہلے۔"),
        (["absence from Pakistan", "sickness or other misadventure"],
         "The reason can be that you are abroad, sick, or another reasonable cause.",
         "Wajah mulk se bahar hona, beemari, ya koi aur maqool wajah ho sakti hai.",
         "وجہ ملک سے باہر ہونا، بیماری، یا کوئی اور معقول وجہ ہو سکتی ہے۔"),
        (["should not exceed fifteen days from the due date"],
         "The extra time is normally up to 15 days.", "Mazeed waqt aam taur par 15 din tak hota hai.", "مزید وقت عام طور پر 15 دن تک ہوتا ہے۔")],
    "120": [
        (["shall be taken to have made an assessment of taxable income for that tax year"],
         "Once you file a complete return, the law treats it as your tax assessment for that year.",
         "Mukammal return file hone par qanoon usay hi us saal ki tax assessment maanta hai.",
         "مکمل گوشوارہ جمع ہونے پر قانون اسے ہی اس سال کی ٹیکس تشخیص مانتا ہے۔"),
        (["shall issue a notice to the taxpayer informing him of the deficiencies"],
         "If something is missing, the Commissioner sends a notice that says what to provide and by when.",
         "Kuch kam ho to Commissioner notice bhejta hai ke kya dena hai aur kab tak.",
         "کچھ کم ہو تو کمشنر کی طرف سے نوٹس آتا ہے کہ کیا دینا ہے اور کب تک۔"),
        (["the return furnished shall be treated as an invalid return as if it had not been furnished"],
         "If you do not fully answer that notice in time, it is as if you had never filed.",
         "Us notice ka waqt par poora jawab na ho to return aisi hai jaise file hi nahi hui.",
         "اس نوٹس کا وقت پر پورا جواب نہ ہو تو گوشوارہ ایسا ہے جیسے جمع ہی نہیں ہوا۔")],
    "122": [
        (["the Commissioner may amend an assessment order"],
         "It lets the Commissioner change a tax assessment that was already made.",
         "Is ke tehat Commissioner pehle se bani hui tax assessment badal sakta hai.",
         "اس کے تحت پہلے سے بنی ہوئی ٹیکس تشخیص کمشنر کی طرف سے بدلی جا سکتی ہے۔"),
        (["after the expiry of five years from the end of the financial year"],
         "The normal time limit is five years from the end of the financial year of the assessment.",
         "Aam had assessment wale maali saal ke khatam hone se paanch saal hai.",
         "عام حد تشخیص والے مالی سال کے ختم ہونے سے پانچ سال ہے۔"),
        (["unless the taxpayer has been provided with an opportunity of being heard"],
         "Nothing can be changed before you have had a chance to be heard, so always answer the notice.",
         "Aap ko sune baghair kuch nahi badla ja sakta, is liye notice ka jawab zaroor dein.",
         "آپ کو سنے بغیر کچھ نہیں بدلا جا سکتا، اس لیے نوٹس کا جواب ضرور دیں۔")],
    "137": [
        (["shall be due on the due date for furnishing the taxpayer’s return of income"],
         "The tax for a year must be paid by the due date of the return.",
         "Saal ka tax return ki aakhri tareekh tak ada karna hota hai.",
         "سال کا ٹیکس گوشوارے کی آخری تاریخ تک ادا کرنا ہوتا ہے۔"),
        (["shall be paid within thirty days from the date of service of the notice"],
         "Tax demanded by an order must be paid within 30 days of the notice.",
         "Kisi order ke tehat maanga gaya tax notice milne ke 30 din ke andar dena hota hai.",
         "کسی حکم کے تحت مانگا گیا ٹیکس نوٹس ملنے کے 30 دن کے اندر دینا ہوتا ہے۔"),
        (["in instalments of equal or varying amounts"],
         "You can ask in writing for more time or for instalments, if you show a good reason.",
         "Maqool wajah ho to likh kar mazeed waqt ya qistein maangi ja sakti hain.",
         "معقول وجہ ہو تو لکھ کر مزید وقت یا قسطیں مانگی جا سکتی ہیں۔")],
    "149": [
        (["deduct tax from the amount paid at the employee’s average rate of tax"],
         "Your employer must deduct income tax each time it pays your salary.",
         "Company ko har dafa salary dete waqt income tax kaatna hota hai.",
         "کمپنی کو ہر دفعہ تنخواہ دیتے وقت انکم ٹیکس کاٹنا ہوتا ہے۔"),
        (["A is the tax that would be payable", "B is the employee’s estimated income under the head “Salary” for that year"],
         "The rate is the tax on your estimated salary for the whole year, divided by that salary.",
         "Rate aise nikalta hai: poore saal ki andazan salary par jo tax banta hai, usay us salary par taqseem karein.",
         "شرح ایسے نکلتی ہے: پورے سال کی اندازاً تنخواہ پر جو ٹیکس بنتا ہے، اسے اس تنخواہ پر تقسیم کریں۔"),
        (["any excess deduction or deficiency arising out of any previous deduction"],
         "If too much or too little was deducted before, it is adjusted in later months.",
         "Pehle zyada ya kam kata ho to baad ke mahinon mein barabar kiya jata hai.",
         "پہلے زیادہ یا کم کٹا ہو تو بعد کے مہینوں میں برابر کیا جاتا ہے۔"),
        (["tax credit admissible under section 61 and 63 during the tax year after obtaining documentary evidence"],
         "Give your employer proof of donations and pension payments, so that they are counted.",
         "Donation aur pension ki adaigi ka saboot company ko dein taake woh shamil ho.",
         "عطیات اور پنشن کی ادائیگی کا ثبوت کمپنی کو دیں تاکہ وہ شامل ہو۔")],
    "170": [
        (["may apply to the Commissioner for a refund of the excess"],
         "If you paid more tax than you owed, you can apply to get the extra back.",
         "Agar tax zyada diya gaya ho to izafi raqam wapas lene ki darkhwast di ja sakti hai.",
         "اگر ٹیکس زیادہ دیا گیا ہو تو اضافی رقم واپس لینے کی درخواست دی جا سکتی ہے۔"),
        (["made within three years of the later of"],
         "Apply within three years of the assessment or of the payment, whichever is later.",
         "Darkhwast assessment ya adaigi, jo baad mein ho, us ke teen saal ke andar dein.",
         "درخواست تشخیص یا ادائیگی، جو بعد میں ہو، اس کے تین سال کے اندر دیں۔"),
        (["within sixty days of receipt of a refund application"],
         "The Commissioner must decide in writing within 60 days. Other tax you owe is taken off first.",
         "Commissioner ko 60 din mein likh kar faisla dena hota hai. Aap par koi aur tax baqi ho to pehle woh kat-ta hai.",
         "کمشنر کو 60 دن میں لکھ کر فیصلہ دینا ہوتا ہے۔ آپ پر کوئی اور ٹیکس باقی ہو تو پہلے وہ کٹتا ہے۔")],
    "177": [
        (["may call for any record or documents including books of accounts"],
         "It lets the Commissioner ask for your records and check your tax affairs (an audit).",
         "Is ke tehat Commissioner aap ka record mangwa kar tax ke mamlaat check kar sakta hai (audit).",
         "اس کے تحت کمشنر کی طرف سے آپ کا ریکارڈ منگوا کر ٹیکس کے معاملات چیک ہو سکتے ہیں (آڈٹ)۔"),
        (["the reasons shall be communicated to the taxpayer"],
         "You must be told the reasons.", "Aap ko wajah batana zaroori hai.", "آپ کو وجہ بتانا ضروری ہے۔"),
        (["after expiry of six years from the end of the tax year to which they relate"],
         "Records can't be asked for after six years from the end of the tax year.",
         "Tax year khatam hone ke chhe saal baad record nahi maanga ja sakta.",
         "ٹیکس سال ختم ہونے کے چھ سال بعد ریکارڈ نہیں مانگا جا سکتا۔")],
    "181A": [
        (["power to institute active taxpayers’ list"],
         "It lets FBR keep the Active Taxpayers List. A person on that list is what people call a \"filer\".",
         "Is ke tehat FBR Active Taxpayers List rakhta hai. Is list mein shamil shakhs ko aam zaban mein \"filer\" kehte hain.",
         "اس کے تحت ایف بی آر ایکٹو ٹیکس پیئر لسٹ رکھتا ہے۔ اس فہرست میں شامل شخص کو عام زبان میں \"فائلر\" کہتے ہیں۔")],
    "182": [
        (["0.1% of the tax payable in respect of that tax year for each day of default", "rupees one thousand for each day of default"],
         "Late return: the higher of 0.1% of the tax payable or Rs 1,000, for each day.",
         "Late return: har din tax ka 0.1% ya Rs 1,000, jo zyada ho.",
         "تاخیر سے گوشوارہ: ہر دن ٹیکس کا 0.1٪ یا 1,000 روپے، جو زیادہ ہو۔"),
        (["minimum penalty is rupees ten thousand for an individual having seventy-five percent or more income from salary", "maximum penalty shall not exceed two hundred percent of tax payable"],
         "If at least 75% of your income is salary, it is at least Rs 10,000. It can't be more than 200% of the tax payable.",
         "Agar kam se kam 75% income salary hai to jurmana kam se kam Rs 10,000 hai. Yeh tax ke 200% se zyada nahi ho sakta.",
         "اگر کم از کم 75٪ آمدن تنخواہ ہے تو جرمانہ کم از کم 10,000 روپے ہے۔ یہ ٹیکس کے 200٪ سے زیادہ نہیں ہو سکتا۔"),
        (["reduced by 75%, 50% and 25% if the return is filed within one, two and three months"],
         "It is cut by 75%, 50% or 25% if you file within one, two or three months of the due date.",
         "Aakhri tareekh ke ek, do ya teen mahine ke andar file ho jaye to yeh 75%, 50% ya 25% kam ho jata hai.",
         "آخری تاریخ کے ایک، دو یا تین مہینے کے اندر جمع ہو جائے تو یہ 75٪، 50٪ یا 25٪ کم ہو جاتا ہے۔"),
        (["no penalty shall be payable unless an order in writing is passed"],
         "A penalty needs a written order, after you had a chance to be heard.",
         "Jurmane ke liye likha hua order zaroori hai, aur us se pehle aap ko sunna bhi.",
         "جرمانے کے لیے لکھا ہوا حکم ضروری ہے، اور اس سے پہلے آپ کو سننا بھی۔")],
}
LANGUAGES = ("english", "roman_urdu", "urdu")


def chunks(number):
    return [c for c in retrieval.load_chunks() if c["doc_id"] == "ordinance" and c["section"].startswith(f"Section {number}.")]


def named(question):
    """(number, sub-section) that the question names: ("114", "4"), else None. The section may not exist."""
    m = NAMED.search(question.translate(URDU_DIGITS))
    if not m or ANOTHER_LAW.search(question):
        return None
    letters = (m[2] or "").upper()
    if letters and not chunks(m[1] + letters):              # "section 63 ka matlab": "ka" is a word, not part of the number
        letters = ""
    sub = re.match(r"\s?\(\s?(\d+[A-Za-z]*)", m[3])
    return m[1] + letters, sub[1].upper() if sub else None


def find_words(words, text):
    """Where the law has these words, whatever brackets and line breaks stand between them. As printed, or None."""
    m = re.search(r"[\W_]+".join(re.findall(r"\w+", words)), text)
    return m[0] if m else None


def passages(number, sub=None, question="", limit=4):
    """The parts of the section to read: the sub-section that was asked about, the start, and what fits the question best."""
    all_of_it = chunks(number)
    if len(all_of_it) <= limit:
        return all_of_it
    chosen = [c for c in all_of_it if sub and re.search(rf"(?:^|[\n\[]|— ?)\(({re.escape(sub)})\)", c["text"].split("\n", 1)[-1], re.I)][:2] + all_of_it[:1]
    ids = {c["chunk_id"] for c in all_of_it}
    chosen += [c for c in retrieval.search_bm25(question, len(retrieval.load_chunks())) if c["chunk_id"] in ids] + all_of_it
    chosen = list({c["chunk_id"]: c for c in chosen}.values())[:limit]
    return [c for c in all_of_it if c in chosen]


def explain(number, language, sub=None):
    """(points, passages): each point ends with the number of the passage that proves it, and the passage has the words to highlight."""
    points, used = [], []
    for words, *said in EXPLAINED.get(number, []):
        found = [next(((c, line) for c in chunks(number) if (line := find_words(w, c["text"]))), None) for w in words]
        if all(found):
            used += found
            points.append((said[LANGUAGES.index(language)], [c["chunk_id"] for c, _ in found]))
    asked = {c["chunk_id"] for c in passages(number, sub) if sub and find_words(f"({sub})", c["text"])}
    keep = [c for c in chunks(number) if c["chunk_id"] in asked | {c["chunk_id"] for c, _ in used}]
    place = {c["chunk_id"]: i for i, c in enumerate(keep, 1)}
    lines = {}
    for c, line in used:
        lines.setdefault(c["chunk_id"], line)
    text = [point + " " + "".join(f"[{n}]" for n in dict.fromkeys(place[i] for i in ids)) for point, ids in points]
    return text, [{**c, "key_line": lines.get(c["chunk_id"])} for c in keep]
