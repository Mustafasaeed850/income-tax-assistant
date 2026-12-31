"""Simple words for every part of the law that the app shows, in English, Roman Urdu and Urdu. No LLM is involved.

The points come from three places: src/sections.py (17 sections), src/pay_items.py (allowances and benefits) and MORE below. Each one
rests on words of the document. When a new law no longer has those words, the point is left out instead of being wrong.
"""
import re

from src import pay_items, retrieval, sections

# start of a passage's section: [(words it rests on), english, roman urdu, urdu]
MORE = {
    "Section 4AB.": [
        (["at the rate of ten percent of the income tax imposed under Division I", "where the taxable income exceeds rupees ten million"],
         "Above a taxable income of Rs 1 crore, 10% is added to the income tax.",
         "Rs 1 crore se zyada taxable income par income tax ka 10% aur lagta hai.",
         "1 کروڑ روپے سے زیادہ قابلِ ٹیکس آمدن پر انکم ٹیکس کا 10٪ اور لگتا ہے۔"),
        (["in case of an individual deriving income chargeable under the head “Salary”, no surcharge shall be payable"],
         "People with a salary do not pay this surcharge.", "Salary walon par yeh surcharge nahi lagta.", "تنخواہ دار افراد پر یہ سرچارج نہیں لگتا۔")],
    "Section 13.": [
        (["shall not apply to loans not exceeding one million rupees"],
         "A cheap loan from your employer counts as a benefit once it is above Rs 10 lakh.",
         "Company ka sasta loan Rs 10 lakh se zyada ho to sahulat ginta hai.",
         "کمپنی کا سستا قرض 10 لاکھ روپے سے زیادہ ہو تو سہولت شمار ہوتا ہے۔"),
        (["the fair market value of the perquisite"],
         "Any other benefit from your employer is added to your salary at its market value, less what you paid for it.",
         "Company ki koi bhi aur sahulat apni market value par salary mein jurti hai, us raqam ko nikal kar jo aap ne di.",
         "کمپنی کی کوئی بھی اور سہولت اپنی مارکیٹ ویلیو پر تنخواہ میں جڑتی ہے، اس رقم کو نکال کر جو آپ نے دی۔")],
    "Section 63A.": [
        (["An individual shall be entitled to a tax credit for a tax year in respect of any profit on debt", "advanced by Government or the Local Government"],
         "If you took a loan from a bank, the government or a listed company to buy or build your own home, the interest you pay lowers your tax.",
         "Apna ghar khareedne ya banane ke liye bank, sarkar ya listed company se loan liya ho, to us ka jo interest aap dete hain woh aap ka tax kam karta hai.",
         "اپنا گھر خریدنے یا بنانے کے لیے بینک، حکومت یا لسٹڈ کمپنی سے قرض لیا ہو، تو اس کا جو سود آپ دیتے ہیں وہ آپ کا ٹیکس کم کرتا ہے۔"),
        (["one personal house having land area up to two thousand five hundred square feet or flat having total area up to two thousand square feet"],
         "It is only for one home of your own: a house on land of up to 2,500 square feet, or a flat of up to 2,000 square feet.",
         "Yeh sirf apne aik ghar ke liye hai: 2,500 square feet tak ki zameen par ghar, ya 2,000 square feet tak ka flat.",
         "یہ صرف اپنے ایک گھر کے لیے ہے: 2,500 مربع فٹ تک کی زمین پر گھر، یا 2,000 مربع فٹ تک کا فلیٹ۔"),
        (["thirty per cent of the person"],
         "Interest counts up to 30% of your taxable income for the year.", "Interest saal ki taxable income ke 30% tak ginta hai.", "سود سال کی قابلِ ٹیکس آمدن کے 30٪ تک گنا جاتا ہے۔"),
        (["shall not be entitled to tax credit under this section for any profit deductible under section 15A"],
         "Interest that you already take off rent income (section 15A) does not count again here.",
         "Jo interest aap kiraye ki income mein se nikal chuke hain (section 15A), woh yahan dobara nahi ginta.",
         "جو سود آپ کرائے کی آمدن میں سے نکال چکے ہیں (دفعہ 15A)، وہ یہاں دوبارہ نہیں گنا جاتا۔"),
        (["another house or flat under this section during the subsequent fifteen tax years"],
         "After claiming it for one home, you cannot claim it for another one for 15 tax years.",
         "Aik ghar par yeh lene ke baad 15 tax years tak doosre ghar par nahi mil sakta.",
         "ایک گھر پر یہ لینے کے بعد 15 ٹیکس سال تک دوسرے گھر پر نہیں مل سکتا۔")],
    "Section 15.": [
        (["The rent received or receivable by a person for a tax year"],
         "Rent you get for a house, shop or land is taxed as income from property.",
         "Makaan, dukaan ya zameen ka jo kiraya aap ko milta hai us par property ki income ke tor par tax lagta hai.",
         "مکان، دکان یا زمین کا جو کرایہ آپ کو ملتا ہے اس پر جائیداد کی آمدن کے طور پر ٹیکس لگتا ہے۔"),
        (["the person shall be treated as having derived the fair market rent"],
         "If you charge less than the market rent, you can be taxed on the market rent.",
         "Agar aap market se kam kiraya lete hain to tax market wale kiraye par lag sakta hai.",
         "اگر آپ مارکیٹ سے کم کرایہ لیتے ہیں تو ٹیکس مارکیٹ والے کرائے پر لگ سکتا ہے۔")],
    "Section 15A.": [
        (["an allowance equal to one-fifth of the rent chargeable to tax"],
         "One-fifth of the rent is taken off for repairs, whatever you really spent.",
         "Kiraye ka paanchwan hissa marammat ke liye nikal jata hai, chahe asal kharcha kuch bhi ho.",
         "کرائے کا پانچواں حصہ مرمت کے لیے نکل جاتا ہے، چاہے اصل خرچہ کچھ بھی ہو۔"),
        (["any premium paid or payable by the person in the year to insure the building", "any local rate, tax, charge or cess in respect of the property", "to acquire, construct, renovate, extend or reconstruct the property"],
         "The building's insurance, property tax, and the interest on a loan for that property are also taken off. Keep the receipts.",
         "Building ki insurance, property tax, aur us property ke loan ka interest bhi nikalta hai. Raseedein rakhein.",
         "عمارت کی انشورنس، پراپرٹی ٹیکس، اور اس جائیداد کے قرض کا سود بھی نکلتا ہے۔ رسیدیں رکھیں۔"),
        (["any expenditure, not exceeding four per cent of the rent chargeable to tax"],
         "Costs of collecting and managing the rent count up to 4% of it.", "Kiraya wasool karne aur dekh bhaal ka kharcha kiraye ke 4% tak nikalta hai.", "کرایہ وصول کرنے اور دیکھ بھال کا خرچہ کرائے کے 4٪ تک نکلتا ہے۔"),
        (["an allowance equal to the unpaid rent"],
         "Rent that a tenant never paid can be taken off, under strict conditions.", "Jo kiraya kirayedar ne diya hi nahi woh bhi nikal sakta hai, sakht sharton ke saath.", "جو کرایہ کرایہ دار نے دیا ہی نہیں وہ بھی نکل سکتا ہے، سخت شرطوں کے ساتھ۔")],
    "Section 18.": [
        (["the profits and gains of any business carried on by a person at any time in the year"],
         "Profit from any business you ran during the year is taxed as business income.",
         "Saal mein aap ne jo bhi business kiya us ke munafe par business income ke tor par tax lagta hai.",
         "سال میں آپ نے جو بھی کاروبار کیا اس کے منافع پر کاروباری آمدن کے طور پر ٹیکس لگتا ہے۔")],
    "Section 20.": [
        (["for any expenditure incurred by the person in the year wholly and exclusively for the purposes of business"],
         "Expenses made only for the business are taken off before tax. Petrol or meals for yourself or your home are not.",
         "Sirf business ke liye kiye gaye kharche tax se pehle nikalte hain. Apna ya ghar ka petrol aur khana nahi.",
         "صرف کاروبار کے لیے کیے گئے خرچے ٹیکس سے پہلے نکلتے ہیں۔ اپنا یا گھر کا پیٹرول اور کھانا نہیں۔")],
    "Section 56.": [
        (["chargeable to tax under any other head of income except income under the head salary"],
         "A loss, for example from a business, can't be used to lower the tax on your salary.",
         "Nuqsan, jaise business ka, salary ka tax kam karne ke liye istemal nahi ho sakta.",
         "نقصان، جیسے کاروبار کا، تنخواہ کا ٹیکس کم کرنے کے لیے استعمال نہیں ہو سکتا۔")],
    "Section 82.": [
        (["one hundred and eighty-three days or more in the tax year"],
         "You are a resident for tax if you are in Pakistan for 183 days or more in the tax year.",
         "Agar aap tax year mein 183 din ya zyada Pakistan mein hon to tax ke liye resident hain.",
         "اگر آپ ٹیکس سال میں 183 دن یا زیادہ پاکستان میں ہوں تو ٹیکس کے لیے رہائشی ہیں۔"),
        (["being a citizen of Pakistan is not present in any other country for more than one hundred and eighty-two days"],
         "A citizen who is not in any one other country for more than 182 days, or is not a resident taxpayer of another country, is a resident too.",
         "Pakistani shehri jo kisi ek aur mulk mein 182 din se zyada na rahe, ya kisi aur mulk ka resident taxpayer na ho, woh bhi resident hai.",
         "پاکستانی شہری جو کسی ایک اور ملک میں 182 دن سے زیادہ نہ رہے، یا کسی اور ملک کا رہائشی ٹیکس دہندہ نہ ہو، وہ بھی رہائشی ہے۔")],
    "Section 116A.": [
        (["having foreign income of not less than ten thousand United States dollars", "foreign assets with a value of not less than one hundred thousand United States dollars"],
         "With foreign income of US$ 10,000 or more, or foreign assets of US$ 100,000 or more, you also file a statement of them.",
         "Agar bahar ki income US$ 10,000 ya zyada, ya bahar ke assets US$ 100,000 ya zyada hon, to un ki alag statement bhi jama karni hoti hai.",
         "اگر باہر کی آمدن 10,000 امریکی ڈالر یا زیادہ، یا باہر کے اثاثے 100,000 ڈالر یا زیادہ ہوں، تو ان کی الگ اسٹیٹمنٹ بھی جمع کرنی ہوتی ہے۔"),
        (["who has failed to do so to furnish the foreign income and assets statement on the date specified in the notice"],
         "If you did not file it, you can be sent a notice with a date.", "Jama na ki ho to tareekh ke saath notice aa sakta hai.", "جمع نہ کی ہو تو تاریخ کے ساتھ نوٹس آ سکتا ہے۔")],
    "Section 118.": [
        (["on or before the 30 day of September next following the end of the tax year"],
         "A salaried person files the return by 30 September after the tax year ends.",
         "Salary wala shakhs tax year khatam hone ke baad 30 September tak return jama karta hai.",
         "تنخواہ دار فرد ٹیکس سال ختم ہونے کے بعد 30 ستمبر تک گوشوارہ جمع کراتا ہے۔"),
        (["Where salary income for the tax year is five hundred thousand rupees or more"],
         "With a salary of Rs 5 lakh a year or more, you file online, with proof of the tax deducted and a wealth statement.",
         "Salary saal mein Rs 5 lakh ya zyada ho to return online jama hoti hai, tax kat-ne ke saboot aur wealth statement ke saath.",
         "تنخواہ سال میں 5 لاکھ روپے یا زیادہ ہو تو گوشوارہ آن لائن جمع ہوتا ہے، ٹیکس کٹنے کے ثبوت اور ویلتھ اسٹیٹمنٹ کے ساتھ۔"),
        (["A return required to be furnished by a notice issued under section 117 shall be furnished by the due date specified in the notice"],
         "If a notice asks for a return, its own date counts.", "Agar notice mein return maangi gayi ho to notice ki tareekh chalti hai.", "اگر نوٹس میں گوشوارہ مانگا گیا ہو تو نوٹس کی تاریخ چلتی ہے۔")],
    "Section 138.": [
        (["a notice in the prescribed form requiring him to pay the said amount within such time"],
         "If tax is due, you first get a notice with a time to pay.", "Tax baqi ho to pehle notice aata hai jis mein ada karne ka waqt hota hai.", "ٹیکس باقی ہو تو پہلے نوٹس آتا ہے جس میں ادا کرنے کا وقت ہوتا ہے۔"),
        (["attachment and sale of any movable or immovable property of the taxpayer", "arrest of the taxpayer and his detention in prison for a period not exceeding six months"],
         "If it is still not paid, property can be taken and sold, and the law even allows arrest for up to six months.",
         "Phir bhi ada na ho to jaidad zabt kar ke bechi ja sakti hai, aur qanoon chhe mahine tak giraftari ki bhi ijazat deta hai.",
         "پھر بھی ادا نہ ہو تو جائیداد ضبط کر کے بیچی جا سکتی ہے، اور قانون چھ مہینے تک گرفتاری کی بھی اجازت دیتا ہے۔")],
    "Section 147.": [
        (["income subject to deduction of tax at source under section 149"],
         "Advance tax is tax paid during the year. A salary is left out, because your employer already deducts its tax.",
         "Advance tax saal ke dauran diya jata hai. Salary is mein nahi aati, kyunke us ka tax company pehle hi kaat-ti hai.",
         "ایڈوانس ٹیکس سال کے دوران دیا جاتا ہے۔ تنخواہ اس میں نہیں آتی، کیونکہ اس کا ٹیکس کمپنی پہلے ہی کاٹتی ہے۔"),
        (["is less than one million rupees"],
         "It does not apply to you if your other income was below Rs 10 lakh.", "Agar aap ki doosri income Rs 10 lakh se kam thi to yeh aap par laagu nahi.", "اگر آپ کی دوسری آمدن 10 لاکھ روپے سے کم تھی تو یہ آپ پر لاگو نہیں۔"),
        (["in respect of the September quarter, on or before the 15th day of September"],
         "An individual pays it in four parts, the first by 15 September.", "Individual isay chaar hisson mein deta hai, pehla 15 September tak.", "فرد اسے چار حصوں میں دیتا ہے، پہلا 15 ستمبر تک۔")],
    "Section 151.": [
        (["a banking company or financial institution pays any profit on a debt, being an account or deposit"],
         "The bank takes tax from the profit on your account or deposit before you get it. The same goes for National Savings.",
         "Bank aap ke account ya deposit ke munafe se tax pehle hi kaat leta hai. National Savings par bhi yehi hota hai.",
         "بینک آپ کے اکاؤنٹ یا ڈپازٹ کے منافع سے ٹیکس پہلے ہی کاٹ لیتا ہے۔ نیشنل سیونگز پر بھی یہی ہوتا ہے۔"),
        (["as reduced by the amount of Zakat"], "Zakat taken by the bank is subtracted first.", "Bank ki kaati hui Zakat pehle nikali jati hai.", "بینک کی کاٹی ہوئی زکوٰۃ پہلے نکالی جاتی ہے۔"),
        (["Tax deductible under this section shall be a minimum tax on the profit on debt"],
         "That tax is a minimum: in general you don't get it back.", "Yeh kam se kam tax hai: aam tor par wapas nahi milta.", "یہ کم از کم ٹیکس ہے: عام طور پر واپس نہیں ملتا۔")],
    "Section 168.": [
        (["shall be treated as tax paid by the person from whom the tax was collected or deducted"],
         "Tax that was already taken from you, such as on a phone bill or a car, counts as tax you have paid.",
         "Jo tax aap se pehle hi liya ja chuka hai, jaise phone bill ya gaari par, woh aap ka diya hua tax ginta hai.",
         "جو ٹیکس آپ سے پہلے ہی لیا جا چکا ہے، جیسے فون بل یا گاڑی پر، وہ آپ کا دیا ہوا ٹیکس شمار ہوتا ہے۔"),
        (["shall be refunded to the taxpayer in accordance with section 170"], "What is more than your tax comes back as a refund.", "Jo aap ke tax se zyada ho woh refund mein wapas aata hai.", "جو آپ کے ٹیکس سے زیادہ ہو وہ ریفنڈ میں واپس آتا ہے۔")],
    "Section 174.": [
        (["shall be maintained for six years after the end of the tax year to which they relate"],
         "Keep your slips, receipts and other records for six years after the tax year.",
         "Apni slips, raseedein aur baqi record tax year ke baad chhe saal tak sambhal kar rakhein.",
         "اپنی سلپس، رسیدیں اور باقی ریکارڈ ٹیکس سال کے بعد چھ سال تک سنبھال کر رکھیں۔"),
        (["to provide a receipt, or other record or evidence of the transaction"],
         "An expense without a receipt can be refused.", "Raseed ke baghair kharcha radd ho sakta hai.", "رسید کے بغیر خرچہ رد ہو سکتا ہے۔")],
    "Section 176.": [
        (["any information relevant to any tax leviable under this Ordinance"],
         "FBR can ask anyone in writing for information or records about tax.", "FBR kisi se bhi likh kar tax ki maloomat ya record maang sakta hai.", "ایف بی آر کسی سے بھی لکھ کر ٹیکس کی معلومات یا ریکارڈ مانگ سکتا ہے۔"),
        (["to attend at the time and place designated in the notice"], "It can also call you to an office. Answer by the date in the notice.", "Woh daftar bhi bula sakta hai. Notice ki tareekh tak jawab dein.", "وہ دفتر بھی بلا سکتا ہے۔ نوٹس کی تاریخ تک جواب دیں۔")],
    "Section 182A.": [
        (["not be included in the active taxpayers' list for the year for which return was not filed within the due date"],
         "File after the last date and you are not on the Active Taxpayers List for that year, so you are not a \"filer\".",
         "Aakhri tareekh ke baad file karein to us saal Active Taxpayers List mein nahi aate, yani \"filer\" nahi rehte.",
         "آخری تاریخ کے بعد فائل کریں تو اس سال ایکٹو ٹیکس پیئر لسٹ میں نہیں آتے، یعنی \"فائلر\" نہیں رہتے۔"),
        (["twenty-five thousand in case of an individual"], "An individual gets back on it by paying a surcharge of Rs 25,000.", "Individual Rs 25,000 surcharge de kar wapas aa sakta hai.", "فرد 25,000 روپے سرچارج دے کر واپس آ سکتا ہے۔"),
        (["he shall not purchase, acquire, or otherwise obtain ownership or beneficial interest in any property for a period of six months"],
         "Or without the surcharge, by promising in writing not to buy any property for six months.",
         "Ya surcharge ke baghair, yeh likh kar de kar ke chhe mahine koi property nahi khareedenge.",
         "یا سرچارج کے بغیر، یہ لکھ کر دے کر کہ چھ مہینے کوئی جائیداد نہیں خریدیں گے۔"),
        (["not be issued refund during the period the person is not included in the active taxpayers’ list"],
         "While you are not on the list, you get no refund.", "Jab tak list mein nahi, refund nahi milta.", "جب تک لسٹ میں نہیں، ریفنڈ نہیں ملتا۔")],
    "Section 231AB.": [
        (["0.8% of the cash withdrawal from a person whose name is not appearing in the active taxpayers’ list", "exceeding fifty thousand rupees"],
         "A person who is not a filer pays 0.8% when they take out more than Rs 50,000 in cash in a day.",
         "Jo filer nahi, woh ek din mein Rs 50,000 se zyada cash nikale to 0.8% deta hai.",
         "جو فائلر نہیں، وہ ایک دن میں 50,000 روپے سے زیادہ کیش نکالے تو 0.8٪ دیتا ہے۔")],
    "Section 231B.": [
        (["shall collect advance tax at the time of registration of a motor vehicle"],
         "You pay advance tax when a car is registered. It depends on the engine or the value.",
         "Gaari register hote waqt advance tax lagta hai. Yeh engine ya qeemat par hota hai.",
         "گاڑی رجسٹر ہوتے وقت ایڈوانس ٹیکس لگتا ہے۔ یہ انجن یا قیمت پر ہوتا ہے۔"),
        (["shall be made on transfer of vehicles after five years from the date of first registration in Pakistan"],
         "Five years after the first registration there is none on a transfer.", "Pehli registration ke paanch saal baad transfer par yeh nahi lagta.", "پہلی رجسٹریشن کے پانچ سال بعد ٹرانسفر پر یہ نہیں لگتا۔"),
        (["Every manufacturer of a motor vehicle shall collect, at the time of sale of a motor car or jeep, advance tax"],
         "On a new local car the maker collects it when you buy it.", "Nayi local gaari par company khareedte waqt yeh tax leti hai.", "نئی مقامی گاڑی پر کمپنی خریدتے وقت یہ ٹیکس لیتی ہے۔")],
    "Section 234.": [
        (["Any person at the time of collecting motor vehicle tax shall also collect advance tax"],
         "Advance income tax is paid with the yearly token tax of a car.", "Gaari ke salana token tax ke saath advance income tax bhi diya jata hai.", "گاڑی کے سالانہ ٹوکن ٹیکس کے ساتھ ایڈوانس انکم ٹیکس بھی دیا جاتا ہے۔")],
    "Section 236.": [
        (["telephone bill of a subscriber"], "Advance tax is taken on phone bills, mobile cards and internet.", "Phone bill, mobile card aur internet par advance tax liya jata hai.", "فون بل، موبائل کارڈ اور انٹرنیٹ پر ایڈوانس ٹیکس لیا جاتا ہے۔")],
    "Section 236C.": [
        (["shall collect from the seller or transferor advance tax"],
         "Someone who sells a house, flat or plot pays advance tax when the sale is registered.",
         "Ghar, flat ya plot bechne wala registration ke waqt advance tax deta hai.",
         "گھر، فلیٹ یا پلاٹ بیچنے والا رجسٹریشن کے وقت ایڈوانس ٹیکس دیتا ہے۔")],
    "Section 236K.": [
        (["collect from the purchaser or transferee advance tax"],
         "Someone who buys a house, flat or plot pays advance tax when it is registered.",
         "Ghar, flat ya plot khareedne wala registration ke waqt advance tax deta hai.",
         "گھر، فلیٹ یا پلاٹ خریدنے والا رجسٹریشن کے وقت ایڈوانس ٹیکس دیتا ہے۔"),
        (["The advance tax collected under sub-section (1) shall be adjustable"],
         "It counts towards your tax for the year.", "Yeh aap ke saal ke tax mein se minha ho jata hai.", "یہ آپ کے سال کے ٹیکس میں سے منہا ہو جاتا ہے۔")],
    "Section 236Y.": [
        (["who has completed a credit card or debit card or prepaid card transaction with a person outside Pakistan"],
         "Paying someone abroad by card brings advance tax, which the bank collects.", "Card se bahar mulk payment karne par bank advance tax leta hai.", "کارڈ سے بیرونِ ملک ادائیگی کرنے پر بینک ایڈوانس ٹیکس لیتا ہے۔"),
        (["The advance tax collected under this section shall be adjustable"], "It counts towards your tax for the year.", "Yeh aap ke saal ke tax mein se minha ho jata hai.", "یہ آپ کے سال کے ٹیکس میں سے منہا ہو جاتا ہے۔")],
    "First Schedule – Part I, Division I": [
        (["exceeds seventy-five per cent of his taxable income"],
         "The lower salary rates are for people whose salary is more than 75% of their taxable income. Others pay the higher rates in the first table.",
         "Salary wale kam rates un ke liye hain jin ki salary taxable income ke 75% se zyada ho. Baqi log pehli table ke zyada rates dete hain.",
         "تنخواہ والے کم ریٹ ان کے لیے ہیں جن کی تنخواہ قابلِ ٹیکس آمدن کے 75٪ سے زیادہ ہو۔ باقی لوگ پہلی ٹیبل کے زیادہ ریٹ دیتے ہیں۔"),
        (["exceeds Rs. 1,200,000/- but does not exceed Rs. 2,200,000/- Rs. 6,000 + 11% of the amount exceeding"],
         "Each rate applies only to the part of the income above that step, not to all of it. Up to Rs 6 lakh a year there is no tax.",
         "Har rate sirf us step se upar wale hisse par lagta hai, poori income par nahi. Saal ke Rs 6 lakh tak tax nahi.",
         "ہر ریٹ صرف اس درجے سے اوپر والے حصے پر لگتا ہے، پوری آمدن پر نہیں۔ سال کے 6 لاکھ روپے تک ٹیکس نہیں۔")],
    "Second Schedule – Part-I": [
        (["Any income of the following funds and institution"],
         "This is about the funds themselves: the income of a provident, gratuity or pension fund is not taxed inside the fund. What you get from it has its own rule.",
         "Yeh khud funds ke bare mein hai: provident, gratuity ya pension fund ki apni income par fund ke andar tax nahi. Aap ko jo milta hai us ka apna rule hai.",
         "یہ خود فنڈز کے بارے میں ہے: پراویڈنٹ، گریجویٹی یا پنشن فنڈ کی اپنی آمدن پر فنڈ کے اندر ٹیکس نہیں۔ آپ کو جو ملتا ہے اس کا اپنا اصول ہے۔"),
        (["a Pension Fund approved by the Securities and Exchange Commission of Pakistan under the Voluntary Pension System Rules, 2005"],
         "An approved voluntary pension fund (VPS) pays no tax on what it earns, so your money grows there without tax.",
         "Approved voluntary pension fund (VPS) apni kamai par tax nahi deta, is liye aap ka paisa wahan tax ke baghair barhta hai.",
         "منظور شدہ والنٹری پنشن فنڈ (VPS) اپنی کمائی پر ٹیکس نہیں دیتا، اس لیے آپ کا پیسہ وہاں ٹیکس کے بغیر بڑھتا ہے۔")],
    "Section 182. Offences and penalties, table: unpaid tax": [
        (["Any person who fails to deposit the tax due in time shall pay a penalty of five per cent of the amount of tax in default"],
         "Tax paid late costs 5% more, and much more the second and third time.", "Tax late dene par 5% aur lagta hai, doosri aur teesri baar kahin zyada.", "ٹیکس تاخیر سے دینے پر 5٪ اور لگتا ہے، دوسری اور تیسری بار کہیں زیادہ۔"),
        (["Any person who makes a false or misleading statement to an Inland Revenue Authority"],
         "A false statement to FBR costs at least Rs 500,000.", "FBR ko ghalat bayan dene par kam se kam Rs 500,000 jurmana hai.", "ایف بی آر کو غلط بیان دینے پر کم از کم 500,000 روپے جرمانہ ہے۔"),
        (["Where a person has concealed income or furnished inaccurate particulars of income"],
         "Hiding income costs at least Rs 100,000, or as much as the tax that was hidden.", "Income chhupane par kam se kam Rs 100,000, ya jitna tax chhupaya utna jurmana hai.", "آمدن چھپانے پر کم از کم 100,000 روپے، یا جتنا ٹیکس چھپایا اتنا جرمانہ ہے۔"),
        (["No penalty is payable merely because a claim of exemption or deduction is disallowed"],
         "An honest claim that is refused brings no penalty.", "Imaandari se kiya gaya claim radd ho jaye to jurmana nahi.", "ایمانداری سے کیا گیا کلیم رد ہو جائے تو جرمانہ نہیں۔"),
        (["shall pay a penalty equal to the amount of excess credit claimed"],
         "Claim more deducted tax than was really paid in, and the penalty is as large as the difference.", "Asal se zyada kata hua tax claim karein to jurmana farq ke barabar hai.", "اصل سے زیادہ کٹا ہوا ٹیکس کلیم کریں تو جرمانہ فرق کے برابر ہے۔")],
    "Tenth Schedule": [
        (["shall be increased by hundred percent of the rate specified"],
         "Someone who is not on the Active Taxpayers List (not a filer) in general pays double the rate when tax is deducted.",
         "Jo Active Taxpayers List mein nahi (filer nahi) us ka tax aam tor par dugne rate par kat-ta hai.",
         "جو ایکٹو ٹیکس پیئر لسٹ میں نہیں (فائلر نہیں) اس کا ٹیکس عام طور پر دگنے ریٹ پر کٹتا ہے۔")],
    "151 Profit on Debt": [
        (["on an account or deposit maintained with such company or institution | 20.00% | 40.00%"],
         "From the profit on a bank account, the bank takes 20% from a filer and 40% from others.",
         "Bank account ke munafe se bank filer ka 20% aur baqi logon ka 40% kaat-ta hai.",
         "بینک اکاؤنٹ کے منافع سے بینک فائلر کا 20٪ اور باقی لوگوں کا 40٪ کاٹتا ہے۔")],
    "155 Rent": [
        (["does not exceed Rs. 300,000"],
         "A tenant who must deduct tax takes nothing from a rent up to Rs 3 lakh a year. Above that, 5% to 25% of the part above each step.",
         "Jis kirayedar par tax kaatna lazim ho woh saal ke Rs 3 lakh tak ke kiraye se kuch nahi kaat-ta. Is se upar har step ke upar wale hisse par 5% se 25%.",
         "جس کرایہ دار پر ٹیکس کاٹنا لازم ہو وہ سال کے 3 لاکھ روپے تک کے کرائے سے کچھ نہیں کاٹتا۔ اس سے اوپر ہر درجے کے اوپر والے حصے پر 5٪ سے 25٪۔")],
    "149 Salary": [
        (["1% of the amount exceeding Rs. 600,000"],
         "These are the salary rates your employer uses. The first Rs 6 lakh of a year is free of tax, and each rate applies only to the part above its step.",
         "Yeh salary ke rates hain jo company lagati hai. Saal ke pehle Rs 6 lakh par tax nahi, aur har rate sirf apne step se upar wale hisse par lagta hai.",
         "یہ تنخواہ کے ریٹ ہیں جو کمپنی لگاتی ہے۔ سال کے پہلے 6 لاکھ روپے پر ٹیکس نہیں، اور ہر ریٹ صرف اپنے درجے سے اوپر والے حصے پر لگتا ہے۔")],
    "149(IA) Pension": [
        (["Where the amount of pension received does not exceed Rs. 10 million | 0% of the amount"],
         "No tax on a pension up to Rs 1 crore a year. Above that, 5% for people under 70.", "Saal ke Rs 1 crore tak ki pension par tax nahi. Is se upar 70 saal se kam umar walon ke liye 5%.", "سال کے 1 کروڑ روپے تک کی پنشن پر ٹیکس نہیں۔ اس سے اوپر 70 سال سے کم عمر والوں کے لیے 5٪۔")],
    "231AB Advance Tax": [
        (["Cash withdrawal by a person whose name is not appearing in the Active Taxpayers’ List | - | 0.80%"],
         "A filer pays nothing on cash withdrawals. Others pay 0.8%.", "Filer cash nikalne par kuch nahi deta. Baqi log 0.8% dete hain.", "فائلر کیش نکالنے پر کچھ نہیں دیتا۔ باقی لوگ 0.8٪ دیتے ہیں۔")],
    "231B Motor Vehicles": [
        (["851cc to 1000cc | 1.00% of the value | 3.00% of the value"],
         "On a car you buy or register, a filer pays from 0.5% of its value (up to 850 cc) to 12% (above 3000 cc). Others pay three times as much.",
         "Gaari khareedne ya register karane par filer us ki qeemat ka 0.5% (850 cc tak) se 12% (3000 cc se upar) deta hai. Baqi log teen guna dete hain.",
         "گاڑی خریدنے یا رجسٹر کرانے پر فائلر اس کی قیمت کا 0.5٪ (850 سی سی تک) سے 12٪ (3000 سی سی سے اوپر) دیتا ہے۔ باقی لوگ تین گنا دیتے ہیں۔"),
        (["Sub-section 231B(2) | 1801cc to 2000cc | Rs. 25,000 | Rs. 75,000"],
         "When a car is transferred to a new owner the tax is a fixed amount by engine size, for example Rs 25,000 for a filer and Rs 75,000 for others at 1801 to 2000 cc.",
         "Gaari naye malik ke naam hone par engine ke hisaab se fixed raqam lagti hai, jaise 1801 se 2000 cc par filer ke Rs 25,000 aur baqi logon ke Rs 75,000.",
         "گاڑی نئے مالک کے نام ہونے پر انجن کے حساب سے مقررہ رقم لگتی ہے، جیسے 1801 سے 2000 سی سی پر فائلر کے 25,000 اور باقی لوگوں کے 75,000 روپے۔")],
    "234 Tax on Motor Vehicles": [
        (["Up to 1000cc | Rs. 800 | Rs. 1,600"],
         "This is taken with the yearly token tax. For a private car up to 1000 cc it is Rs 800 for a filer and Rs 1,600 for others.",
         "Yeh salana token tax ke saath liya jata hai. 1000 cc tak ki gaari par filer ke Rs 800 aur baqi logon ke Rs 1,600.",
         "یہ سالانہ ٹوکن ٹیکس کے ساتھ لیا جاتا ہے۔ 1000 سی سی تک کی گاڑی پر فائلر کے 800 اور باقی لوگوں کے 1,600 روپے۔")],
    "235 Electricity": [
        (["Non-ATL domestic consumers | Monthly bill is Rs. 25,000 or more | 7.50%"],
         "At home, only someone who is not a filer pays this: 7.5% when the monthly bill is Rs 25,000 or more.",
         "Ghar ke bill par yeh sirf woh deta hai jo filer nahi: mahine ka bill Rs 25,000 ya zyada ho to 7.5%.",
         "گھر کے بل پر یہ صرف وہ دیتا ہے جو فائلر نہیں: مہینے کا بل 25,000 روپے یا زیادہ ہو تو 7.5٪۔")],
    "236 Telephone": [
        (["15.00% of the amount of bill or sales price"], "15% advance tax is in every mobile and internet bill or card.", "Har mobile aur internet bill ya card mein 15% advance tax hota hai.", "ہر موبائل اور انٹرنیٹ بل یا کارڈ میں 15٪ ایڈوانس ٹیکس ہوتا ہے۔")],
    "236C Transfer": [
        (["does not exceed Rs. 50 million | 2.75% | 11.50%"],
         "When you sell property, a filer pays 2.75% of the price and others 11.5%.", "Property bechne par filer qeemat ka 2.75% aur baqi log 11.5% dete hain.", "جائیداد بیچنے پر فائلر قیمت کا 2.75٪ اور باقی لوگ 11.5٪ دیتے ہیں۔")],
    "236CB": [
        (["Total amount of bill from a person arranging or holding a function | 10.00% | 20.00%"],
         "On a wedding hall or function bill, a filer pays 10% and others 20%.", "Shaadi hall ya function ke bill par filer 10% aur baqi log 20% dete hain.", "شادی ہال یا تقریب کے بل پر فائلر 10٪ اور باقی لوگ 20٪ دیتے ہیں۔")],
    "236K Purchase": [
        (["does not exceed Rs. 50 million | 1.25% | 10.50%"],
         "When you buy property, a filer pays 1.25% of its market value. Others pay 10.5% to 18.5%.", "Property khareedne par filer market value ka 1.25% deta hai. Baqi log 10.5% se 18.5%.", "جائیداد خریدنے پر فائلر مارکیٹ ویلیو کا 1.25٪ دیتا ہے۔ باقی لوگ 10.5٪ سے 18.5٪۔")],
    "236Y Amount": [
        (["through credit, debit or prepaid cards | 0.50% | 1.00%"], "On a card payment abroad, a filer pays 0.5% and others 1%.", "Card se bahar payment par filer 0.5% aur baqi log 1% dete hain.", "کارڈ سے بیرونِ ملک ادائیگی پر فائلر 0.5٪ اور باقی لوگ 1٪ دیتے ہیں۔")],
    "2. Taxing the pension": [
        (["is taxed as final tax at 5% if it exceeds Rs 10 million per year and the recipient is less than 70 years old"],
         "A pension from a former employer is taxed at 5% on the part above Rs 1 crore a year, and only under the age of 70.",
         "Purani company ki pension par Rs 1 crore salana se upar wale hisse par 5% tax hai, aur sirf 70 saal se kam umar mein.",
         "سابق کمپنی کی پنشن پر سالانہ 1 کروڑ سے اوپر والے حصے پر 5٪ ٹیکس ہے، اور صرف 70 سال سے کم عمر میں۔"),
        (["Pension of a person who continues to work for the same employer or its associate is taxed at the normal slab rates"],
         "If you still work for that employer, the normal rates apply.", "Agar aap abhi bhi usi company mein kaam karte hain to aam rates lagte hain.", "اگر آپ ابھی بھی اسی کمپنی میں کام کرتے ہیں تو عام ریٹ لگتے ہیں۔")],
    "3. Advance tax on cash": [
        (["exceed Rs 50,000. The Finance Act 2025 increased the rate from 0.6% to 0.8%"],
         "If you are not a filer and take out more than Rs 50,000 in cash in a day, the bank takes 0.8%.", "Filer na hon aur din mein Rs 50,000 se zyada cash nikalein to bank 0.8% kaat-ta hai.", "فائلر نہ ہوں اور دن میں 50,000 روپے سے زیادہ کیش نکالیں تو بینک 0.8٪ کاٹتا ہے۔")],
    "4. Tax rebate": [
        (["It is no longer available for tax year 2026 and onwards"], "Teachers and researchers no longer get the 25% rebate.", "Teachers aur researchers ko ab 25% ki riayat nahi milti.", "اساتذہ اور محققین کو اب 25٪ کی رعایت نہیں ملتی۔")],
    "5. Tax relief for salaried": [
        (["Taxable income up to Rs 600,000: 0%"],
         "Salary rates for tax year 2026. Each rate applies only to the part above its step. Up to Rs 6 lakh a year there is no tax.",
         "Tax year 2026 ke salary rates. Har rate sirf apne step se upar wale hisse par lagta hai. Saal ke Rs 6 lakh tak tax nahi.",
         "ٹیکس سال 2026 کے تنخواہ کے ریٹ۔ ہر ریٹ صرف اپنے درجے سے اوپر والے حصے پر لگتا ہے۔ سال کے 6 لاکھ روپے تک ٹیکس نہیں۔")],
    "7. Relief in tax rates": [
        (["Taxable income up to Rs 600,000: 0%"],
         "Salary rates for tax year 2027, lower than before for higher salaries. Each rate applies only to the part above its step. Up to Rs 6 lakh a year there is no tax.",
         "Tax year 2027 ke salary rates, zyada salaries ke liye pehle se kam. Har rate sirf apne step se upar wale hisse par lagta hai. Saal ke Rs 6 lakh tak tax nahi.",
         "ٹیکس سال 2027 کے تنخواہ کے ریٹ، زیادہ تنخواہوں کے لیے پہلے سے کم۔ ہر ریٹ صرف اپنے درجے سے اوپر والے حصے پر لگتا ہے۔ سال کے 6 لاکھ روپے تک ٹیکس نہیں۔")],
    "8. Withdrawal of surcharge": [
        (["withdrew the nine percent surcharge for salaried individuals"],
         "From tax year 2027 salaried people no longer pay the 9% surcharge on incomes above Rs 1 crore. Others still pay 10%.",
         "Tax year 2027 se salary walon par Rs 1 crore se zyada income ka 9% surcharge khatam hai. Baqi log ab bhi 10% dete hain.",
         "ٹیکس سال 2027 سے تنخواہ دار افراد پر 1 کروڑ سے زیادہ آمدن کا 9٪ سرچارج ختم ہے۔ باقی لوگ اب بھی 10٪ دیتے ہیں۔")],
    "18. Electronic filing": [
        (["requires a return of income to be filed electronically on IRIS"], "The return is filed online, on FBR's website IRIS.", "Return online jama hoti hai, FBR ki website IRIS par.", "گوشوارہ آن لائن جمع ہوتا ہے، ایف بی آر کی ویب سائٹ IRIS پر۔")],
    "26. Enhancement of penalties": [
        (["imposes a penalty equal to the excess credit where a person claims credit for more tax withheld"],
         "If you claim more deducted tax than your employer or bank really paid to FBR, the penalty is as large as the difference.",
         "Agar aap us se zyada kata hua tax claim karein jo company ya bank ne waqai FBR ko diya, to jurmana farq ke barabar hai.",
         "اگر آپ اس سے زیادہ کٹا ہوا ٹیکس کلیم کریں جو کمپنی یا بینک نے واقعی ایف بی آر کو دیا، تو جرمانہ فرق کے برابر ہے۔")],
    "27. Surcharge and undertaking": [
        (["an undertaking not to purchase, acquire or otherwise obtain ownership or beneficial interest in any property for six months"],
         "Filed late? You can get back on the Active Taxpayers List without the surcharge by promising not to buy property for six months.",
         "Late file kiya? Chhe mahine property na khareedne ka likh kar de kar surcharge ke baghair Active Taxpayers List mein wapas aa sakte hain.",
         "تاخیر سے فائل کیا؟ چھ مہینے جائیداد نہ خریدنے کا لکھ کر دے کر سرچارج کے بغیر ایکٹو ٹیکس پیئر لسٹ میں واپس آ سکتے ہیں۔")],
    "Register For Income Tax": [
        (["Individual can register online through Iris Portal"], "First you register with FBR. An individual does this online, on the Iris website.", "Pehle FBR ke saath register hona hota hai. Individual yeh online karta hai, Iris website par.", "پہلے ایف بی آر کے ساتھ رجسٹر ہونا ہوتا ہے۔ فرد یہ آن لائن کرتا ہے، آئرس ویب سائٹ پر۔")],
    "Logging into Iris": [
        (["Iris is online portal where Income Tax Return is filed"],
         "Iris is the website where you file the return. New? Register first. You have an NTN but no password? Choose \"E-enrollment for Registered Person\".",
         "Iris woh website hai jahan return jama hoti hai. Naye hain to pehle register karein. NTN hai lekin password nahi to \"E-enrollment for Registered Person\" chunein.",
         "آئرس وہ ویب سائٹ ہے جہاں گوشوارہ جمع ہوتا ہے۔ نئے ہیں تو پہلے رجسٹر کریں۔ NTN ہے لیکن پاس ورڈ نہیں تو \"E-enrollment for Registered Person\" چنیں۔")],
    "Password for Iris": [
        (["you can click ‘Forgot Password’ on the Iris login screen"],
         "Forgot the password? Click \"Forgot Password\" on the Iris page. Codes come to your email and mobile, and then you set a new one.",
         "Password bhool gaye? Iris ke page par \"Forgot Password\" dabayein. Email aur mobile par codes aate hain, phir naya password rakhein.",
         "پاس ورڈ بھول گئے؟ آئرس کے صفحے پر \"Forgot Password\" دبائیں۔ ای میل اور موبائل پر کوڈ آتے ہیں، پھر نیا پاس ورڈ رکھیں۔")],
    "Completing Income Tax Return": [
        (["must complete the Return of Income form and Wealth Statement"],
         "You fill in two forms: the return, and the wealth statement (what you own and owe).", "Do forms bharne hote hain: return, aur wealth statement (aap ke assets aur qarze).", "دو فارم بھرنے ہوتے ہیں: گوشوارہ، اور ویلتھ اسٹیٹمنٹ (آپ کے اثاثے اور قرضے)۔"),
        (["by the same amount as your income has exceeded/fallen short of your expenses"],
         "Your wealth must have grown by your income minus your expenses. If that does not add up, Iris does not accept the return.",
         "Aap ki wealth utni hi barhni chahiye jitna income mein se kharche nikal kar bachta hai. Hisaab na mile to Iris return qubool nahi karta.",
         "آپ کی دولت اتنی ہی بڑھنی چاہیے جتنا آمدن میں سے خرچے نکال کر بچتا ہے۔ حساب نہ ملے تو آئرس گوشوارہ قبول نہیں کرتا۔"),
        (["where salary is more than 50% of Income can avail this form"],
         "The short form for salaried people is for you if more than half of your income is salary.", "Salary walon ka chhota form tab hai jab aadhi se zyada income salary ho.", "تنخواہ دار افراد کا چھوٹا فارم تب ہے جب آدھی سے زیادہ آمدن تنخواہ ہو۔")],
    "Record keeping": [
        (["bound to keep Income Tax Return records for six (6) years"], "Keep the papers of your return for six years.", "Apni return ke kaghaz chhe saal tak rakhein.", "اپنے گوشوارے کے کاغذ چھ سال تک رکھیں۔")],
    "Logging into efile": [
        (["You can log into efile by using the same credentials you used to log into Iris"],
         "You pay the tax on the efile website, under \"e-Payments\". The login is the same as for Iris.", "Tax efile website par \"e-Payments\" mein ada hota hai. Login wahi hai jo Iris ka.", "ٹیکس ای فائل ویب سائٹ پر \"e-Payments\" میں ادا ہوتا ہے۔ لاگ ان وہی ہے جو آئرس کا۔")],
}


def about(section):
    """The main points of a section by its name: "Section 114". Empty if there are none."""
    passage = next((c for c in retrieval.load_chunks() if c["doc_id"] == "ordinance" and c["section"].startswith(f"{section}." if section.startswith("Section") else section)), None)
    return points(passage, whole_section=True) if passage else []


def _place(passage):
    """(the passages of the same section, the points about it)"""
    section = passage["section"]
    whole = [c for c in retrieval.load_chunks() if c["doc_id"] == passage["doc_id"] and c["section"] == section]
    number = re.match(r"Section (\w+)\.", section)
    return whole, [*(sections.EXPLAINED.get(number[1], []) if number else []), *next((points for start, points in MORE.items() if section.startswith(start)), [])]


def points(passage, whole_section=False):
    """[(english, roman urdu, urdu)] about this part. If nothing is said about just this part: the main points of its whole section."""
    whole, known = _place(passage)
    in_section = [(words, said) for words, *said in known if all(any(sections.find_words(w, c["text"]) for c in whole) for w in words)]
    here = [tuple(said) for words, said in in_section if any(sections.find_words(w, passage["text"]) for w in words)]
    items = [tuple(f"{name}: {text}" for name, text in zip(i.title, i.text)) for group in pay_items.ITEMS.values() for i in group
             if passage["section"].startswith(i.place) and sections.find_words(i.words, passage["text"])]
    return [tuple(said) for _, said in in_section] if whole_section else here or items or [tuple(said) for _, said in in_section]
