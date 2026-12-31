"""Turn the official FBR documents into cited text chunks: data/processed/chunks.jsonl

Run:  python -m src.build_knowledge_base

The Ordinance PDF prints current law at 10 pt and footnotes at 8 pt. The footnotes quote repealed
wording (including old tax slabs), so only the current-law text is kept. The one current table
printed at 8 pt that matters here, the penalties in section 182, comes from ordinance_penalties.md.
"""
import html
import json
import re
from pathlib import Path

import pymupdf
from langchain_text_splitters import RecursiveCharacterTextSplitter

RAW, OUT = Path("data/raw"), Path("data/processed")
CHUNK_SIZE, CHUNK_OVERLAP = 1200, 150        # characters
MIN_BODY_SIZE = 9.5                          # pt; smaller text is footnotes and footnote markers
MARGIN_TOP, MARGIN_BOTTOM = 55, 600          # running header and page number

FBR = "https://download1.fbr.gov.pk/Docs/"
ORDINANCE = {"doc_id": "ordinance", "title": "Income Tax Ordinance 2001 (amended up to 30.06.2026)",
             "url": FBR + "2026724177725705IncomeTaxOrdinanace2001.pdf"}
RATE_CARD = {"doc_id": "rate-card-2027", "title": "FBR Withholding Tax Rate Card (Finance Act 2026)",
             "url": FBR + "202681113864992WithholdingTaxRatesCard2027.pdf"}
# FBR guidance pages whose content was checked against the current Ordinance. Left out on purpose:
# income-tax-basics (120-day residence rule, omitted in 2021), refund (2-year limit, now 3 years),
# active-taxpayer-list (2020-21 examples), revising-return and late-return (less complete than the law),
# due-dates and tax-asaan (no usable text).
WEB = "https://www.fbr.gov.pk/categ/"
WEB_PAGES = {
    "register": WEB + "register-income-tax/51147/30846/61149",
    "file-return": WEB + "file-income-tax-return/51147/80860/71158",
    "iris-password": WEB + "file-income-tax-return/51147/80860/71159",
    "completing-return": WEB + "file-income-tax-return/51147/80860/71160",
    "record-keeping": WEB + "file-income-tax-return/51147/80860/71163",
    "pay-income-tax": WEB + "pay-income-tax/51147/40850/81156",
}

# What each part of the Second Schedule is about, from its own headings, so that its clauses can be found
PART_TITLES = {"Second Schedule – Part-I": "exemptions from total income",
               "Second Schedule – Part-II": "reduction in tax rates",
               "Second Schedule – Part III": "reduction in tax liability",
               "Second Schedule – Part IV": "exemption from specific provisions"}
# Everyday words for the rate card sections a salaried person meets, so that they can be found
PLAIN_NAMES = {"149 ": "tax deducted from salary by the employer", "151 ": "bank profit or interest on savings and deposits",
               "231AB": "taking cash out of the bank", "231B": "buying, registering or transferring a car",
               "234 ": "yearly motor vehicle (token) tax on a car already owned", "236C ": "selling a house, flat or plot",
               "236K": "buying a house, flat or plot", "236Y": "paying or sending money abroad by debit or credit card",
               "236CB": "wedding hall and function bills"}
REFERENCE = re.compile(r"(Division[- ]|Schedule read with|Tenth Schedule|Schedule$|Section \d|R\.\d)")
RATE_COLUMNS = "(columns: item | rate for filers, on the Active Taxpayers List | rate for non-filers, not on it)"

splitter = RecursiveCharacterTextSplitter(chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP,
                                          separators=["\n", ". ", "; ", " ", ""])
SECTION = re.compile(r"^[\[\s]*(\d{1,3}[A-Z]{0,3})\s*\.\s*(.*)")
CLAUSE = re.compile(r"^[\[\s]*(\(\w{1,5}\)|\d{1,3}[A-Z]{0,2}\.|Provided|Explanation|TABLE)")
DIVISION = re.compile(r"^\[*\s*(Division\s+[IVXLC]+[A-Z]{0,2})\b", re.I)


def clean(text):
    return re.sub(r"\s+", " ", text.replace("\ufffd", "-")).strip()


def section_label(number, rest):
    title = re.split(r"\s*[-\u2010-\u2015]+\s*\(?|\.(?:\s|$)|:", rest)[0].strip(" .-[]")
    return f"Section {number}. {title}".strip()


def ordinance_sections(pdf=RAW / "ordinance_2026-06-30.pdf"):
    """Yield (section label, pages, text) for each section, or division of a schedule. pages: [(where the page starts in the text, page number)]."""
    doc = pymupdf.open(pdf)
    label, pages, lines, schedule = None, None, [], ""
    for page_no, page in enumerate(doc, 1):
        for block in page.get_text("dict")["blocks"]:
            for line in block.get("lines", []):
                y, spans = line["bbox"][1], line["spans"]
                if y < MARGIN_TOP:                           # running header names the schedule
                    header = clean("".join(s["text"] for s in spans)).strip("_ ")
                    if header:
                        new = header if "Schedule" in header else ""
                        if new != schedule:
                            schedule = new
                            if schedule:
                                if label:
                                    yield label, pages, "\n".join(lines)
                                label, pages, lines = schedule, [(0, page_no)], []
                    continue
                body = [s for s in spans if s["size"] >= MIN_BODY_SIZE and s["size"] < 20 and not s["flags"] & 1]
                text = clean("".join(s["text"] for s in body))
                if y >= MARGIN_BOTTOM or not text:
                    continue
                bold = any(s["flags"] & 16 for s in body[:3])
                new_label = None
                if bold and not schedule and (m := SECTION.match(text)):
                    new_label = section_label(m[1], m[2])
                elif re.search(r"4AB[\])] Subject to", text):             # printed without a heading of its own
                    new_label = "Section 4AB. Surcharge"
                elif bold and schedule and (m := DIVISION.match(text)):
                    new_label = f"{schedule}, Division {m[1].split()[1].upper()}"
                if new_label:
                    if label:
                        yield label, pages, "\n".join(lines)
                    label, pages, lines = new_label, [(0, page_no)], []
                if pages and pages[-1][1] != page_no:
                    pages.append((len("\n".join(lines)), page_no))
                if len(lines) == 1 and re.fullmatch(r"Section \w+\.", label or ""):
                    label = section_label(label[8:-1], text)      # number and title are on separate lines
                if lines and not CLAUSE.match(text) and not new_label:
                    lines[-1] += " " + text                       # same sentence, wrapped line
                else:
                    lines.append(text)
    yield label, pages, "\n".join(lines)


def markdown_sections(path):
    """Yield (doc title, url, section label, text) from a markdown file with # and ## headings."""
    title = url = label = None
    lines = []
    for line in re.sub(r"(?s)<!--.*?-->", "", path.read_text(encoding="utf-8")).splitlines() + ["## "]:
        if line.startswith("#"):
            if label and lines:
                yield title, url, label, "\n".join(lines)
            lines = []
            if line.startswith("# "):
                title, label = line[2:].strip(), None
            else:
                label = line[3:].strip()
        elif line.startswith("Source: "):
            url = line[8:].strip()
        elif line.strip():
            lines.append(line.strip())


def web_page(name):
    """Return (heading, text) of the main part of an FBR guidance page."""
    page = (RAW / "web" / f"{name}.html").read_text(encoding="utf-8", errors="replace")
    main = page[page.rfind("<h2"):]
    main = re.split(r'<div class="row col-sm-offset-3|<footer|glyphicon', main)[0]
    heading = clean(html.unescape(re.sub(r"<[^>]+>", " ", main[:main.find("</h2>")])))
    parts = re.findall(r"(?s)<(?:p|li|h3)[^>]*>(.*?)</(?:p|li|h3)>", main)
    return heading, "\n".join(t for p in parts if (t := clean(html.unescape(re.sub(r"<[^>]+>", " ", p)))))


def rate_card_sections():
    """Yield (section label, pages, text): one line per rate, labelled filer / non-filer in the header."""
    label, pages, lines = None, None, []
    for page_no, page in enumerate(pymupdf.open(RAW / "wht_rate_card_2027.pdf"), 1):
        for table in page.find_tables().tables:
            for row in table.extract():
                cells = [clean(c) for c in row if c and c.strip()]
                cells = [c for c in cells if not REFERENCE.match(c)]       # legal references only split the tables up
                if not cells:
                    continue
                if re.match(r"^\d{3}[A-Z]{0,2}(\(\w+\))?\.? [A-Z]", cells[0]):
                    if label:
                        yield label, pages, "\n".join(lines)
                    label, pages, lines = cells[0], [(0, page_no)], []
                if pages and pages[-1][1] != page_no:
                    pages.append((len("\n".join(lines)), page_no))
                lines.append(" | ".join(cells))
    yield label, pages, "\n".join(lines)


def build(pdf=RAW / "ordinance_2026-06-30.pdf", ordinance=ORDINANCE, out=OUT / "chunks.jsonl", extra=(), rate_card=True):
    """extra: more sections of the Ordinance. src/updates.py passes all of these for a newer Ordinance."""
    chunks, counts = [], {}

    def add(doc_id, title, url, section, text, pages=((0, None),), note=""):
        place = 0
        for piece in splitter.split_text(text):
            place = max(place, text.find(piece, place))
            page = [number for start, number in pages if start <= place + 1][-1]
            if len(piece) < 40:
                continue
            i = counts[doc_id] = counts.get(doc_id, 0) + 1
            chunks.append({"chunk_id": f"{doc_id}-{i:04d}", "doc_id": doc_id, "title": title, "url": url,
                           "section": section, "page": page, "text": f"{title} > {section}\n{note}{piece}"})

    # The Ordinance starts with a table of contents; keep text from Section 1 onwards.
    started = False
    for section, pages, text in ordinance_sections(pdf):
        started = started or (section.startswith("Section 1.") and len(text) > 200)
        if started:
            section = f"{section}: {PART_TITLES[section]}" if section in PART_TITLES else section
            add(**ordinance, section=section, pages=pages, text=text)
    for section, pages, text in extra:
        add(**ordinance, section=section, pages=pages, text=text)
    for title, url, section, text in markdown_sections(OUT / "ordinance_penalties.md"):
        add("ordinance", title, url, section, text, pages=[(0, 408)])
    for title, url, section, text in markdown_sections(OUT / "circulars.md"):
        add("circular-" + re.search(r"No\. (\d)", title)[1], title, url, section, text)
    for section, pages, text in rate_card_sections() if rate_card else ():
        plain = next((name for start, name in PLAIN_NAMES.items() if section.startswith(start)), None)
        add(**RATE_CARD, section=f"{section} ({plain})" if plain else section, pages=pages,
            text=text, note=RATE_COLUMNS + "\n")
    for name, url in WEB_PAGES.items():
        heading, text = web_page(name)
        add("fbr-web", "FBR website guidance", url, heading, text)

    with open(out, "w", encoding="utf-8") as f:
        f.writelines(json.dumps(c, ensure_ascii=False) + "\n" for c in chunks)
    return chunks, counts


if __name__ == "__main__":
    chunks, counts = build()
    print(f"{len(chunks)} chunks:", counts)
