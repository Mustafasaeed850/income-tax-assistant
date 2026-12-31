"""Everything that can stand on a salary slip, or come with a job: is it taxed, and where the law says so.

Each item rests on words of the Income Tax Ordinance 2001. When a new Ordinance no longer has those words, the item is left out
instead of being wrong (see found() below; tests/test_pay_items.py checks them all).
"""
import re
from dataclasses import dataclass
from functools import lru_cache

from src import retrieval, sections

LANGUAGES = sections.LANGUAGES
SECOND, SIXTH = "Second Schedule – Part-I", "Sixth Schedule – Part I"


@dataclass(frozen=True)
class Item:
    name: str
    kind: str                 # taxed, partly or free
    place: str                # where the words stand: the start of the section's name
    words: str
    asked: str                # how people write it
    title: tuple              # english, roman urdu, urdu
    text: tuple


GROUPS = {"cash": ("Pay and allowances", "Tankhwah aur allowances", "تنخواہ اور الاؤنس"),
          "benefits": ("Benefits from the employer", "Company ki sahulaten", "کمپنی کی سہولتیں"),
          "funds": ("Provident fund, gratuity and pension", "Provident fund, gratuity aur pension", "پراویڈنٹ فنڈ، گریجویٹی اور پنشن"),
          "special": ("Special cases", "Khaas soortein", "خاص صورتیں")}

ITEMS = {
    "cash": [
        Item("basic", "taxed", "Section 12.", "any pay, wages or other remuneration provided to an employee", r"basic\s*(?:pay|salary)|bunyadi tan\w+|بنیادی تنخواہ",
             ("Basic pay", "Basic pay", "بنیادی تنخواہ"),
             ("All of it is taxed.", "Poori par tax lagta hai.", "پوری پر ٹیکس لگتا ہے۔")),
        Item("house_rent", "taxed", "Section 12.", "a cost of living, subsistence, rent, utilities, education, entertainment or travel allowance", r"house\s*rent|\bhra\b|rent allowance|ghar ka allowance|ہاؤس رینٹ|کرایہ الاؤنس",
             ("House rent allowance", "House rent allowance", "ہاؤس رینٹ الاؤنس"),
             ("All of it is taxed, even if you really pay rent with it.", "Poore par tax lagta hai, chahe aap waqai is se kiraya dete hon.", "پورے پر ٹیکس لگتا ہے، چاہے آپ واقعی اس سے کرایہ دیتے ہوں۔")),
        Item("utilities", "taxed", "Section 12.", "a cost of living, subsistence, rent, utilities, education, entertainment or travel allowance", r"utilit\w*\s*allowance|bijli\s*(?:ka\s*)?allowance|یوٹیلٹی",
             ("Utilities allowance", "Utilities allowance (bijli, gas)", "یوٹیلٹی الاؤنس (بجلی، گیس)"),
             ("Taxed in full.", "Poore par tax lagta hai.", "پورے پر ٹیکس لگتا ہے۔")),
        Item("conveyance", "taxed", "Section 12.", "allowance which is paid in monthly salary on fixed basis or percentage of salary", r"convey\w*|transport\w*\s*allowance|travel\w*\s*allowance|fuel\s*allowance|petrol\s*allowance|کنوینس|ٹرانسپورٹ الاؤنس|پیٹرول الاؤنس",
             ("Conveyance, travel or fuel allowance", "Conveyance, safar ya petrol allowance", "کنوینس، سفر یا پیٹرول الاؤنس"),
             ("A fixed amount every month is taxed in full, also when you use it to come to work.", "Har mahine ki fixed raqam par poora tax lagta hai, chahe aap isi se daftar aate hon.", "ہر مہینے کی مقررہ رقم پر پورا ٹیکس لگتا ہے، چاہے آپ اسی سے دفتر آتے ہوں۔")),
        Item("cost_of_living", "taxed", "Section 12.", "a cost of living, subsistence, rent, utilities, education, entertainment or travel allowance", r"cost of living|dearness|ad\s*-?hoc|mehngai|disparity|مہنگائی|ایڈہاک",
             ("Cost of living, dearness or ad hoc allowance", "Mehngai, dearness ya ad hoc allowance", "مہنگائی یا ایڈہاک الاؤنس"),
             ("Taxed in full.", "Poore par tax lagta hai.", "پورے پر ٹیکس لگتا ہے۔")),
        Item("medical", "partly", SECOND, "any medical allowance received by an employee not exceeding ten per cent of the basic salary", r"medical\s*allowance|medical|میڈیکل|طبی الاؤنس",
             ("Medical allowance", "Medical allowance", "میڈیکل الاؤنس"),
             ("Tax-free up to 10% of your basic pay, but only if your job does not also give you free treatment or pay your medical bills. What is above 10% is taxed. For example, with a basic pay of Rs 100,000 and a medical allowance of Rs 15,000, Rs 10,000 is tax-free and Rs 5,000 is taxed.",
              "Basic pay ke 10% tak tax nahi, lekin sirf tab jab job mein muft ilaaj ya medical bill ki wapsi na milti ho. 10% se upar par tax lagta hai. Misaal: basic Rs 100,000 aur medical allowance Rs 15,000 ho to Rs 10,000 tax-free hai aur Rs 5,000 par tax lagta hai.",
              "بنیادی تنخواہ کے 10٪ تک ٹیکس نہیں، لیکن صرف تب جب ملازمت میں مفت علاج یا میڈیکل بل کی واپسی نہ ملتی ہو۔ 10٪ سے اوپر پر ٹیکس لگتا ہے۔ مثال: بنیادی تنخواہ 100,000 اور میڈیکل الاؤنس 15,000 روپے ہو تو 10,000 پر ٹیکس نہیں اور 5,000 پر لگتا ہے۔")),
        Item("education", "taxed", "Section 12.", "a cost of living, subsistence, rent, utilities, education, entertainment or travel allowance", r"education\s*allowance|school\s*allowance|children'?s?\s*allowance|taleem\w*\s*allowance|تعلیمی الاؤنس",
             ("Education allowance", "Education allowance (bachon ki taleem)", "تعلیمی الاؤنس"),
             ("Taxed in full. School fees you pay yourself can lower your tax a little (section 60D), if your taxable income is below Rs 15 lakh.", "Poore par tax lagta hai. Jo school fees aap khud dete hain woh tax thora kam kar sakti hai (section 60D), agar taxable income Rs 15 lakh se kam ho.", "پورے پر ٹیکس لگتا ہے۔ جو اسکول فیس آپ خود دیتے ہیں وہ ٹیکس تھوڑا کم کر سکتی ہے (دفعہ 60D)، اگر قابلِ ٹیکس آمدن 15 لاکھ روپے سے کم ہو۔")),
        Item("entertainment", "taxed", "Section 12.", "a cost of living, subsistence, rent, utilities, education, entertainment or travel allowance", r"entertainment|mobile\s*allowance|phone\s*allowance|internet\s*allowance|special\s*allowance|meal\s*allowance|food\s*allowance|khan[ae]\s*ka\s*allowance|انٹرٹینمنٹ|موبائل الاؤنس|کھانے کا الاؤنس|اسپیشل الاؤنس",
             ("Entertainment, meal, mobile or special allowance", "Entertainment, khana, mobile ya special allowance", "انٹرٹینمنٹ، کھانا، موبائل یا اسپیشل الاؤنس"),
             ("A fixed amount with your salary is taxed, whatever its name is.", "Salary ke saath milne wali fixed raqam par tax lagta hai, naam jo bhi ho.", "تنخواہ کے ساتھ ملنے والی مقررہ رقم پر ٹیکس لگتا ہے، نام جو بھی ہو۔")),
        Item("duty", "free", "Section 12.", "shall not include any allowance solely expended in the performance of the employee’s duties", r"daily\s*allowance|\bta\s*/?\s*da\b|per\s*diem|duty\s*allowance|ٹی اے|ڈیلی الاؤنس",
             ("Daily allowance (TA/DA) for a work trip", "Daftar ke safar ka daily allowance (TA/DA)", "دفتری سفر کا ڈیلی الاؤنس (TA/DA)"),
             ("Not taxed if you really spend all of it on the employer's work. A fixed amount in the monthly salary does not count as that.", "Tax nahi, agar poori raqam waqai company ke kaam par kharch ho. Salary mein har mahine milne wali fixed raqam is mein nahi aati.", "ٹیکس نہیں، اگر پوری رقم واقعی کمپنی کے کام پر خرچ ہو۔ تنخواہ میں ہر مہینے ملنے والی مقررہ رقم اس میں نہیں آتی۔")),
        Item("bonus", "taxed", "Section 12.", "overtime payment, bonus, commission, fees, gratuity or work condition supplements", r"\bbonus|over\s*time|commission|incentive|بونس|اوور ٹائم|کمیشن",
             ("Bonus, overtime, commission", "Bonus, overtime, commission", "بونس، اوور ٹائم، کمیشن"),
             ("Taxed in full, in the year you receive it.", "Poore par tax lagta hai, usi saal jis mein mile.", "پورے پر ٹیکس لگتا ہے، اسی سال جس میں ملے۔")),
        Item("hard_work", "taxed", "Section 12.", "work condition supplements (such as for unpleasant or dangerous working conditions)", r"risk\s*allowance|hard\s*(?:ship|area)\s*allowance|danger\w*\s*allowance|night\s*allowance|shift\s*allowance|رسک الاؤنس|نائٹ الاؤنس",
             ("Risk, hardship or shift allowance", "Risk, hardship ya shift allowance", "رسک، ہارڈشپ یا شفٹ الاؤنس"),
             ("Extra pay for unpleasant or dangerous work is taxed in full.", "Mushkil ya khatarnaak kaam ki izafi raqam par poora tax lagta hai.", "مشکل یا خطرناک کام کی اضافی رقم پر پورا ٹیکس لگتا ہے۔")),
        Item("leave", "taxed", "Section 12.", "including leave pay, payment in lieu of leave", r"leave\s*(?:pay|encash\w*|fare)|\blfa\b|encashment|chhutt?i\w*\s*k[ei]\s*pais\w*|لیو|چھٹی کے پیسے|چھٹیوں کے پیسے",
             ("Leave pay and leave encashment", "Chhuttiyon ke paise (leave encashment)", "چھٹیوں کے پیسے (لیو انکیشمنٹ)"),
             ("Taxed in full.", "Poore par tax lagta hai.", "پورے پر ٹیکس لگتا ہے۔")),
        Item("leave_government", "free", SECOND, "Any sum representing encashment of leave preparatory to retirement", r"leave\s*encash\w*|encashment|\blpr\b|لیو انکیشمنٹ",
             ("Leave encashment before retirement: government and Armed Forces", "Retirement se pehle ki leave encashment: sarkari mulazim aur fauj", "ریٹائرمنٹ سے پہلے کی لیو انکیشمنٹ: سرکاری ملازم اور فوج"),
             ("Tax-free for federal and provincial employees and the Armed Forces. Not for private companies.", "Federal aur provincial mulazimeen aur fauj ke liye tax nahi. Private company ke liye nahi.", "وفاقی اور صوبائی ملازمین اور فوج کے لیے ٹیکس نہیں۔ نجی کمپنی کے لیے نہیں۔")),
        Item("reimbursed", "partly", "Section 12.", "expenditure incurred by an employee that is paid or reimbursed by the employer, other than expenditure incurred on behalf of the employer", r"reimburs\w*|bill\w*\s*(?:ki\s*)?wapsi|ری امبرس",
             ("Expenses the employer pays back", "Kharche jo company wapas karti hai", "خرچے جو کمپنی واپس کرتی ہے"),
             ("Not taxed if you spent the money on the employer's work. Taxed if it was your own expense, such as your home bills.", "Company ke kaam par kharch kiya tha to tax nahi. Apna zaati kharcha tha, jaise ghar ke bill, to tax lagta hai.", "کمپنی کے کام پر خرچ کیا تھا تو ٹیکس نہیں۔ اپنا ذاتی خرچہ تھا، جیسے گھر کے بل، تو ٹیکس لگتا ہے۔"))],
    "benefits": [
        Item("treatment", "free", SECOND, "free provision to the employee of medical treatment or hospitalization or both by an employer or the reimbursement received", r"free\s*(?:medical|treatment)|medical\s*bills?|hospital\w*|muft ilaaj|مفت علاج|میڈیکل بل",
             ("Free treatment, or medical bills paid back", "Muft ilaaj, ya medical bill ki wapsi", "مفت علاج، یا میڈیکل بل کی واپسی"),
             ("Tax-free if your terms of employment give it, the bill shows the hospital's or clinic's NTN, and the employer certifies it.", "Tax nahi, agar yeh job ki sharait mein ho, bill par hospital ya clinic ka NTN ho, aur company us ki tasdeeq kare.", "ٹیکس نہیں، اگر یہ ملازمت کی شرائط میں ہو، بل پر ہسپتال یا کلینک کا NTN ہو، اور کمپنی اس کی تصدیق کرے۔")),
        Item("car", "taxed", "Section 13.", "a motor vehicle is provided by an employer to an employee wholly or partly for the private use", r"company\s*(?:car|vehicle|ki\s*gaa?r+i)|office\s*car|کمپنی کی گاڑی",
             ("Company car for private use", "Company ki gaari, zaati istemal ke liye", "کمپنی کی گاڑی، ذاتی استعمال کے لیے"),
             ("An amount set by the tax rules is added to your salary.", "Tax rules mein tay ki hui raqam aap ki salary mein jorhi jati hai.", "ٹیکس رولز میں طے کی ہوئی رقم آپ کی تنخواہ میں جوڑی جاتی ہے۔")),
        Item("housing", "taxed", "Section 13.", "accommodation or housing is provided by an employer to an employee", r"accommodation|housing|company\s*(?:house|ka\s*ghar)|رہائش",
             ("House provided by the employer", "Company ka diya hua ghar", "کمپنی کا دیا ہوا گھر"),
             ("An amount set by the tax rules is added to your salary.", "Tax rules mein tay ki hui raqam aap ki salary mein jorhi jati hai.", "ٹیکس رولز میں طے کی ہوئی رقم آپ کی تنخواہ میں جوڑی جاتی ہے۔")),
        Item("servants", "taxed", "Section 13.", "the services of a housekeeper, driver, gardener or other domestic assistant", r"\bdriver|servant|house\s*keeper|gardener|\bmaali\b|naukar\b|ڈرائیور|مالی\b|نوکر",
             ("Driver, gardener or house help", "Driver, maali ya ghar ka mulazim", "ڈرائیور، مالی یا گھریلو ملازم"),
             ("Their pay is added to your salary, less what you pay the employer for them.", "Un ki tankhwah aap ki salary mein jorhi jati hai, us raqam ko nikal kar jo aap company ko dete hain.", "ان کی تنخواہ آپ کی تنخواہ میں جوڑی جاتی ہے، اس رقم کو نکال کر جو آپ کمپنی کو دیتے ہیں۔")),
        Item("free_utilities", "taxed", "Section 13.", "shall include the fair market value of the utilities provided", r"free\s*(?:utilit\w*|electricity|gas)|muft\s*(?:bijli|gas)|مفت بجلی",
             ("Free electricity, gas or water", "Muft bijli, gas ya pani", "مفت بجلی، گیس یا پانی"),
             ("Its market value is added to your salary, less what you pay for it.", "Is ki market value salary mein jorhi jati hai, us raqam ko nikal kar jo aap dete hain.", "اس کی مارکیٹ ویلیو تنخواہ میں جوڑی جاتی ہے، اس رقم کو نکال کر جو آپ دیتے ہیں۔")),
        Item("loan", "partly", "Section 13.", "shall not apply to loans not exceeding one million rupees", r"(?:company|employer|office|staff|interest\s*free)\w*\s*(?:se\s*)?loan|bila sood qarz|کمپنی سے قرض",
             ("Loan from the employer with little or no interest", "Company ka bila sood ya sasta loan", "کمپنی کا بلا سود یا سستا قرض"),
             ("No tax on a loan up to Rs 10 lakh. On a larger one, the interest you save against the benchmark rate is added to your salary.", "Rs 10 lakh tak ke loan par kuch nahi. Is se bara ho to benchmark rate ke muqable mein bacha hua interest salary mein jorha jata hai.", "10 لاکھ روپے تک کے قرض پر کچھ نہیں۔ اس سے بڑا ہو تو بینچ مارک ریٹ کے مقابلے میں بچا ہوا سود تنخواہ میں جوڑا جاتا ہے۔")),
        Item("loan_waived", "taxed", "Section 13.", "is waived by the employer, the amount chargeable to tax to the employee", r"loan\s*(?:waive\w*|maaf)|qarz\s*maaf|قرض معاف",
             ("Loan that the employer waives", "Loan jo company maaf kar de", "قرض جو کمپنی معاف کر دے"),
             ("The waived amount is added to your salary.", "Maaf ki hui raqam salary mein jorhi jati hai.", "معاف کی ہوئی رقم تنخواہ میں جوڑی جاتی ہے۔")),
        Item("shares", "taxed", "Section 14.", "The value of a right or option to acquire shares under an employee share scheme granted to an employee shall not be chargeable to tax", r"\bshares?\b|stock\s*option|\besop\b|شیئر",
             ("Company shares or stock options", "Company ke shares ya stock options", "کمپنی کے شیئرز یا اسٹاک آپشن"),
             ("Getting the option is not taxed. When you get the shares, their market value less what you paid is added to your salary. If you may not sell them yet, that happens when you may, or when you do.",
              "Option milne par tax nahi. Jab shares milen to un ki market value, aap ki di hui qeemat nikal kar, salary mein jorhi jati hai. Agar abhi bechne ki ijazat nahi to yeh tab hota hai jab ijazat mile ya aap bechein.",
              "آپشن ملنے پر ٹیکس نہیں۔ جب شیئرز ملیں تو ان کی مارکیٹ ویلیو، آپ کی دی ہوئی قیمت نکال کر، تنخواہ میں جوڑی جاتی ہے۔ اگر ابھی بیچنے کی اجازت نہیں تو یہ تب ہوتا ہے جب اجازت ملے یا آپ بیچیں۔")),
        Item("own_service", "free", SECOND, "free or subsidized education provided by an educational institution to the children of its employees", r"free\s*(?:food|meals?|education)|staff\s*discount|muft\s*(?:khana|taleem)|مفت کھانا|مفت تعلیم",
             ("Free food, schooling or treatment where you work", "Apne hi idare mein muft khana, taleem ya ilaaj", "اپنے ہی ادارے میں مفت کھانا، تعلیم یا علاج"),
             ("Tax-free for hotel and restaurant staff (food on duty), school staff (their children's education) and hospital staff (treatment).", "Tax nahi: hotel aur restaurant ke staff ka duty ka khana, school ke staff ke bachon ki taleem, aur hospital ke staff ka ilaaj.", "ٹیکس نہیں: ہوٹل اور ریسٹورنٹ کے عملے کا ڈیوٹی کا کھانا، اسکول کے عملے کے بچوں کی تعلیم، اور ہسپتال کے عملے کا علاج۔"))],
    "funds": [
        Item("provident", "partly", SIXTH, "contributions made by the employer in excess of one-tenth of the salary or Rs. 150,000, whichever is low", r"provident|\bpf\b|\bcpf\b|پراویڈنٹ|پرویڈنٹ",
             ("Recognised provident fund: while you work", "Recognised provident fund: naukri ke dauran", "تسلیم شدہ پراویڈنٹ فنڈ: ملازمت کے دوران"),
             ("The part cut from your own pay does not lower your tax. The employer's part is tax-free up to 10% of your salary or Rs 150,000 a year, whichever is lower. What is above that is added to your income, and so is very high interest (above one-third of your salary, or above the rate set by the government).",
              "Jo hissa aap ki apni salary se kat-ta hai woh tax kam nahi karta. Company ka hissa salary ke 10% ya saal ke Rs 150,000 tak tax-free hai, jo bhi kam ho. Is se upar ka hissa aap ki income mein jurta hai, aur bohat zyada interest bhi (salary ke ek tihai se upar, ya hukumat ke rate se upar).",
              "جو حصہ آپ کی اپنی تنخواہ سے کٹتا ہے وہ ٹیکس کم نہیں کرتا۔ کمپنی کا حصہ تنخواہ کے 10٪ یا سال کے 150,000 روپے تک ٹیکس سے آزاد ہے، جو بھی کم ہو۔ اس سے اوپر کا حصہ آپ کی آمدن میں جڑتا ہے، اور بہت زیادہ سود بھی (تنخواہ کے ایک تہائی سے اوپر، یا حکومت کے ریٹ سے اوپر)۔")),
        Item("provident_paid", "free", SECOND, "The accumulated balance due and becoming payable to an employee participating in a recognized provident fund", r"provident|\bpf\b|پراویڈنٹ|پرویڈنٹ",
             ("Recognised provident fund: when it is paid out", "Recognised provident fund: jab raqam milti hai", "تسلیم شدہ پراویڈنٹ فنڈ: جب رقم ملتی ہے"),
             ("The balance you get when you leave the job is tax-free.", "Naukri chhorne par jo jama raqam milti hai us par tax nahi.", "ملازمت چھوڑنے پر جو جمع رقم ملتی ہے اس پر ٹیکس نہیں۔")),
        Item("gp_fund", "free", SECOND, "Any payment from a provident fund to which the Provident Funds Act, 1925", r"\bgp\s*fund|\bgpf\b|general provident|جی پی فنڈ",
             ("GP fund (government employees)", "GP fund (sarkari mulazim)", "جی پی فنڈ (سرکاری ملازم)"),
             ("A payment from a fund under the Provident Funds Act, 1925 is tax-free.", "Provident Funds Act, 1925 wale fund se milne wali raqam par tax nahi.", "پراویڈنٹ فنڈز ایکٹ 1925 والے فنڈ سے ملنے والی رقم پر ٹیکس نہیں۔")),
        Item("other_fund", "partly", "Section 12.", "from a provident or other fund, to the extent to which the amount is not a repayment of contributions made by the employee", r"unrecogni[sz]ed|غیر تسلیم شدہ",
             ("Provident fund that is not recognised", "Provident fund jo recognised nahi", "پراویڈنٹ فنڈ جو تسلیم شدہ نہیں"),
             ("Your own contributions come back tax-free. The employer's part and the profit are taxed as salary. Ask HR whether your fund is recognised.", "Aap ki apni jama ki hui raqam tax ke baghair wapas aati hai. Company ka hissa aur munafa salary ki tarah taxable hai. HR se poochein ke fund recognised hai ya nahi.", "آپ کی اپنی جمع کی ہوئی رقم ٹیکس کے بغیر واپس آتی ہے۔ کمپنی کا حصہ اور منافع تنخواہ کی طرح قابلِ ٹیکس ہے۔ HR سے پوچھیں کہ فنڈ تسلیم شدہ ہے یا نہیں۔")),
        Item("gratuity", "partly", SECOND, "any payment received by way of gratuity or commutation of pension by an employee on his retirement", r"gratuity|graj?uity|گریجویٹی|گریجوئٹی",
             ("Gratuity", "Gratuity", "گریجویٹی"),
             ("At retirement or death: tax-free for government employees, and from an approved gratuity fund. Under a scheme approved by FBR it is tax-free up to Rs 300,000. Otherwise half of it is tax-free, and at most Rs 75,000. The rest is taxed.",
              "Retirement ya wafat par: sarkari mulazim ki, aur approved gratuity fund se milne wali gratuity par tax nahi. FBR ki manzoor shuda scheme mein Rs 300,000 tak tax nahi. Warna aadhi raqam tax-free hai, zyada se zyada Rs 75,000. Baqi par tax lagta hai.",
              "ریٹائرمنٹ یا وفات پر: سرکاری ملازم کی، اور منظور شدہ گریجویٹی فنڈ سے ملنے والی گریجویٹی پر ٹیکس نہیں۔ FBR کی منظور شدہ اسکیم میں 300,000 روپے تک ٹیکس نہیں۔ ورنہ آدھی رقم ٹیکس سے آزاد ہے، زیادہ سے زیادہ 75,000 روپے۔ باقی پر ٹیکس لگتا ہے۔")),
        Item("pension", "partly", "Section 12.", "the amount received by an individual from a former employer for a tax year exceeds ten million rupees", r"\bpension\b|پنشن",
             ("Pension from a former employer", "Purani company ki pension", "سابق کمپنی کی پنشن"),
             ("No tax up to Rs 1 crore a year, and none at all from the age of 70. Above Rs 1 crore, 5% of the part above it.", "Saal mein Rs 1 crore tak tax nahi, aur 70 saal ki umar se bilkul nahi. Rs 1 crore se upar wale hisse par 5%.", "سال میں 1 کروڑ روپے تک ٹیکس نہیں، اور 70 سال کی عمر سے بالکل نہیں۔ 1 کروڑ سے اوپر والے حصے پر 5٪۔")),
        Item("commutation", "free", SECOND, "Any payment in the nature of commutation of pension received from Government or under any pension scheme approved", r"commut\w*|کمیوٹیشن",
             ("Commuted pension (a lump sum)", "Commuted pension (ek saath raqam)", "کمیوٹڈ پنشن (ایک ساتھ رقم)"),
             ("Tax-free from the government or an approved pension scheme.", "Hukumat ya approved pension scheme se ho to tax nahi.", "حکومت یا منظور شدہ پنشن اسکیم سے ہو تو ٹیکس نہیں۔")),
        Item("vps", "partly", SECOND, "received from the voluntary pension system offered by a pension fund manager", r"voluntary\s*pension|\bvps\b|والنٹری پنشن",
             ("Voluntary pension fund (VPS)", "Voluntary pension fund (VPS)", "والنٹری پنشن فنڈ (VPS)"),
             ("At retirement, disability or death you can take out up to 50% tax-free. Money you pay in lowers your tax (section 63).", "Retirement, mazoori ya wafat par 50% tak raqam tax ke baghair nikal sakti hai. Jama ki hui raqam aap ka tax kam karti hai (section 63).", "ریٹائرمنٹ، معذوری یا وفات پر 50٪ تک رقم ٹیکس کے بغیر نکل سکتی ہے۔ جمع کی ہوئی رقم آپ کا ٹیکس کم کرتی ہے (دفعہ 63)۔")),
        Item("benevolent", "free", SECOND, "Any benevolent grant paid from the Benevolent Fund to the employees or members of their families", r"benevolent|بینوولنٹ",
             ("Benevolent Fund grant (government employees)", "Benevolent Fund ki grant (sarkari mulazim)", "بینوولنٹ فنڈ کی گرانٹ (سرکاری ملازم)"),
             ("Tax-free for central government employees and their families.", "Markazi hukumat ke mulazimeen aur un ke ghar walon ke liye tax nahi.", "مرکزی حکومت کے ملازمین اور ان کے گھر والوں کے لیے ٹیکس نہیں۔")),
        Item("superannuation", "free", SECOND, "Any payment from an approved superannuation fund made on the death of a beneficiary", r"superannuation|سپر اینویشن",
             ("Approved superannuation fund", "Approved superannuation fund", "منظور شدہ سپر اینویشن فنڈ"),
             ("Tax-free when it is paid on death, or as a lump sum in place of an annuity.", "Wafat par, ya annuity ki jagah ek saath milne wali raqam par tax nahi.", "وفات پر، یا اینوئٹی کی جگہ ایک ساتھ ملنے والی رقم پر ٹیکس نہیں۔")),
        Item("workers_fund", "free", SECOND, "received by him as a worker from out of the Workers Participation Fund", r"workers?'?\s*(?:profit\s*)?participation|\bwpp?f\b|ورکرز",
             ("Workers' Participation Fund", "Workers' Participation Fund", "ورکرز پارٹیسیپیشن فنڈ"),
             ("What a worker gets from it is tax-free.", "Worker ko is se jo milta hai us par tax nahi.", "ورکر کو اس سے جو ملتا ہے اس پر ٹیکس نہیں۔"))],
    "special": [
        Item("golden_handshake", "taxed", "Section 12.", "compensation for redundancy or loss of employment and golden handshake payments", r"golden\s*hand\s*shake|redundan\w*|severance|گولڈن ہینڈ",
             ("Golden handshake", "Golden handshake", "گولڈن ہینڈ شیک"),
             ("Taxed as salary. You can ask the Commissioner in writing to use your average tax rate of the last three years, if that is lower.", "Salary ki tarah tax lagta hai. Commissioner ko likh kar pichhle teen saal ka average rate lagwaya ja sakta hai, agar woh kam ho.", "تنخواہ کی طرح ٹیکس لگتا ہے۔ کمشنر کو لکھ کر پچھلے تین سال کا اوسط ریٹ لگوایا جا سکتا ہے، اگر وہ کم ہو۔")),
        Item("arrears", "taxed", "Section 12.", "any amount chargeable under the head “Salary” is paid to an employee in arrears", r"arrears?|baqaya\w*|بقایا",
             ("Arrears", "Arrears (baqaya salary)", "بقایا جات"),
             ("Taxed in the year you get them. If that puts you in a higher slab, you can ask in writing for the rates of the year you worked.", "Jis saal milein usi saal tax lagta hai. Agar is se slab barh jaye to aap likh kar us saal ke rates maang sakte hain jab kaam kiya tha.", "جس سال ملیں اسی سال ٹیکس لگتا ہے۔ اگر اس سے سلیب بڑھ جائے تو آپ لکھ کر اس سال کے ریٹ مانگ سکتے ہیں جب کام کیا تھا۔")),
        Item("tax_paid", "taxed", "Section 12.", "shall be grossed up by the amount of tax payable by the employer", r"tax[\s-]*free\s*salary|employer\s*pays?\s*(?:the\s*)?tax|company\s*tax\s*deti|ٹیکس کمپنی دیتی",
             ("Tax that the employer pays for you", "Tax jo company aap ki taraf se de", "ٹیکس جو کمپنی آپ کی طرف سے دے"),
             ("The tax it pays is added to your salary, and is taxed too.", "Company jo tax deti hai woh aap ki salary mein jurta hai, aur us par bhi tax lagta hai.", "کمپنی جو ٹیکس دیتی ہے وہ آپ کی تنخواہ میں جڑتا ہے، اور اس پر بھی ٹیکس لگتا ہے۔")),
        Item("armed_forces", "free", SECOND, "kit allowance, ration allowance, special messing allowance, SSG allowance", r"\bkit\s*allowance|ration\s*allowance|messing|\bssg\b|army\s*allowance|fauj\w*\s*allowance|فوجی الاؤنس|راشن الاؤنس",
             ("Armed Forces: kit, ration, messing, SSG and height allowance", "Fauj: kit, ration, messing, SSG aur height allowance", "فوج: کٹ، راشن، میسنگ، SSG اور ہائٹ الاؤنس"),
             ("Tax-free for Armed Forces personnel, with the other allowances named in clause 39A.", "Faujion ke liye tax nahi, clause 39A mein diye gaye baqi allowances samet.", "فوجیوں کے لیے ٹیکس نہیں، کلاز 39A میں دیے گئے باقی الاؤنس سمیت۔")),
        Item("shaheed", "free", SECOND, "from the special family pension, dependents pension or children's allowance", r"shaheed|شہید|شہداء",
             ("Families of the Shaheeds: special pension and children's allowance", "Shuhada ke ghar wale: khaas pension aur bachon ka allowance", "شہداء کے گھر والے: خصوصی پنشن اور بچوں کا الاؤنس"),
             ("Tax-free.", "Tax nahi.", "ٹیکس نہیں۔")),
        Item("judges", "free", SECOND, "The following perquisites, benefits and allowances received by a Judge", r"\bjudges?\b|judicial allowance|ججز?\b",
             ("Judges of the Supreme Court and the High Courts", "Supreme Court aur High Courts ke judge", "سپریم کورٹ اور ہائی کورٹس کے جج"),
             ("The official car, the superior judicial allowance and the transfer allowance are tax-free.", "Sarkari gaari, superior judicial allowance aur transfer allowance par tax nahi.", "سرکاری گاڑی، سپیریئر جوڈیشل الاؤنس اور ٹرانسفر الاؤنس پر ٹیکس نہیں۔")),
        Item("abroad", "free", SECOND, "Any allowance or perquisite paid or allowed as such outside Pakistan by the Government", r"foreign\s*allowance|posted\s*abroad|بیرون ملک الاؤنس",
             ("Government allowance for service abroad", "Bahar ki posting ka sarkari allowance", "بیرونِ ملک تعیناتی کا سرکاری الاؤنس"),
             ("Tax-free for a citizen who serves outside Pakistan for the Government.", "Pakistani shehri jo hukumat ke liye Pakistan se bahar kaam kare, us ke liye tax nahi.", "پاکستانی شہری جو حکومت کے لیے پاکستان سے باہر کام کرے، اس کے لیے ٹیکس نہیں۔")),
        Item("newspaper", "free", SECOND, "Any income of a newspaper employee representing Local Travelling Allowance", r"newspaper|journalist|akhbar\w*|اخبار",
             ("Newspaper employees: local travelling allowance", "Akhbar ke mulazim: local travelling allowance", "اخبار کے ملازم: لوکل ٹریولنگ الاؤنس"),
             ("Tax-free if it follows the wage board's decision.", "Wage board ke faisle ke mutabiq ho to tax nahi.", "ویج بورڈ کے فیصلے کے مطابق ہو تو ٹیکس نہیں۔")),
        Item("teachers", "taxed", "4. Tax rebate", "It is no longer available for tax year 2026 and onwards", r"teach\w*|researcher|professor|ustaad|استاد|اساتذہ",
             ("Rebate for full-time teachers and researchers", "Full-time teachers aur researchers ki riayat", "کل وقتی اساتذہ اور محققین کی رعایت"),
             ("The 25% rebate is over: it is not available from tax year 2026 on.", "25% ki riayat khatam ho chuki hai: tax year 2026 se nahi milti.", "25٪ کی رعایت ختم ہو چکی ہے: ٹیکس سال 2026 سے نہیں ملتی۔"))],
}


@lru_cache(maxsize=2)
def _found(chunks_file):
    return {item.name: chunk for items in ITEMS.values() for item in items
            if (chunk := next((c for c in retrieval.load_chunks() if c["section"].startswith(item.place) and sections.find_words(item.words, c["text"])), None))}


def found():
    """{name: the passage that the item rests on}. An item whose words are no longer in the law is not here."""
    return _found(str(retrieval.CHUNKS_FILE))


def passage(item):
    chunk = found()[item.name]
    return {**chunk, "key_line": sections.find_words(item.words, chunk["text"])}


def named(text):
    """The items a question is about: "medical allowance par tax lagta hai?" """
    return [item for items in ITEMS.values() for item in items if item.name in found() and re.search(rf"(?i)(?:{item.asked})", text)]
