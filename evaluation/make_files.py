"""Writes the 10 made-up files that test file intake (two per type) to evaluation/files, with what should be read from them.

All people, companies and numbers are invented. The expected figures were worked out by hand from the slab tables.
Run:  python -m evaluation.make_files
"""
import io
import json
import random
from email.message import EmailMessage
from pathlib import Path

import docx
import pymupdf
from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = Path(__file__).parent / "files"
CNIC, IBAN, PHONE = "99999-9999999-9", "PK00TEST0000999999999999", "0300-0000000"
NOTE = "Made-up sample for testing"


def slip(month, rows, name="Sample Employee"):
    """Lines of a salary slip: a string is a heading, a tuple is a table row."""
    return ["Example Textiles (Pvt) Ltd", f"Salary Slip for {month}", NOTE, ("Employee", name), ("CNIC", CNIC),
            ("Bank account", IBAN), *rows]


def make_docx(lines):
    d = docx.Document()
    table = None
    for line in lines:
        if isinstance(line, str):
            d.add_paragraph(line)
            table = None
        else:
            if table is None or len(table.columns) != len(line):
                table = d.add_table(rows=0, cols=len(line))
            for cell, value in zip(table.add_row().cells, line):
                cell.text = value
    out = io.BytesIO()
    d.save(out)
    return out.getvalue()


def make_pdf(lines):
    d = pymupdf.open()
    page = d.new_page()
    for i, line in enumerate(lines):
        for j, value in enumerate([line] if isinstance(line, str) else line):
            page.insert_text((60 + j * 190, 70 + i * 22), value, fontsize=11)
    return d.tobytes()


def make_image(lines, tilt=0, photo=False):
    font = ImageFont.load_default(26)
    image = Image.new("RGB", (1150, 80 + 48 * len(lines)), "white")
    draw = ImageDraw.Draw(image)
    for i, line in enumerate(lines):
        for j, value in enumerate([line] if isinstance(line, str) else line):
            draw.text((50 + j * 380, 40 + i * 48), value, fill="black", font=font)
    out = io.BytesIO()
    if photo:
        image = image.rotate(tilt, expand=True, fillcolor=(120, 105, 90)).filter(ImageFilter.GaussianBlur(1.1))
        rng = random.Random(1)
        noise = Image.frombytes("L", image.size, bytes(rng.randrange(150, 256) for _ in range(image.width * image.height)))
        image = Image.blend(image, Image.merge("RGB", [noise] * 3), 0.18)
        image.save(out, "JPEG", quality=60)
    else:
        image.save(out, "PNG")
    return out.getvalue()


def make_email(subject, text=None, html=None, attachment=None):
    m = EmailMessage()
    m["From"], m["To"], m["Subject"] = "hr@example.com", "employee@example.com", subject
    m.set_content(text) if text else m.set_content(html, subtype="html")
    if attachment:
        name, data = attachment
        m.add_attachment(data, maintype="application", subtype="octet-stream", filename=name)
    return bytes(m)


certificate = lambda year, salary, tax: [
    "Example Textiles (Pvt) Ltd", "Certificate of Collection or Deduction of Income Tax", NOTE,
    f"Period: 1 July {year - 1} to 30 June {year}", ("Employee", "Sample Employee"), ("CNIC", CNIC),
    ("Taxable salary for the year", f"Rs {salary}"), ("Income tax deducted", f"Rs {tax}")]

email_slip = make_pdf(slip("November 2026", [
    ("Earnings", "This month", "Year to date"), ("Basic salary", "110,000", "550,000"), ("House rent", "50,000", "250,000"),
    ("Conveyance", "20,000", "100,000"), ("Gross salary", "180,000", "900,000"), ("Income tax", "12,300", "61,500"),
    ("EOBI", "400", "2,000"), ("Net pay", "167,300", "836,500")]))

FILES = {
    "email_1_body.eml": make_email("Your November 2026 salary", text=(
        f"Dear colleague,\n\n{NOTE}.\nYour gross salary for November 2026 is Rs 2.5 lakh. We deducted Rs 23,000 income tax from it,\n"
        f"so Rs 227,000 was sent to account {IBAN}.\nQuestions? Call {PHONE}.\n\nHR")),
    "email_2_attachment.eml": make_email("Salary slip attached", html=f"<p>Please find your slip attached.</p><p>{NOTE}</p>",
                                         attachment=("slip_nov_2026.pdf", email_slip)),
    "word_1_slip.docx": make_docx(slip("October 2026", [
        ("Item", "Current", "YTD"), ("Basic salary", "100,000", "400,000"), ("House rent allowance", "45,000", "180,000"),
        ("Medical allowance", "10,000", "40,000"), ("Utilities", "5,000", "20,000"), ("Total earnings", "160,000", "640,000"),
        ("Provident fund", "8,000", "32,000"), ("Withholding tax", "7,100", "28,400"),
        ("Total deductions", "15,100", "60,400"), ("Net salary", "144,900", "579,600")])),
    "word_2_certificate.docx": make_docx(certificate(2026, "3,000,000", "276,000")),
    "pdf_1_slip.pdf": make_pdf(slip("September 2026", [
        ("Basic salary", "250,000.00"), ("House rent", "75,000.00"), ("Medical (exempt)", "25,000.00"), ("Gross pay", "350,000.00"),
        ("Taxable salary", "325,000.00"), ("Income tax", "40,917.00"), ("Loan recovery", "10,000.00"), ("Net pay", "299,083.00")])),
    "pdf_2_scanned.pdf": None,          # filled in below
    "csv_1_statement.csv": (
        f"Example Bank account statement,,,,\nAccount number,{IBAN},,,\n{NOTE},,,,\n\n"
        "Date,Description,Debit,Credit,Balance\n" + "".join(
            f"2026-{m:02}-28,SALARY {name} EXAMPLE TEXTILES,,187000.00,{250000 + i * 40000}.00\n"
            f"2026-{m:02}-29,ATM WITHDRAWAL,50000.00,,{200000 + i * 40000}.00\n"
            for i, (m, name) in enumerate([(7, "JUL"), (8, "AUG"), (9, "SEP"), (10, "OCT"), (11, "NOV")]))
        + "2026-11-30,PROFIT ON DEPOSIT,,3120.00,363120.00\n").encode(),
    "csv_2_statement.csv": ("Transaction Date,Particulars,Withdrawal,Deposit\n" + "".join(
        f'01/{m:02}/2026,Payroll transfer ref {m}00{m},,"{amount}"\n05/{m:02}/2026,IBFT from {PHONE},,"15,000"\n'
        for m, amount in [(4, "120,000"), (5, "120,000"), (6, "120,000"), (7, "144,000"), (8, "144,000"), (9, "144,000")])).encode(),
    "image_1_screenshot.png": make_image(slip("August 2026", [
        ("Basic salary", "60,000"), ("Allowances", "35,000"), ("Gross salary", "95,000"), ("Income tax", "450"), ("Net pay", "94,550")])),
    "image_2_photo.jpg": make_image(slip("November 2026", [
        ("Basic salary", "180,000"), ("House rent", "70,000"), ("Fuel allowance", "25,000"), ("Gross salary", "275,000"),
        ("Income tax", "31,500"), ("Advance salary", "20,000"), ("Net pay", "223,500")]), tilt=3, photo=True),
}
scan = pymupdf.open()
scan.new_page(width=575, height=330).insert_image(pymupdf.Rect(20, 20, 555, 310), stream=make_image(certificate(2026, "12,000,000", "3,381,000")))
FILES["pdf_2_scanned.pdf"] = scan.tobytes()

# salary, its period, tax deducted, tax year; then the tax due and (deducted - due) for the same period, worked out by hand
EXPECTED = {
    "email_1_body.eml": (250_000, "monthly", 23_000, 2027, 23_000, 0),
    "email_2_attachment.eml": (180_000, "monthly", 12_300, 2027, 9_300, 3_000),
    "word_1_slip.docx": (160_000, "monthly", 7_100, 2027, 7_100, 0),
    "word_2_certificate.docx": (3_000_000, "yearly", 276_000, 2026, 300_000, -24_000),
    "pdf_1_slip.pdf": (325_000, "monthly", 40_917, 2027, 40_917, 0),
    "pdf_2_scanned.pdf": (12_000_000, "yearly", 3_381_000, 2026, 3_685_290, -304_290),        # surcharge was not deducted
    "csv_1_statement.csv": (200_000, "monthly", None, 2027, 13_000, None),                    # worked back from take-home pay
    "csv_2_statement.csv": (150_000, "monthly", None, 2027, 6_000, None),
    "image_1_screenshot.png": (95_000, "monthly", 450, 2027, 450, 0),
    "image_2_photo.jpg": (275_000, "monthly", 31_500, 2027, 28_417, 3_083),
}

if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    for name, data in FILES.items():
        (OUT / name).write_bytes(data)
    keys = ("salary", "salary_period", "tax_deducted", "tax_year", "tax_due", "difference")
    (OUT / "expected.json").write_text(json.dumps({n: dict(zip(keys, v)) for n, v in EXPECTED.items()}, indent=1), encoding="utf-8")
    print(f"Wrote {len(FILES)} files to {OUT}")
