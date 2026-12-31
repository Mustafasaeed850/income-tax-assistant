"""A spoken question, written down by an online speech model. The user sees the words and confirms them before they are answered."""
import re

import openai

MODEL = "gpt-4o-mini-transcribe"
HINT = "A question about income tax on a salary in Pakistan: tankhwah, lakh, hazar, FBR, filer, return, Iris, NTN."
HINDI_SCRIPT = re.compile(r"[\u0900-\u097F]")
MAX_BYTES = 10_000_000


FORM_HINT = "Monthly figures in rupees: salary, tankhwah, kiraya, rent, rashan, food, bijli, gas, petrol, school fees, Zakat, bachat, lakh, hazar."


def transcribe(audio, name="question.wav", language=None, hint=HINT):
    """audio: the bytes of the recording. language: 'urdu' if the user speaks Urdu, else None to let the model find out."""
    if not audio or len(audio) > MAX_BYTES:
        return ""

    def listen(**options):
        return openai.OpenAI().audio.transcriptions.create(model=MODEL, file=(name, audio), prompt=hint, **options).text.strip()

    text = listen(**({"language": "ur"} if language == "urdu" else {}))
    if HINDI_SCRIPT.search(text):              # spoken Urdu and Hindi sound alike, and it wrote it down as Hindi
        text = listen(language="ur")
    return text
