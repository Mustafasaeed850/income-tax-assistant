"""The payroll from every kind of file. The rows have an empty cell, a total and a footer, which must not become employees."""
import io

import docx
import pymupdf
import pytest

from src import payroll_file as p
from src.file_intake import FileError

HEADER = ["Emp Code", "Name", "Basic", "Gross Salary", "Income Tax", "Net Pay"]
ROWS = [["E1", "Ali Raza", "100,000", "150,000", "6,000", "144,000"],
        ["E2", "Sana Khan", "200,000", "300,000", "38,833", "261,167"],
        ["E3", "Bilal Ahmed", "", "95,000", "-", "95,000"],                  # without Basic, the others must stay in their columns
        ["E4", "Hina Shah", "90,000", "", "", ""]]                           # on leave: reported, not guessed
TOTAL = ["Total", "", "390,000", "545,000", "44,833", "500,167"]
RIGHT = [("Ali Raza", 150_000, 6_000), ("Sana Khan", 300_000, 38_833), ("Bilal Ahmed", 95_000, 0)]
PLACES = [50, 110, 220, 290, 380, 470]


def pdf(lines=False, pages=1, right_aligned=True):
    """lines: with a drawn grid. Without it, only the places of the words show the columns."""
    doc = pymupdf.open()
    for n in range(pages):
        page = doc.new_page()
        page.insert_text((50, 60), "ABC Textiles (Pvt) Ltd, payroll June 2026")
        for i, row in enumerate([HEADER, *ROWS, TOTAL]):
            for j, cell in enumerate(row):
                shift = 60 - pymupdf.get_text_length(cell, fontsize=9) if right_aligned and j > 1 and i else 0
                page.insert_text((PLACES[j] + shift, 100 + 20 * i), cell, fontsize=9)
        if lines:
            for i in range(7):
                page.draw_line((45, 87 + 20 * i), (540, 87 + 20 * i))
            for x in [45, *(x - 5 for x in PLACES[1:]), 540]:
                page.draw_line((x, 87), (x, 207))
        page.insert_text((50, 780), f"Page {n + 1} of {pages}")
    return doc.tobytes()


def photo(data=None):
    return pymupdf.open(stream=data or pdf(), filetype="pdf")[0].get_pixmap(dpi=200).tobytes("png")


def word(merged_title=False):
    document = docx.Document()
    document.add_paragraph("ABC Textiles (Pvt) Ltd")
    rows = ([["Gross salary and income tax, June 2026"] + [""] * 5] if merged_title else []) + [HEADER, *ROWS, TOTAL]
    table = document.add_table(len(rows), 6)
    for i, row in enumerate(rows):
        for j, cell in enumerate(row):
            table.cell(i, j).text = cell
    if merged_title:
        table.cell(0, 0).merge(table.cell(0, 5))
    out = io.BytesIO()
    document.save(out)
    return out.getvalue()


def lines(sign):
    return "\n".join(["ABC Textiles", *(sign.join(row) for row in [HEADER, *ROWS, TOTAL])]).encode()


def aligned():
    return "\n".join("".join(cell.ljust(16) if j < 2 else cell.rjust(16) for j, cell in enumerate(row)).rstrip() for row in [HEADER, *ROWS, TOTAL]).encode()


@pytest.mark.parametrize("name,data", [
    ("lines.pdf", pdf(lines=True)), ("places.pdf", pdf()), ("left.pdf", pdf(right_aligned=False)), ("word.docx", word()), ("title.docx", word(merged_title=True)),
    ("tabs.txt", lines("\t")), ("bars.txt", lines(" | ")), ("semicolons.csv", lines(";")), ("aligned.txt", aligned()), ("excel.txt", lines("\t").decode().encode("utf-16")),
])
def test_every_kind_of_file(name, data):
    read = p.read_payroll(name, data)
    assert read.people == RIGHT and read.columns == ("Gross Salary", "Income Tax")
    assert len(read.unread) == 1 and "E4" in read.unread[0]


def test_a_photo_and_a_scan():
    scan = pymupdf.open()
    scan.new_page().insert_image(pymupdf.Rect(0, 0, 595, 842), stream=photo())
    for name, data in (("photo.png", photo()), ("scan.pdf", scan.tobytes())):
        read = p.read_payroll(name, data)
        assert read.people == RIGHT[:2] and any("E3" in row for row in read.unread), name                # the lone "-" is lost in a photo, so E3 is reported


def test_a_photo_of_each_page():
    assert p.read_payrolls([("1.png", photo()), ("2.docx", word())]).people == RIGHT[:2] + RIGHT


def test_a_table_over_two_pages():
    for data in (pdf(pages=2), pdf(lines=True, pages=2)):
        read = p.read_payroll("two.pdf", data)
        assert read.people == RIGHT * 2 and len(read.unread) == 2


@pytest.mark.parametrize("data,problem", [(b"a,b\n1,2", "columns"), (b"", "columns"), (b"Salary,Tax\n,", "empty"), (b"\xff\xfe\x00", "columns"), (b'Salary"\nTax', "columns")])
def test_a_file_that_is_not_a_payroll(data, problem):
    with pytest.raises(p.PayrollError, match=problem):
        p.read_payroll("p.csv", data)


def test_a_locked_pdf():
    doc = pymupdf.open(stream=pdf(), filetype="pdf")
    with pytest.raises(FileError):
        p.read_payroll("p.pdf", doc.tobytes(encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="x", owner_pw="x"))


def test_the_columns():
    assert p.read_payroll("p.csv", b"Tax on salary,Salary\n6000,150000").people == [("#2", 150_000, 6_000)]
    assert p.read_payroll("p.csv", b"Name,Taxable Salary,Tax Deducted\nA,150000,6000").people == [("A", 150_000, 6_000)]


def test_an_amount_split_by_its_own_comma_is_reported():
    read = p.read_payroll("p.txt", b"Employee, Gross Salary, Income Tax\nE1, 150,000, 6,000\nE2, 150000, 6000")
    assert read.people == [("E2", 150_000, 6_000)] and len(read.unread) == 1
