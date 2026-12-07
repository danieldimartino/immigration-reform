"""
One-time extraction of USCIS's historical national median processing times.
USCIS publishes them only as tables on a web page, and that site refuses
cloud machines, so the author printed the pages to PDF from a browser. Writes
data/history/uscis_processing_times.csv (one row per form, basis for filing
and fiscal year) and uscis_processing_times_notes.csv (the footnotes, notes
and sources printed under each table). Rerun when newly printed pages replace
the PDFs in data/raw/uscis_processing_times/.

    pip install pdfplumber        # not a pipeline dependency
    python tools/extract_uscis_processing_times.py

Source (U.S. Citizenship and Immigration Services, public domain):
  https://egov.uscis.gov/processing-times/historic-pt  (both of its pages)

How the tables are read. Each row is anchored by its six yearly figures,
which sit on one line. The other cells wrap over several lines and are centred
on that line, so the lines of each column are grouped into blocks and a block
belongs to the row whose centre it shares. Footnote marks are told from form
numbers by their smaller type. A row cut in two by a page break is not centred:
its cells start level with the figures and run on above the first row of the
next page, and the two halves are joined. The run stops if any row lacks a
form or description, or any block of text in the table belongs to no row.
"""
import csv
import re
import sys
from pathlib import Path

import pdfplumber

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw" / "uscis_processing_times"
OUT = ROOT / "data" / "history"
SOURCE = "https://egov.uscis.gov/processing-times/historic-pt"

SMALL = 8.0                     # footnote marks are set below this size; body text is 9 or more
VALUE = re.compile(r"\d+(\.\d+)?|N/?A")
SUPERSCRIPT = "⁰¹²³⁴⁵⁶⁷⁸⁹"
TOP, BOTTOM = 28, 765           # the browser's own header and footer lines lie outside these


def words(page):
    return [w for w in page.extract_words(extra_attrs=["size"]) if TOP < w["top"] < BOTTOM]


def lines(ws, gap=4):
    """Words grouped into lines of text, top to bottom."""
    out = []
    for w in sorted(ws, key=lambda w: (w["top"], w["x0"])):
        if out and w["top"] - out[-1][0]["top"] <= gap:
            out[-1].append(w)
        else:
            out.append([w])
    return [sorted(line, key=lambda w: w["x0"]) for line in out]


def centre(w):
    return w["top"] + w["size"] / 2


def read_table(page, n, name):
    """One page's table: its years, the marks beside them, its rows, and any
    text above the first row that carries on a row from the page before."""
    ws = words(page)
    fy = [w for w in ws if w["text"] == "FY"]
    heads = [line for line in lines(fy) if len(line) == 6]
    if not heads:
        return None
    head = heads[0]
    fy_x = [w["x0"] for w in head]
    years_top = max(w["top"] for w in ws if re.fullmatch(r"20\d\d", w["text"])
                    and abs(w["x0"] - fy_x[0]) < 3 and 0 < w["top"] - head[0]["top"] < 20)
    years, year_marks = [], {}
    for x in fy_x:
        y = [w for w in ws if abs(w["top"] - years_top) < 2 and abs(w["x0"] - x) < 3]
        assert len(y) == 1 and re.fullmatch(r"20\d\d", y[0]["text"]), (name, n, "year header", y)
        years.append(int(y[0]["text"]))
    label = lambda text, lo: min(w["x0"] for w in ws if w["text"] == text and w["x0"] > lo
                                 and abs(w["top"] - years_top) < 20)
    desc_x = label("Description", 0) - 30           # "Form Description": start of "Form"
    desc_x = min(w["x0"] for w in ws if w["text"] == "Form" and abs(w["x0"] - desc_x) < 12)
    class_x = label("Classification", desc_x)
    # The table ends at the "Next Page" / "Previous Page" link under it, if this page has one.
    ends = [w["top"] for w in ws if w["text"] in ("Next", "Previous") and w["x0"] < desc_x
            and w["top"] > years_top]
    body = [w for w in ws if years_top + 8 < w["top"] < (min(ends) - 2 if ends else BOTTOM)]
    for w in ws:                                    # a small number beside a year is a footnote mark
        if w["size"] < SMALL and abs(w["top"] - years_top) < 6 and w["x0"] > fy_x[0]:
            year_marks[years[max(i for i, x in enumerate(fy_x) if x <= w["x0"])]] = w["text"]

    cols = {"form": [], "desc": [], "class": [], "value": [], "mark": []}
    for w in body:
        if w["x0"] >= fy_x[0] - 3:
            cols["value"].append(w)
        elif w["size"] < SMALL:
            cols["mark"].append(w)
        elif w["x0"] < desc_x - 3:
            cols["form"].append(w)
        elif w["x0"] < class_x - 3:
            cols["desc"].append(w)
        else:
            cols["class"].append(w)

    rows, carried = [], {"form": [], "desc": [], "class": []}
    for line in lines(cols["value"], gap=2):
        assert len(line) == 6 and all(VALUE.fullmatch(w["text"]) for w in line), \
            (name, n, "figures", [w["text"] for w in line])
        assert all(abs(w["x0"] - x) < 3 for w, x in zip(line, fy_x)), (name, n, "figure not under a year")
        rows.append({"y": centre(line[0]), "values": [w["text"] for w in line], "marks": [],
                     "form": [], "desc": [], "class": [], "cut": False, "page": n})
    for key in ("form", "desc", "class"):
        blocks = []
        for line in lines(cols[key]):               # consecutive lines of one cell are ~14 apart
            if blocks and line[0]["top"] - blocks[-1][-1][0]["top"] <= 18:
                blocks[-1].append(line)
            else:
                blocks.append([line])
        for block in blocks:
            first, last = centre(block[0][0]), centre(block[-1][0])
            row = min(rows, key=lambda r: abs(r["y"] - (first + last) / 2))
            text = " ".join(w["text"] for line in block for w in line)
            text = re.sub(r"(?<=\w-) (?=\w)", "", text) if len(block) > 1 else text   # a word broken at its hyphen
            if abs(row["y"] - (first + last) / 2) <= 4:
                row[key].append(text)
            elif last < rows[0]["y"] - 10:          # above the first row: the end of a cut row
                carried[key].append(text)
            else:                                   # the last row, cut by the end of the page
                assert abs(rows[-1]["y"] - first) <= 2, (name, n, "text belongs to no row", text)
                rows[-1][key].append(text)
                rows[-1]["cut"] = True
    for w in cols["mark"]:
        row = min(rows, key=lambda r: abs(r["y"] - centre(w)))
        assert abs(row["y"] - centre(w)) <= 10 and w["x0"] < desc_x, (name, n, "stray mark", w["text"])
        row["marks"].append(w["text"])
    for r in rows:                                  # some marks are superscript characters instead
        for key in ("form", "desc", "class"):
            for i, text in enumerate(r[key]):
                found = "".join(c for c in text if c in SUPERSCRIPT)
                assert not found or key == "form", (name, n, "superscript outside the form column", text)
                if found:
                    r["marks"].append("".join(str(SUPERSCRIPT.index(c)) for c in found))
                    r[key][i] = "".join(c for c in text if c not in SUPERSCRIPT).strip()
    return years, year_marks, rows, carried


def read_tables(pdf, name):
    """Every row of the PDF's table, with rows cut by a page break joined up."""
    out, years, year_marks = [], None, {}
    for n, page in enumerate(pdf.pages, 1):
        got = read_table(page, n, name)
        if got is None:
            continue
        assert years in (None, got[0]), (name, n, "years change between pages", got[0])
        years, rows, carried = got[0], got[2], got[3]
        year_marks.update(got[1])
        if any(carried.values()):
            assert out and out[-1]["cut"], (name, n, "text above the first row carries on nothing", carried)
            for key, texts in carried.items():
                assert len(texts) <= 1 and (not texts or out[-1][key]), (name, n, "cannot join", texts)
                if texts:
                    out[-1][key] = [out[-1][key][0] + " " + texts[0]]
        out += rows
    flat = []
    for r in out:
        assert len(r["form"]) == 1 and len(r["desc"]) == 1 and len(r["class"]) <= 1, \
            (name, r["page"], "row is missing a cell or has two", r)
        for year, v in zip(years, r["values"]):
            flat.append({"form": r["form"][0], "form_description": r["desc"][0],
                         "classification": (r["class"] or [""])[0], "fiscal_year": year,
                         "median_months": "" if v in ("N/A", "NA") else v, "as_published": v,
                         "form_footnote": ";".join(r["marks"]), "year_footnote": year_marks.get(year, ""),
                         "source_file": name, "page": r["page"]})
    return flat


def read_notes(pdf, name):
    """The references, notes and sources printed under the table, one row each."""
    stream = []
    for page in pdf.pages:
        for line in lines(words(page)):
            for w in line:
                stream.append("\x01" + w["text"] + "\x02" if w["size"] < SMALL and w["x0"] < 60 else w["text"])
            stream.append("\n")
    text = " ".join(stream)
    text = text[text.index("Table Key:"):]
    key, rest = text.split("References:", 1)
    refs, rest = rest.split("Note(s):", 1)
    notes, sources = rest.split("Source(s):", 1)
    sources = re.split(r"\n\s*\n|Other case processing", sources)[0] if "Other case" in sources else sources
    tidy = lambda s: re.sub(r"- (?=[a-z0-9])", "-", re.sub(r"\s+", " ", s)).strip()
    out = [{"source_file": name, "kind": "key", "mark": "", "text": tidy(key.replace("Table Key:", ""))}]
    for mark, body in re.findall(r"\x01(\d+)\x02([^\x01]*)", refs):
        out.append({"source_file": name, "kind": "reference", "mark": mark, "text": tidy(body)})
    for kind, block in (("note", notes), ("source", sources)):
        for mark, body in re.findall(r"(?:^|\n)\s*(\d+)\) (.*?)(?=\n\s*\d+\) |\Z)", block, re.S):
            out.append({"source_file": name, "kind": kind, "mark": mark, "text": tidy(body)})
    return out


def main():
    pdfs = sorted(RAW.glob("*.pdf"))
    if not pdfs:
        sys.exit(f"FAIL: no PDFs in {RAW}")
    rows, notes, cover = [], [], {}
    for path in pdfs:
        with pdfplumber.open(path) as pdf:
            first = pdf.pages[0].extract_text()
            assert SOURCE in first, (path.name, "is not a print of", SOURCE)
            cover[path.name] = re.search(r"Fiscal Year \d{4} to \d{4}[^\n]*", first).group(0)
            got = read_tables(pdf, path.name)
            notes += read_notes(pdf, path.name)
        years = sorted({r["fiscal_year"] for r in got})
        a, b = map(int, re.findall(r"\d{4}", cover[path.name])[:2])
        assert years == list(range(a, b + 1)), (path.name, "years do not match its heading", years)
        marks = {m for r in got for m in r["form_footnote"].split(";") + [r["year_footnote"]] if m}
        known = {n["mark"] for n in notes if n["source_file"] == path.name and n["kind"] == "reference"}
        assert marks <= known, (path.name, "footnote marks with no footnote", sorted(marks - known))
        print(f"{path.name}: {cover[path.name]}: {len(got) // 6} rows, {len(got)} figures")
        rows += got
    rows.sort(key=lambda r: (r["source_file"], r["page"]))
    seen = set()
    for r in rows:
        k = (r["form"], r["classification"], r["fiscal_year"])
        assert k not in seen, ("the same form, basis and year twice", k)
        seen.add(k)
    OUT.mkdir(parents=True, exist_ok=True)
    for name, data in (("uscis_processing_times.csv", rows), ("uscis_processing_times_notes.csv", notes)):
        with open(OUT / name, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(data[0]))
            w.writeheader()
            w.writerows(data)
        print(f"wrote data/history/{name}: {len(data)} rows")


if __name__ == "__main__":
    main()
