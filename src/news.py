"""What FBR has announced lately: its circulars and SROs on income tax. No LLM is involved.

Once a day the app reads FBR's own lists, picks out what concerns a salaried person, takes a picture of the first page and reads that
picture with the OCR on this computer.

One thing is updated from a notice: the last date to file a return, and only if every check passes. Tax rates come from the Ordinance,
with their own checks (src/updates.py). A draft, or a notice that fails a check, changes nothing: the app shows it and says why.
"""
import io
import json
import logging
import re
import threading
import time
from datetime import date, datetime, timedelta, timezone

import pymupdf
from PIL import Image, ImageDraw

from src import retrieval, updates
from src.file_intake import ocr_engine, read_image

SITE = "https://www.fbr.gov.pk"
PAGES = {"circular": f"{SITE}/Orders/Income-Tax-Circulars/231", "sro": f"{SITE}/ShowSROs?Department=Income%20Tax"}      # for people
CIRCULARS = f"{SITE}/Home/ShowOrdersFiltered", {"CategoryID": 231, "Parent": "true"}                                   # what these pages load
SROS = f"{SITE}/Home/LoadSROs", {"draw": 1, "start": 0, "length": 50, "department": "Income Tax", "order[0][column]": 0, "order[0][dir]": "desc", "columns[0][data]": "SRONumber",
                                 "columns[0][name]": "SRONumber", "search[value]": ""}
PAKISTAN = timezone(timedelta(hours=5))
MOST = 8                      # notices looked at in one check
NEW_DAYS = 7                  # so long the start page points to a new notice

ABOUT_SALARIES = re.compile(r"(?i)\bsalar(?:y|ies|ied)\b|\bemployees?\b|returns? for (?:the )?tax ?year|date of fil+ing|income tax return\b|(?<!default )\bsurcharge\b|section 149\b"
                            r"|\btuition\b|\bzakat\b|pension fund|charitable|finance act|active taxpayers?")
EXTENSION = re.compile(r"(?i)exten[st]ion.{0,20}date of fil+ing")
DRAFT = re.compile(r"(?i)\bdrafts?\b|\bproposed\b")
_MONTH = "|".join(updates.MONTHS)
_DAY = rf"(?:(\d{{1,2}})\s*(?:st|nd|rd|th)?\s*(?:of\s*)?({_MONTH})|({_MONTH})\s*(\d{{1,2}})(?:\s*(?:st|nd|rd|th))?)\s*,?\s*(20\d\d)"
_EXTENDED_TO = re.compile(rf"(?i)\bextend(?:ed)?\b[^.]{{0,140}}?\b(?:up\s*to|to|till|until)\s*{_DAY}")
ASKS = re.compile(r"(?i)(?=.*(?:deadline|last date|due date|\bwhen\b|by when|\bkab\b|aakh?ri|akh?ri|exten[ds]|آخری|کب|توسیع))(?=.*(?:\breturns?\b|\bfil(?:e|ing)\b|goshwar|\bjama\b|گوشوار|ریٹرن))")


# ---------- Find ----------

def listed():
    """The notices that concern a salaried person, issued since 1 July, the newest first."""
    today = date.today()
    since = date(today.year - (today.month < 7), 7, 1)
    found = []
    for kind, (url, form), number, title in (("circular", CIRCULARS, "DocumentNumber", "DocumentTitle"), ("sro", SROS, "SRONumber", "Title")):
        for row in json.loads(updates.fetch(url, form=form).decode("utf-8"))["data"]:
            if not row["CreationDate"]:                            # some old ones have no date
                continue
            issued = datetime.fromtimestamp(int(re.search(r"\d+", row["CreationDate"])[0]) / 1000, PAKISTAN).date()
            words = " ".join((row[title] or "").split())
            if issued >= since and ABOUT_SALARIES.search(words) and row["UploadedFile1"]:
                name = " ".join((row[number] or "").split())
                found.append({"id": f"{kind}-{row['DocumentID' if kind == 'circular' else 'SROID']}", "number": f"S.R.O. {name}" if kind == "sro" else name, "title": words,
                              "date": issued.isoformat(), "url": row["UploadedFile1"]})
    return sorted(found, key=lambda n: n["date"], reverse=True)[:MOST]


# ---------- Read and check ----------

def _dates(matches):
    found = []
    for m in matches:
        try:
            found.append(date(int(m[5]), updates.MONTHS.index((m[2] or m[3]).lower()) + 1, int(m[1] or m[4])))
        except ValueError:                                     # the OCR read 45 October
            pass
    return found


def read_extension(notice, text):
    """(tax year, new last date, {check: passed}) of a notice that gives more time to file. The checks compare it with FBR's list, with the law and with itself."""
    text = " ".join(text.split())
    year = re.search(r"(?i)tax ?year\s*(20\d\d)", notice["title"])
    year = int(year[1]) if year else None
    written, moved_to = list(re.finditer(rf"(?i){_DAY}", text)), _dates(_EXTENDED_TO.finditer(text))
    dates, earlier = _dates(written), _dates(re.finditer(rf"(?i){_DAY}\s*,?\s*vide\b", text))         # "extended to 15 October vide Circular No. 3": an older notice
    new, issued = max(moved_to, default=None), date.fromisoformat(notice["date"])
    number = re.search(r"(\d+)\D+(20\d\d)", notice["number"])
    return year, new, {
        "number": bool(number and re.search(rf"(?i)\bcircular\D{{0,8}}0*{int(number[1])}\s*(?:of|/)\s*{number[2]}", text)),
        "power": bool(re.search(r"(?i)section 214A", text)),
        "year": bool(year and set(re.findall(r"(?i)tax ?year\s*(20\d\d)", text)) == {str(year)}),
        "salaried": bool(year and date(year, 9, 30) in dates),                  # section 118: the day for salaried people
        "agree": bool(new and new == max(dates) and new not in earlier and len(dates) == len(written)),
        "sensible": bool(new and year and date(year, 9, 30) < new <= date(year + 1, 3, 31) and new >= issued)}


def _marked(picture, day):
    """The picture with a frame around the lines that name this day."""
    read, image = ocr_engine()(picture), Image.open(io.BytesIO(picture)).convert("RGB")
    draw = ImageDraw.Draw(image)
    for box, text in zip(read.boxes, read.txts):
        if day in _dates(re.finditer(rf"(?i){_DAY}", text)):
            xs, ys = [p[0] for p in box], [p[1] for p in box]
            draw.rectangle((min(xs) - 8, min(ys) - 6, max(xs) + 8, max(ys) + 6), outline="#c62828", width=5)
    done = io.BytesIO()
    image.save(done, "PNG")
    return done.getvalue()


def read(notice):
    """Take a picture of the first page, read it, and decide what the app may do with it."""
    with pymupdf.open(stream=updates.fetch(notice["url"]), filetype="pdf") as pdf:
        picture = pdf[0].get_pixmap(dpi=150).tobytes("png")
    found = {**notice, "found": date.today().isoformat(), "state": "read"}
    if DRAFT.search(notice["title"]):
        found["state"] = "draft"
    elif EXTENSION.search(notice["title"]):
        year, new, checks = read_extension(notice, read_image(picture))
        found |= {"state": "update" if all(checks.values()) else "unsure", "tax_year": year, "deadline": new and new.isoformat(), "checks": checks}
        if new:
            picture = _marked(picture, new)
    folder = updates.FOLDER / "notices"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{notice['id']}.png").write_bytes(picture)
    return found


# ---------- Use ----------

def saved():
    """{"checked": when FBR's lists were last read, "notices": [...]}, the newest notice first."""
    try:
        return json.loads((updates.FOLDER / "news.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"notices": []}


def picture(notice):
    path = updates.FOLDER / "notices" / f"{notice['id']}.png"
    return str(path) if path.exists() else None


def deadline(tax_year=None):
    """The notice that sets the last date to file for this tax year, or for the newest one that FBR has extended."""
    found = [n for n in saved()["notices"] if n["state"] == "update" and n["tax_year"] == (tax_year or n["tax_year"])]
    return max(found, key=lambda n: (n["tax_year"], n["deadline"]), default=None)


def meaning(notice):
    """What the app did with a notice: a key of the texts in src/tools_text.py."""
    if notice["state"] == "update":
        return "update" if deadline(notice["tax_year"])["id"] == notice["id"] else "replaced"
    return "known" if notice["state"] == "read" and any(c["url"] == notice["url"] for c in retrieval.load_chunks()) else notice["state"]


def newest():
    """The newest notice, if the app found it in the last days."""
    first = next(iter(saved()["notices"]), None)
    return first if first and (date.today() - date.fromisoformat(first["found"])).days < NEW_DAYS else None


# ---------- Once a day ----------

_running, _last_try = threading.Lock(), float("-inf")


def check():
    """Look at FBR's lists once. A notice that was read before is not read again."""
    with _running:
        before = {n["id"]: n for n in saved()["notices"]}
        found = [before.pop(n["id"], None) or read(n) for n in listed()]
        notices = sorted([*found, *before.values()], key=lambda n: n["date"], reverse=True)
        updates.FOLDER.mkdir(parents=True, exist_ok=True)
        (updates.FOLDER / "news.json").write_text(json.dumps({"checked": datetime.now().isoformat(timespec="minutes"), "notices": notices}, indent=1), encoding="utf-8")


def check_daily():
    """Check in the background if the last check was not today."""
    global _last_try
    if saved().get("checked", "")[:10] == date.today().isoformat() or time.monotonic() - _last_try < updates.RETRY_SECONDS:
        return
    _last_try = time.monotonic()

    def work():
        try:
            check()
        except Exception as error:                      # offline, or FBR's site is down or has changed: try again later
            logging.warning("The check for new notices did not finish: %s", error)
    threading.Thread(target=work, daemon=True).start()
