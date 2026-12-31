"""A spoken question, written down by an online speech model. The user sees the words and confirms them before they are answered."""
import re

import openai

from src.agent import get_llm

MODEL = "gpt-4o-mini-transcribe"
# Each hint in Latin letters, for the English page, and in Urdu script: with the first, spoken Urdu often comes back in Hindi script.
HINT = ("A question about income tax on a salary in Pakistan: tankhwah, lakh, hazar, FBR, filer, return, Iris, NTN.",
        "پاکستان میں تنخواہ پر انکم ٹیکس کا سوال: تنخواہ، لاکھ، ہزار، ایف بی آر، فائلر، ریٹرن، جرمانہ، آئرس، این ٹی این۔")
FORM_HINT = ("Monthly figures in rupees: salary, tankhwah, kiraya, rent, rashan, food, bijli, gas, petrol, school fees, Zakat, bachat, lakh, hazar.",
             "ماہانہ رقمیں روپے میں: تنخواہ، کرایہ، راشن، کھانا، بجلی، گیس، پٹرول، اسکول فیس، زکوٰۃ، بچت، لاکھ، ہزار۔")
HINDI_SCRIPT = re.compile(r"[\u0900-\u097F]")
MAX_BYTES = 10_000_000
TO_URDU = "Write this spoken Urdu in Urdu script. Keep every word and number, translate and answer nothing, and return only the text:\n"


def transcribe(audio, name="question.wav", language=None, hint=HINT):
    """audio: the bytes of the recording. language: that of the page. Only 'urdu' is taken as the language spoken."""
    if not audio or len(audio) > MAX_BYTES:
        return ""
    options = {"language": "ur"} if language == "urdu" else {}
    text = openai.OpenAI().audio.transcriptions.create(model=MODEL, file=(name, audio), prompt=hint[language in ("urdu", "roman_urdu")], **options).text.strip()
    if HINDI_SCRIPT.search(text):              # spoken Urdu and Hindi sound alike; it can write Hindi even when told that this is Urdu
        text = get_llm().invoke(TO_URDU + text).content.strip()
    return text
