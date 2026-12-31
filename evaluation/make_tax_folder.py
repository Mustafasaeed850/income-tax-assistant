"""Makes evaluation/sample_tax_folder: the papers of one made-up person for tax year 2026, to try "My tax folder".

Run:  python evaluation/make_tax_folder.py
"""
from pathlib import Path

import docx
from PIL import Image, ImageDraw, ImageFont

FOLDER = Path(__file__).parent / "sample_tax_folder"
MADE_UP = "SAMPLE FOR TESTING - MADE UP"


def word(name, title, rows):
    d = docx.Document()
    d.add_heading(title, 1)
    d.add_paragraph(MADE_UP)
    table = d.add_table(0, 2)
    for left, right in rows:
        cells = table.add_row().cells
        cells[0].text, cells[1].text = left, right
    d.save(FOLDER / name)


def photo(name, title, rows):
    image, y = Image.new("RGB", (900, 200 + 60 * len(rows)), "white"), 90
    draw, font = ImageDraw.Draw(image), ImageFont.load_default(30)
    draw.text((40, 25), title, "black", ImageFont.load_default(36))
    for left, right in [*rows, (MADE_UP, "")]:
        draw.text((40, y), left, "black", font)
        draw.text((640, y), right, "black", font)
        y += 60
    image.save(FOLDER / name)


if __name__ == "__main__":
    FOLDER.mkdir(exist_ok=True)
    word("salary_certificate.docx", "Certificate of Collection or Deduction of Income Tax",
         [("Period", "1 July 2025 to 30 June 2026"), ("Employee", "Sample Employee"), ("Taxable salary for the year", "3,000,000"), ("Income tax deducted", "340,000")])
    word("salary_slip_may.docx", "Salary Slip for May 2026", [("Employee", "Sample Employee"), ("Gross salary", "250,000"), ("Income tax", "28,333"), ("Net salary", "221,667")])
    photo("school_fee.png", "Sample Public School", [("Fee receipt, class 5", ""), ("Tuition fee for the year", "240,000"), ("Total paid", "240,000")])
    photo("phone_bill.png", "Sample Mobile", [("Mobile bill for the year", ""), ("Calls and internet", "30,000"), ("Advance income tax u/s 236", "4,500"), ("Total payable", "34,500")])
    photo("electricity_bill.png", "Sample Electric Company", [("Electricity bill, whole year", ""), ("Units consumed", "3,900"), ("Total payable", "186,000")])
    word("zakat_receipt.docx", "Zakat receipt", [("Zakat paid under the Zakat and Ushr Ordinance", "50,000")])
    word("rent_receipt.docx", "Rent receipt", [("House rent for the year", "600,000"), ("Total", "600,000")])
    (FOLDER / "school_fee_copy.png").write_bytes((FOLDER / "school_fee.png").read_bytes())
