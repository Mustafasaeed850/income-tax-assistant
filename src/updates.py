"""Keep the law current. Once a day, look on FBR's website for a newer Income Tax Ordinance. If there is one,
download it, read the salary tax rates and rebuild the search. No LLM reads the rates.

A new Ordinance is used only if every check passes: the rates must add up, must not change a year that is already
known, and the sections people ask about must be there. Otherwise the app keeps the old one and says so.

Each update is a folder of its own in data/updates, so deleting that folder undoes it.
"""
import html
import json
import logging
import re
import threading
import time
from datetime import date, datetime
from pathlib import Path
from urllib.parse import quote, urlencode, urlparse
from urllib.request import Request, urlopen

import pymupdf

from src import build_knowledge_base as kb
from src import retrieval
from src.tax_calculator import OTHER_SLABS, SLABS, SURCHARGE_PERCENT, SURCHARGE_THRESHOLD, _percent

PAGE = "https://www.fbr.gov.pk/categ/income-tax-ordinance/326"
FOLDER = Path("data/updates")
INCLUDED = date(2026, 6, 30)                 # the Ordinance that comes with the app
MAX_BYTES = 60_000_000
RETRY_SECONDS = 3600
KEY_SECTIONS = ("4AB", "12", "114", "118", "149", "170", "182")

MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"]
NUMBERS = {w: n for n, w in enumerate("one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen".split(), 1)}
RUPEES = r"Rs\.?\s*([\d,]+)(?:/-)?"
ROW = re.compile(rf"(\d+)\. Where taxable income (?:does not exceed {RUPEES}|exceeds {RUPEES}(?: but does not exceed {RUPEES})?) "
                 rf"(?:{RUPEES} \+ )?(\d+(?:\.\d+)?)%(?: of the amount exceeding {RUPEES})?")
SALARY_CLAUSE = re.compile(r"\(2\) Where the income of an individual chargeable under the head .salary. exceeds seventy-five per ?cent"
                           r".*?(?=Provided that|$)", re.S)
OTHER_CLAUSE = re.compile(r"\(1\) Subject to clause \(2\), the rates of tax imposed on income of every individual.*?(?=Provided that|\(2\) Where|$)", re.S)
SURCHARGE = re.compile(r"4AB\W.{0,20}Subject to this Ordinance, a surcharge shall be payable by every individual.*", re.S)


class CheckFailed(Exception):
    """The new document was read, but something in it is not as expected, so a person has to look at it."""


# ---------- Find ----------

def fetch(url, limit=MAX_BYTES, form=None):
    """Read a page or file from FBR's own website, and from nowhere else. form: what a list on the page is asked for."""
    parts = urlparse(url)
    if parts.scheme != "https" or not (parts.hostname or "").endswith(".fbr.gov.pk"):
        raise CheckFailed(f"not an FBR address: {url}")
    request = Request(quote(url, safe=":/%,()&?=+~"), headers={"User-Agent": "Mozilla/5.0"}, data=urlencode(form).encode() if form else None)
    with urlopen(request, timeout=60) as response:
        data = response.read(limit + 1)
    if len(data) > limit:
        raise CheckFailed("the file is too large")
    return data


def amended_up_to(title):
    """'Amended upto 30.06.2026' or 'amended up to 30th June, 2026' -> date, or None."""
    if m := re.search(r"up\s?to\s*(\d{1,2})[.\-/](\d{1,2})[.\-/](\d{4})", title, re.I):
        day, month, year = map(int, m.groups())
    elif (m := re.search(r"up\s?to\s*(\d{1,2})(?:st|nd|rd|th)?\s+([a-z]+),?\s+(\d{4})", title, re.I)) and m[2].lower() in MONTHS:
        day, month, year = int(m[1]), MONTHS.index(m[2].lower()) + 1, int(m[3])
    else:
        return None
    try:
        return date(year, month, day)
    except ValueError:
        return None


def newest_ordinance(page):
    """(date, url) of the newest Ordinance in the page's list."""
    links = re.findall(r'(?is)<a[^>]*href="([^"]+\.pdf)"[^>]*>(.*?)</a>', page)
    found = [(up_to, html.unescape(url)) for url, title in links
             if (up_to := amended_up_to(re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", title)))))]
    if not found:
        raise ValueError("no Ordinance found on FBR's page; its layout may have changed")
    return max(found)


# ---------- Read and check ----------

def tax_year_of(up_to, text):
    """The Finance Act of June 2026 sets the rates for tax year 2027, so it must be in a document dated 30.06.2026 or later."""
    budget = up_to.year if (up_to.month, up_to.day) >= (6, 30) else up_to.year - 1
    if f"Finance Act, {budget}" not in text:
        raise CheckFailed(f"the Finance Act {budget} is not in it yet")
    return budget + 1


def read_slabs(clause):
    """The salary table as [(above, fixed tax, %)], if it adds up."""
    def rupees(x):
        return int(x.replace(",", "")) if x else 0

    rows = ROW.findall(clause)
    if len(rows) < 3 or [int(r[0]) for r in rows] != list(range(1, len(rows) + 1)) or len(rows) != clause.count("Where taxable income"):
        raise CheckFailed("the salary table could not be read in full")
    if not rows[0][1] or rows[0][4] or float(rows[0][5]) or rows[-1][3]:
        raise CheckFailed("the salary table does not start at 0% or does not end with an open slab")
    slabs, top = [(0, 0, 0)], rupees(rows[0][1])
    for _, _, above, up_to, fixed, rate, over in rows[1:]:
        low, last_low, last_fixed, last_rate = rupees(above), *slabs[-1]
        if "." in rate or not 0 < int(rate) <= 60:
            raise CheckFailed(f"unusual rate: {rate}%")
        if low != top or rupees(over) != low or low <= last_low:
            raise CheckFailed(f"the slab above Rs {low:,} does not follow the one before it")
        if rupees(fixed) != last_fixed + _percent(low - last_low, last_rate):
            raise CheckFailed(f"the fixed tax at Rs {low:,} does not match the slabs below it")
        slabs.append((low, rupees(fixed), int(rate)))
        top = rupees(up_to)
    return slabs


def read_surcharge(section):
    """The surcharge on salaried people, in %."""
    text = re.sub(r"\s+", " ", section)
    if SURCHARGE_THRESHOLD != 10_000_000 or "exceeds rupees ten million" not in text or "Salary" not in text:
        raise CheckFailed("the surcharge rule has changed")
    proviso = text[text.index("Provided that"):] if "Provided that" in text else ""
    if "no surcharge shall be payable" in proviso:
        return 0
    m = re.search(r"surcharge shall be payable at the rate of (\w+) percent", proviso)
    if not m or m[1] not in NUMBERS:
        raise CheckFailed("the surcharge rate could not be read")
    return NUMBERS[m[1]]


def read_ordinance(pdf, up_to):
    """Tax year, slabs, surcharge, the text and page of the salary table, and the slabs of people who live mostly from other income."""
    with pymupdf.open(pdf) as doc:
        year = tax_year_of(up_to, " ".join(page.get_text() for page in doc))
    clause = page = surcharge = None
    for section, pages, text in kb.ordinance_sections(pdf):
        if m := SURCHARGE.search(text):
            surcharge = read_surcharge(m[0][:900])
        if section.endswith("Part I, Division I") and section.startswith("First Schedule") and (m := SALARY_CLAUSE.search(text)):
            clause, page = m[0].strip(), [number for start, number in pages if start <= m.start()][-1]
            other = OTHER_CLAUSE.search(text)
    if clause is None or surcharge is None:
        raise CheckFailed("the salary table or the surcharge section is missing")
    slabs = read_slabs(clause)
    if year in SLABS and (SLABS[year], SURCHARGE_PERCENT[year]) != (slabs, surcharge):
        raise CheckFailed(f"the rates for tax year {year} changed during the year")
    return year, slabs, surcharge, clause, page, read_slabs(other[0]) if other else None


# ---------- Use ----------

def install(pdf_bytes, url, up_to):
    """Build the folder for a new Ordinance. law.json is written last, so a half-finished folder is never used."""
    if not pdf_bytes.startswith(b"%PDF"):
        raise CheckFailed("the file is not a PDF")
    folder = FOLDER / up_to.isoformat()
    folder.mkdir(parents=True, exist_ok=True)
    pdf = folder / "ordinance.pdf"
    pdf.write_bytes(pdf_bytes)
    year, slabs, surcharge, clause, page, other = read_ordinance(pdf, up_to)

    ordinance = {"doc_id": "ordinance", "title": f"Income Tax Ordinance 2001 (amended up to {up_to:%d.%m.%Y})", "url": url}
    rates = (f"First Schedule – Part I, Division I, clause (2): salary tax rates, tax year {year} slabs", [(0, page)], clause)
    # The rate card is for tax year 2027 only; later rates are in the schedules of the Ordinance itself.
    chunks, _ = kb.build(pdf, ordinance, folder / "chunks.jsonl", extra=[] if year in SLABS else [rates], rate_card=year == 2027)
    sections = {c["section"].split(".")[0] for c in chunks if c["title"] == ordinance["title"]}
    missing = [s for s in KEY_SECTIONS if f"Section {s}" not in sections]
    if missing or len(chunks) < 0.8 * len(retrieval.load_chunks()):
        raise CheckFailed(f"parts of the Ordinance could not be read {missing}")
    retrieval.build_vector_index(chunks, retrieval._open_store(str(folder / "chroma_db")))
    law = {"up_to": up_to.isoformat(), "url": url, "tax_year": year, "slabs": slabs, "surcharge": surcharge, "other_slabs": other}
    (folder / "law.json").write_text(json.dumps(law, indent=1), encoding="utf-8")


def use_newest():
    """Switch to the newest finished update, if it is not in use yet. Returns the date of the law in use."""
    newest = max(FOLDER.glob("*/law.json"), default=None)
    if newest is None:
        return INCLUDED
    law, folder = json.loads(newest.read_text(encoding="utf-8")), newest.parent
    if retrieval.CHUNKS_FILE != folder / "chunks.jsonl":
        SLABS[law["tax_year"]] = [tuple(row) for row in law["slabs"]]
        SURCHARGE_PERCENT[law["tax_year"]] = law["surcharge"]
        if law.get("other_slabs"):
            OTHER_SLABS[law["tax_year"]] = [tuple(row) for row in law["other_slabs"]]
        retrieval.use(folder / "chunks.jsonl", str(folder / "chroma_db"))
    return date.fromisoformat(law["up_to"])


# ---------- Once a day ----------

def status():
    """{"checked": when FBR's page was last read, "problem": {"up_to", "url", "why"} if a newer Ordinance could not be used}"""
    try:
        return json.loads((FOLDER / "status.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def check():
    """Look once, and install a newer Ordinance if there is one."""
    up_to, url = newest_ordinance(fetch(PAGE).decode("utf-8", "replace"))
    before, now = status().get("problem"), {"checked": datetime.now().isoformat(timespec="minutes")}
    if up_to > use_newest():
        if before and before["url"] == url:
            now["problem"] = before                     # already looked at: don't download it again every day
        else:
            try:
                install(fetch(url), url, up_to)
            except CheckFailed as error:
                logging.warning("The Ordinance of %s was not used: %s", up_to, error)
                now["problem"] = {"up_to": up_to.isoformat(), "url": url, "why": str(error)}
    FOLDER.mkdir(parents=True, exist_ok=True)
    (FOLDER / "status.json").write_text(json.dumps(now, indent=1), encoding="utf-8")


_running, _last_try = threading.Lock(), float("-inf")


def check_daily():
    """Check in the background if the last check was not today. The app stays usable, and works offline as before."""
    global _last_try
    if status().get("checked", "")[:10] == date.today().isoformat() or time.monotonic() - _last_try < RETRY_SECONDS:
        return
    _last_try = time.monotonic()

    def work():
        if _running.acquire(blocking=False):
            try:
                check()
            except Exception as error:                  # offline, FBR's site is down, or the online service refused: try again later
                logging.warning("The check for a newer Ordinance did not finish: %s", error)
            finally:
                _running.release()
    threading.Thread(target=work, daemon=True).start()
