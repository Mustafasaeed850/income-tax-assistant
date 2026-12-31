"""Reads a company's payroll from a CSV, text, PDF, Word file or photo, with code only.

A file can be read in more than one way (a PDF by its lines or by the places of its words). Each way gives rows of cells; the one
that finds the most employees is kept. An empty cell must not move the figures beside it into the wrong column, so a row that
does not fit the columns is reported and not guessed.
"""
import csv
import io
import re
from dataclasses import dataclass
from pathlib import Path

import docx
import pymupdf

from src.file_intake import IMAGES, FileError, image_rows, is_scanned
from src.tax_calculator import parse_amount

TYPES = ("csv", "txt", "pdf", "docx", *(s[1:] for s in IMAGES))
COLUMNS = {"employee": r"employee|name|\bid\b|\bno\b|code", "salary": r"gross|taxable|salary|\bpay\b", "tax": r"income tax|\btax(?!able)|wht|withh"}
HEADER_WITHIN = 40            # rows; a letterhead can stand above the table
MAX_EMPLOYEES = 20_000
_NOT_EMPLOYEES = re.compile(r"(?i)^\W*$|^\W*(?:(?:grand|sub|page)[\s-]*)?totals?\b|^\W*page \d+")
_NO_TAX = re.compile(r"(?i)\s*(?:[-–—]|nil)\s*")


class PayrollError(ValueError):
    """args[0] is a key of the payroll errors in tools_text."""


@dataclass
class Payroll:
    people: list              # (employee, monthly salary, monthly tax)
    unread: list              # the text of each row that could not be read
    columns: tuple            # the headings the salary and the tax were taken from


def read_payrolls(files):
    """[(name, data)] -> one payroll, for a photo of each page or a file for each branch."""
    read = [read_payroll(*file) for file in files]
    return Payroll([p for r in read for p in r.people], [row for r in read for row in r.unread], read[0].columns)


def read_payroll(name, data):
    best = None
    for rows in _ways_to_read(Path(name).suffix.lower(), data):
        found = _employees(rows)
        if found and (best is None or len(found.people) > len(best.people)):
            best = found
    if best is None:
        raise PayrollError("columns")
    if not best.people:
        raise PayrollError("empty")
    if len(best.people) > MAX_EMPLOYEES:
        raise PayrollError("too_long")
    return best


def _ways_to_read(kind, data):
    if kind in (".csv", ".txt"):
        yield from _from_text(_decode(data))
    elif kind == ".docx":
        blocks = list(docx.Document(io.BytesIO(data)).iter_inner_content())
        yield [row for block in blocks if hasattr(block, "rows") for row in _word_rows(block)]
        yield from _from_text("\n".join(block.text for block in blocks if not hasattr(block, "rows")))
    elif kind == ".pdf":
        with pymupdf.open(stream=data, filetype="pdf") as pdf:
            if pdf.needs_pass:
                raise FileError("locked")
            yield [[" ".join((cell or "").split()) for cell in row] for page in pdf for table in page.find_tables().tables for row in table.extract()]
            yield _by_place([line for page in pdf for line in _pdf_lines(page)])
    else:
        yield _by_place(image_rows(data))


def _decode(data):
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):          # "Unicode text" of Excel and Notepad
        return data.decode("utf-16", errors="replace")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


def _from_text(text):
    for sign in ",;\t|":
        try:
            yield list(csv.reader(io.StringIO(text), delimiter=sign))
        except csv.Error:
            pass
    yield _by_place([[(m.start(), m.end(), m.group()) for m in re.finditer(r"\S+(?: \S+)*", line)] for line in text.expandtabs().splitlines()])


def _word_rows(table):
    for row in table.rows:
        cells = row.cells                                # a merged cell comes back once for every column it covers
        yield [" ".join(c.text.split()) if i == 0 or c._tc is not cells[i - 1]._tc else "" for i, c in enumerate(cells)]


def _pdf_lines(page):
    words = page.get_text("words")
    if not words or is_scanned(page, words):
        return image_rows(page.get_pixmap(dpi=200).tobytes("png"))
    lines = []
    for x0, y0, x1, y1, word, *_ in sorted(words, key=lambda w: ((w[1] + w[3]) / 2, w[0])):
        middle = (y0 + y1) / 2
        if not lines or middle - lines[-1][0] >= (y1 - y0) / 2:
            lines.append((middle, []))
        lines[-1][1].append((x0, x1, word, y1 - y0))
    return [_cells(sorted(words)) for _, words in lines]


def _cells(words):
    """Words of one line -> cells, split where the gap is wider than a space."""
    cells = []
    for x0, x1, word, height in words:
        if cells and x0 - cells[-1][1] < height / 2:
            cells[-1] = (cells[-1][0], x1, f"{cells[-1][2]} {word}")
        else:
            cells.append((x0, x1, word))
    return cells


def _by_place(lines):
    """Lines of (left, right, text) -> rows of cells. Complete lines show where each column is; a line with an empty cell is then
    put into the columns it stands under. A line that does not fit has all its text in the first cell, so it is reported."""
    start = next((i for i, line in enumerate(lines[:HEADER_WITHIN]) if _header([c[2] for c in line])), None)
    if start is None:
        return []
    width = len(lines[start])
    full = [line for line in lines[start:] if len(line) == width]
    places = [(min(line[i][0] for line in full), max(line[i][1] for line in full)) for i in range(width)]
    rows = []
    for line in lines[start:]:
        if len(line) == width:
            rows.append([c[2] for c in line])
            continue
        row = [""] * width
        for left, right, text in line:
            # the overlap in width; below zero it is the distance to the column
            column = max(range(width), key=lambda i: min(right, places[i][1]) - max(left, places[i][0]))
            if row[column]:
                row = [" | ".join(c[2] for c in line)] + [""] * (width - 1)
                break
            row[column] = text
        rows.append(row)
    return rows


def _header(row):
    """{"employee", "salary", "tax": number of the column}, or None if this row is not the heading of a payroll."""
    found, free = {}, list(range(len(row)))
    for name in ("tax", "salary", "employee"):          # "Income tax on salary" is the tax column, so tax comes first
        found[name] = next((i for word in COLUMNS[name].split("|") for i in free if re.search(word, row[i], re.I)), None)
        free = [i for i in free if i != found[name]]
    return found if found["tax"] is not None and found["salary"] is not None else None


def _employees(rows):
    start, found = next(((i, h) for i, row in enumerate(rows[:HEADER_WITHIN]) if (h := _header(row))), (None, None))
    if not found:
        return None
    header, people, unread = rows[start], [], []
    for number, row in enumerate(rows[start + 1:], start + 2):
        filled = [cell.strip() for cell in row if cell.strip()]
        if not filled or _NOT_EMPLOYEES.match(filled[0]) or row == header:             # the heading is repeated on every page
            continue
        try:
            if any(cell.strip() for cell in row[len(header):]):                       # 150,000 without quotes in a CSV is two cells
                raise ValueError("more cells than columns")
            salary, tax = parse_amount(row[found["salary"]]), row[found["tax"]]
            tax = 0 if _NO_TAX.fullmatch(tax) else parse_amount(tax)
        except (ValueError, IndexError):
            unread.append(" | ".join(filled))
            continue
        name = row[found["employee"]].strip() if found["employee"] is not None else ""
        people.append((name or f"#{number}", salary, tax))
    return Payroll(people, unread, (header[found["salary"]].strip(), header[found["tax"]].strip()))
