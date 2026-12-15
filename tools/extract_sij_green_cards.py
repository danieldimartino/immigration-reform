"""Green cards given to special immigrant juveniles, one row per fiscal year.

One-time reader (rerun when a new yearbook edition is added to the archive). It
reads the Yearbook of Immigration Statistics tables already held, exactly as INS
and DHS published them, in data/raw/ohss_yearbook, and writes one file to
data/history. Nothing is downloaded and nothing is unpacked to disk. The file
readers (zip members, the old binary .xls format, cell values) are the ones in
tools/extract_lpr_classes_history.py, imported from there.

Run:  python tools/extract_sij_green_cards.py        (about half a minute)
The file is written only if every check passes; otherwise the exit code is 1.


What is counted

Special immigrant juveniles (SIJ) are children a juvenile court found abused,
abandoned or neglected. Their green cards are counted against the employment-
based fourth preference (EB-4, "special immigrants"), although no employer is
involved. The yearbook prints them inside the fourth-preference block of its
detailed class-of-admission table, under the wording "Juvenile court
dependents" in every edition held (none says "special immigrant juveniles"),
with two class-of-admission codes: SL1 (new arrivals) and SL6 (adjustments of
status). This tool finds the lines by those two codes, so a change of wording
would not lose them.

    green_cards_special_immigrant_juveniles.csv
    fiscal_year, sij_green_cards, eb4_total, label_printed, table, edition, source_file, note

    sij_green_cards  SL1 + SL6, each taken from the table's Total column.
    eb4_total        the fourth-preference total printed in the SAME table, so that
                     sij_green_cards / eb4_total is a share from one source.
    label_printed    the wording of the line(s) read, as printed.
    table, edition   the table's number in that edition; the edition is the fiscal year,
                     because this table covers one fiscal year per edition.
    source_file      the file under data/raw/ohss_yearbook (zip member after the slash).
    note             the SL1 / SL6 parts and anything to know about the year.


The table, edition by edition

    FY2005 on    Table 7, "Persons Obtaining Lawful (2005-2012: Legal) Permanent Resident
                 Status by Type and Detailed Class of Admission". Columns: Total,
                 Adjustments of status, New arrivals. EB-4 is the row "Fourth: (Certain)
                 special immigrants". The files are the ones listed in DETAILED in
                 extract_lpr_classes_history.py; FY2012 is read from the yearbook PDF
                 because the archive has no spreadsheet of that edition's tables.
    FY2002-2004  Table 5, "Immigrants Admitted by Type and Class of Admission". Same three
                 columns. EB-4 is "Total, 4th preference" under "Total, employment
                 preferences".
    FY1999-2001  Table 5, same title. Nine columns: all immigrants, new arrivals and
                 adjustments, each split into total, principals and derivatives. EB-4 is
                 "Total, employment 4th preference, special immigrants"; the juveniles
                 have a heading line "Total, juvenile court dependents" over the SL1 and
                 SL6 lines. Every juvenile is a principal: the derivative cells are "X"
                 or zero, so there is nothing to add.
    FY1994-1998  Table 5, "Immigrants Admitted by Region of Birth and Type and Class of
                 Admission". Columns: Total, then the regions of birth (six, plus
                 "Unknown" in FY1997-1998). Same headings as FY1999-2001. FY1996 and
                 FY1998 are spreadsheets; FY1994, FY1995 and FY1997 are read from the
                 yearbook PDFs (see below).


Caveats

  - FY1992 and FY1993 are missing. The archive's first edition is the 1994 yearbook, the
    table covers one year per edition, and no later table prints the juvenile line for an
    earlier year. Nothing is estimated for them.
  - Each figure is the one first printed for its year. Later editions revised the class
    totals (the 2005 edition restated FY1996-2004) but never reprinted this line, so
    eb4_total here can differ from data/history/green_cards_by_class_long.csv, which takes
    each year from the newest edition that prints it. CHECK 3 lists every difference.
  - FY2007-2009: the yearbook printed Iraqi and Afghan special-immigrant lines (class codes
    SI and SQ) under "Fourth"; later editions count them outside EB-4. eb4_total is the
    total as printed in that year's Table 7, so it is 443, 1,770 and 3,131 above the long
    file and the juvenile share of it is correspondingly lower. The note column says so.
  - FY2023 on: DHS rounds every cell to the nearest 10. The figures are kept as printed.
  - No juvenile cell is withheld ("D") in any edition held. If one ever is, the year is
    left out and the run says so; nothing is filled in.
  - A class with nobody in it is not printed. FY1994-1997 and FY2020 on have no SL1 (new
    arrivals) line; the note says "no SL1 line printed" rather than recording a zero the
    table does not show.
  - PDFs. FY1997 and FY2012 are typeset PDFs whose text is the publisher's own. FY1994 and
    FY1995 are scans of the printed book with a machine-read (OCR) text layer, and that
    layer has misread digits on other lines of the same table ("19343" for 1,343). Their
    figures are accepted only because each row used adds up: the region columns sum to the
    row's Total, for the EB-4 row and for the juvenile row. In the FY1995 text the heading
    line "Total, juvenile court dependents" lost its Total (the six region figures survive
    and equal the SL6 line's), so the figure is the SL6 line's. On 2026-12-14 the rows
    were also compared by eye with the page images: 501 of 10,406 (FY1994), 478 of 6,737
    (FY1995), 430 of 7,781 (FY1997). The check that an EB-4 block's lines add up to its
    total (CHECK 1) is not run on PDFs.
  - Second reading. On 2026-12-14 every spreadsheet year whose printed yearbook the
    archive also holds as a PDF (FY1996, FY1998-2011, FY2013-2023) was compared with that
    PDF by hand: the juvenile lines and the EB-4 total are the same in all of them. The
    archive has no PDF of the 2024 edition. This tool does not repeat that comparison.

Checks run before anything is written:
  CHECK 1  inside each table: the title names the fiscal year; the juvenile lines sit
           inside the fourth-preference block and nowhere else; every row used adds up
           across its columns; the heading "Total, juvenile court dependents", where
           printed, equals SL1 + SL6; and (spreadsheets) the block's lines, one per class
           code, add up to the printed EB-4 total, or fall short of it by at least one per
           withheld line. That last part shows the juveniles are inside eb4_total.
  CHECK 2  sij_green_cards <= eb4_total in every year; no fiscal year twice.
  CHECK 3  eb4_total against the EB-4 row of green_cards_by_class_long.csv: equal when
           both come from the same edition (a failure otherwise); every other
           difference is printed, not failed, because later editions revised the figures.
"""
from __future__ import annotations

import csv
import re
import sys
from pathlib import Path

import pdfplumber

sys.path.insert(0, str(Path(__file__).resolve().parent))
from extract_lpr_classes_history import (DETAILED, EB, OUT, RAW, ROOT, ROUNDED_FROM, WITHHELD,  # noqa: E402
                                         cell, source_name, squash, table_rows)

# Fiscal year -> (file, zip member) holding that year's detailed table. DETAILED
# is the other tool's list of Table 7 spreadsheets, FY2005 on; these are the
# editions it does not read.
OLDER = {
    2012: ("2012/Yearbook_Immigration_Statistics_2012.pdf", None),
    2004: ("2004/LPR2004_2.zip", "Table 5D.XLS"),
    2003: ("2003/LPR2003.zip", "table05D.xls"),
    2002: ("2002/LPR2002.zip", "table5.xls"),
    2001: ("2001/LPR2001.zip", "Table5.xls"),
    2000: ("2000/LPR2000.zip", "Table5.xls"),
    1999: ("1996-1999/ois_1999yb_4_0.zip", "Table_5.xls"),
    1998: ("1996-1999/ois_1998yb_0.zip", "Table_5.xls"),
    1997: ("1996-1999/Yearbook_Immigration_Statistics_1997.pdf", None),
    1996: ("1996-1999/statyearbk96_0.zip", "table5.xls"),
    1995: ("1995/INS_Yearbook_1995.pdf", None),
    1994: ("1994/INS_Yearbook_1994.pdf", None),
}
SOURCES = {**DETAILED, **OLDER}
SCANNED = (1994, 1995)          # PDFs that are page images with a machine-read (OCR) text layer
NOT_HELD = {1992: "the archive's first yearbook is the 1994 edition",
            1993: "the archive's first yearbook is the 1994 edition"}

# The figure columns the table has had.
TOTAL_ADJ_NEW = "total, adjustments, new arrivals"
BY_PRINCIPAL = "all immigrants, new arrivals, adjustments; each total, principals, derivatives"
BY_REGION = "total, then regions of birth"

SIJ_CODE = re.compile(r"\(\s*(SL[16])\s*\)$")           # the two juvenile classes of admission
ANY_CODE = re.compile(r"\(\s*([A-Z][A-Z0-9]\d)\s*\)$")  # every detail line ends in its class code, "( SD1)" in FY2002
SIJ_HEADING = re.compile(r"Total, juvenile court dependents$")
IRAQI_AFGHAN = re.compile(r"\(\s*S[IQ]\d\s*\)$")        # lines later editions count outside EB-4


def shape(fy):
    """How the edition for this fiscal year prints the table."""
    if fy >= 2005:
        return {"table": "Table 7", "sheets": {"table7", "table7d"},
                "title": ["Table 7", "BY TYPE AND DETAILED CLASS OF ADMISSION", f"FISCAL YEAR {fy}"],
                "headings": (r"Employment-based preferences$", r"Fourth: ", r"Fifth: "),
                "columns": TOTAL_ADJ_NEW}
    if fy >= 2002:
        return {"table": "Table 5", "sheets": {"table5"},
                "title": ["TABLE 5", "IMMIGRANTS ADMITTED BY TYPE AND CLASS OF ADMISSION", f"FISCAL YEAR {fy}"],
                "headings": (r"Total, employment preferences$", r"Total, 4th preference$", r"Total, 5th preference$"),
                "columns": TOTAL_ADJ_NEW}
    old = (r"Total, employment-based preferences$", r"Total, employment 4th preference, special immigrants$",
           r"Total, employment 5th pref")              # "prefererce" in the FY1995 scan
    if fy >= 1999:
        return {"table": "Table 5", "sheets": {"table5"},
                "title": ["TABLE 5", "IMMIGRANTS ADMITTED BY TYPE AND CLASS OF ADMISSION", f"FISCAL YEAR {fy}"],
                "headings": old, "columns": BY_PRINCIPAL}
    return {"table": "Table 5", "sheets": {"table5", "sheet1"},
            "title": ["TABLE 5", "IMMIGRANTS ADMITTED BY REGION OF BIRTH AND TYPE AND CLASS OF ADMISSION",
                      f"FISCAL YEAR {fy}"],
            "headings": old, "columns": BY_REGION}


# --------------------------------------------------------------------------
# Reading a table into [(row label, [figures])], top to bottom
# --------------------------------------------------------------------------

def sheet_lines(rows, where):
    """Rows of a spreadsheet table from "Total, all immigrants" down: the label and the figures after it."""
    lines, started = [], False
    for r in rows:
        cells = [v for v in r if v is not None and squash(v) != ""]
        if not cells or not isinstance(cells[0], str):
            continue
        label = squash(cells[0])
        started = started or re.match(r"Total, all immigrants", label, re.I) is not None
        if started and len(cells) > 1:
            lines.append((label, [cell(v) for v in cells[1:]]))
    if not started:
        raise SystemExit(f"FAIL: {where}: no 'Total, all immigrants' row")
    return lines


FIGURE = r"(?:\d[\d,]*|-|D|X)"


def page_lines(text):
    """Lines of a printed page that end in figures: 'label ........ 1,234 56 -'."""
    lines = []
    for raw in text.splitlines():
        line = re.sub(r"\(cid:\d+\)", " ", raw)                 # a tab the PDF text layer could not name
        line = re.sub(r"\.(\s?\.)+", " ", line)                 # the dot leaders, "....." or ". . . ."
        m = re.match(rf"(.+?)((?:\s+{FIGURE})+)\s*$", line)
        if m:
            lines.append((squash(m.group(1)), [cell(v) for v in m.group(2).split()]))
    return lines


def printed_lines(local_path, title):
    """The same, from the pages of a yearbook PDF whose heading carries the table's title."""
    lines, found = [], False
    with pdfplumber.open(RAW / local_path) as pdf:
        for page in pdf.pages[15:60]:
            text = page.extract_text() or ""
            head = squash(text[:500]).upper()
            if all(words.upper() in head for words in title):
                found = True
                lines += page_lines(text)
            elif found:
                break
    if not found:
        raise SystemExit(f"FAIL: {local_path}: no page titled {' / '.join(title)}")
    return lines


# --------------------------------------------------------------------------
# One fiscal year
# --------------------------------------------------------------------------

def gap(values, columns):
    """A row's Total minus the parts printed beside it; None if a cell is withheld."""
    if WITHHELD in values:
        return None
    v = [0 if x is None else x for x in values]                 # "X Not applicable" adds nothing
    if columns == TOTAL_ADJ_NEW:
        return v[0] - v[1] - v[2]
    if columns == BY_PRINCIPAL:                                 # new arrivals + adjustments, and principals + derivatives
        return (v[0] - v[3] - v[6]) or (v[0] - v[1] - v[2])
    return v[0] - sum(v[1:])


def read_year(fy, local_path, member):
    """One row for the CSV (None if a juvenile cell is withheld), plus what the run prints about it."""
    where = source_name(local_path, member)
    s = shape(fy)
    printed = local_path.lower().endswith(".pdf")
    rounded = fy >= ROUNDED_FROM
    if printed:
        lines = printed_lines(local_path, s["title"])
    else:
        lines = sheet_lines(table_rows(local_path, member, s["sheets"], s["title"]), where)

    # The fourth-preference block: from its heading to the fifth preference's.
    employment, fourth, fifth = s["headings"]
    at = [i for i, (label, _) in enumerate(lines) if re.match(employment, label)]
    if len(at) != 1:
        raise SystemExit(f"FAIL: {where}: {len(at)} rows match the employment heading {employment!r}")
    start = [i for i, (label, _) in enumerate(lines) if i > at[0] and re.match(fourth, label)]
    if len(start) != 1:
        raise SystemExit(f"FAIL: {where}: {len(start)} rows match the EB-4 heading {fourth!r}")
    end = [i for i, (label, _) in enumerate(lines) if i > start[0] and re.match(fifth, label)]
    if not end:
        raise SystemExit(f"FAIL: {where}: no EB-5 heading {fifth!r} after the EB-4 heading")
    eb4_label, eb4 = lines[start[0]]
    block = lines[start[0] + 1:end[0]]

    width = {TOTAL_ADJ_NEW: (3,), BY_PRINCIPAL: (9,), BY_REGION: (7, 8)}[s["columns"]]
    allowed = 15 if rounded else 0                              # three cells, each rounded to 10

    def must_add_up(label, values):
        if len(values) != len(eb4) or len(values) not in width:
            raise SystemExit(f"FAIL: {where}: {label!r} has {len(values)} figures, expected {width}")
        g = gap(values, s["columns"])
        if g is None or abs(g) > allowed:
            raise SystemExit(f"FAIL: {where}: {label!r} does not add up across its columns: {values}")

    must_add_up(eb4_label, eb4)

    # The juvenile lines: inside the block, and nowhere else in the table.
    outside = [label for i, (label, _) in enumerate(lines)
               if not start[0] < i < end[0] and (SIJ_CODE.search(label) or "juvenile" in label.lower())]
    if outside:
        raise SystemExit(f"FAIL: {where}: juvenile line outside the EB-4 block: {outside}")
    coded = [(SIJ_CODE.search(label).group(1), label, values) for label, values in block if SIJ_CODE.search(label)]
    headings = [(label, values) for label, values in block if SIJ_HEADING.match(label)]
    unknown = [label for label, _ in block if "juvenile" in label.lower()
               and not SIJ_CODE.search(label) and not SIJ_HEADING.match(label)]
    codes = [code for code, _, _ in coded]
    if unknown or len(set(codes)) != len(codes) or "SL6" not in codes or len(headings) > 1:
        raise SystemExit(f"FAIL: {where}: juvenile lines not as expected: codes {codes}, headings "
                         f"{[h[0] for h in headings]}, other {unknown}")
    if s["columns"] != TOTAL_ADJ_NEW and not headings:
        raise SystemExit(f"FAIL: {where}: no 'Total, juvenile court dependents' heading")
    if any(values[0] == WITHHELD for _, _, values in coded):
        return None, f"FY{fy}: a juvenile cell is withheld in {where}; year left out"
    for code, label, values in coded:
        must_add_up(label, values)
        if s["columns"] == TOTAL_ADJ_NEW and (values[2] if code == "SL6" else values[1]) not in (0, None):
            raise SystemExit(f"FAIL: {where}: {label!r} has people in the wrong column: {values}")
        if s["columns"] == BY_PRINCIPAL and values[2] not in (0, None):
            raise SystemExit(f"FAIL: {where}: {label!r} has derivatives, which this tool does not expect: {values}")
    sij = sum(values[0] for _, _, values in coded)

    notes = []
    parts = {code: values[0] for code, _, values in coded}
    if "SL1" in parts:
        notes.append(f"SL1 new arrivals {parts['SL1']:,} + SL6 adjustments {parts['SL6']:,}")
    else:
        notes.append("SL6 adjustments only; no SL1 line printed")
    if headings:                                                # FY1994-2001: a heading over the coded lines
        h_label, h = headings[0]
        summed = [sum(0 if values[k] in (None, WITHHELD) else values[k] for _, _, values in coded)
                  for k in range(len(eb4))]
        shown = [0 if x is None else x for x in h]
        if len(h) == len(eb4):
            if shown != summed:
                raise SystemExit(f"FAIL: {where}: {h_label!r} {h} is not the sum of its lines {summed}")
        elif printed and 0 < len(h) < len(eb4) and shown == summed[-len(h):]:
            notes.append(f"the heading line's own Total is unreadable in the PDF text (its {len(h)} region "
                         f"figures are there and equal the SL6 line's)")
        else:
            raise SystemExit(f"FAIL: {where}: cannot read {h_label!r}: {h}")
        label_printed = h_label
    else:
        label_printed = "; ".join(label for _, label, _ in coded)

    # Spreadsheets only: the block's detail lines against the printed EB-4 total.
    detail = None
    if not printed:
        by_code = {}                # a class code is counted once, at the last line that carries it: the
        for label, values in block:     # FY2000 table also prints codes on three sub-headings above their lines
            if ANY_CODE.search(label):
                by_code[ANY_CODE.search(label).group(1)] = values[0]
        leaf = list(by_code.values())
        withheld = sum(1 for v in leaf if v == WITHHELD)
        rest = eb4[0] - sum(v for v in leaf if isinstance(v, int))
        slack = 5 * (len(leaf) + 1) if rounded else 0
        if (withheld == 0 and abs(rest) > slack) or (withheld and rest < withheld - slack):
            raise SystemExit(f"FAIL: {where}: EB-4 lines add to {eb4[0] - rest:,}, printed total {eb4[0]:,}, "
                             f"{withheld} withheld")
        detail = (len(leaf), withheld, rest)

    if any(IRAQI_AFGHAN.search(label) for label, _ in block):
        notes.append("the printed Fourth total includes Iraqi and Afghan special-immigrant lines "
                     "(codes SI, SQ) that later editions count outside EB-4")
    if rounded:
        notes.append("DHS rounded every cell to the nearest 10")
    if fy in SCANNED:
        notes.append("read from the OCR text of the scanned yearbook; each row's region columns add to its Total")
    elif printed:
        notes.append("read from the yearbook PDF (no spreadsheet of this table is held)")
    row = {"fiscal_year": fy, "sij_green_cards": sij, "eb4_total": eb4[0], "label_printed": label_printed,
           "table": s["table"], "edition": fy, "source_file": where, "note": "; ".join(notes),
           "_eb4_label": eb4_label, "_detail": detail, "_parts": parts}
    return row, None


# --------------------------------------------------------------------------
# Checks, report, output
# --------------------------------------------------------------------------

def long_file_eb4():
    """{fiscal year: (EB-4 total, edition)} from green_cards_by_class_long.csv."""
    with open(OUT / "green_cards_by_class_long.csv", newline="", encoding="utf-8") as f:
        return {int(r["fiscal_year"]): (int(r["total"]), int(r["edition"]))
                for r in csv.DictReader(f) if r["class"] == EB[3]}


def main():
    failures, rows, left_out = [], [], [f"FY{fy}: {why}" for fy, why in sorted(NOT_HELD.items())]
    if set(DETAILED) & set(OLDER):
        raise SystemExit(f"FAIL: fiscal years listed twice: {sorted(set(DETAILED) & set(OLDER))}")
    for fy in sorted(SOURCES):
        row, problem = read_year(fy, *SOURCES[fy])
        if row is None:
            left_out.append(problem)
        else:
            rows.append(row)

    print("SPECIAL IMMIGRANT JUVENILE GREEN CARDS (SL1 + SL6) AND THE EB-4 TOTAL OF THE SAME TABLE")
    print(f"  {'FY':>4} {'SIJ':>7} {'EB-4':>7} {'share':>6}  {'SL1':>5} {'SL6':>7}  source")
    for r in rows:
        p = r["_parts"]
        print(f"  {r['fiscal_year']:>4} {r['sij_green_cards']:>7,} {r['eb4_total']:>7,} "
              f"{100 * r['sij_green_cards'] / r['eb4_total']:>5.1f}%  "
              f"{p['SL1'] if 'SL1' in p else '':>5} {p['SL6']:>7,}  {r['table']}, {r['source_file']}")

    print("\nCHECK 1  inside each table (a failure here stops the run before this line)")
    print(f"  {len(rows)} tables read; in each the title names the fiscal year, the juvenile lines sit inside the\n"
          f"  fourth-preference block and nowhere else, and every row used adds up across its columns")
    sheets = [r for r in rows if r["_detail"]]
    exact = [r for r in sheets if r["_detail"][1] == 0]
    short = [r for r in sheets if r["_detail"][1]]
    print(f"  EB-4 block lines against the printed EB-4 total, {len(sheets)} spreadsheets: {len(exact)} add up "
          f"(exactly, or within rounding from FY{ROUNDED_FROM});\n  {len(short)} have withheld lines and fall "
          f"short by (people in withheld lines):")
    gaps = [f"{r['fiscal_year']}: {r['_detail'][2]} in {r['_detail'][1]}" for r in short]
    for i in range(0, len(gaps), 7):
        print("    " + "   ".join(gaps[i:i + 7]))
    print("  not run on the PDFs: " + ", ".join(f"FY{r['fiscal_year']}" for r in rows if not r["_detail"]))
    print("  EB-4 heading as printed: " + "; ".join(sorted({r["_eb4_label"] for r in rows})))

    print("\nCHECK 2  juveniles <= EB-4 total; no fiscal year twice")
    years = [r["fiscal_year"] for r in rows]
    for r in rows:
        if not 0 <= r["sij_green_cards"] <= r["eb4_total"]:
            failures.append(f"FY{r['fiscal_year']}: juveniles {r['sij_green_cards']:,}, EB-4 {r['eb4_total']:,}")
    if len(set(years)) != len(years) or years != sorted(years):
        failures.append(f"fiscal years repeat or are out of order: {years}")
    missing = [fy for fy in range(min(years), max(years) + 1) if fy not in years]
    top = max(rows, key=lambda r: r["sij_green_cards"] / r["eb4_total"])
    print(f"  {len(rows)} fiscal years, FY{min(years)}-{max(years)}; missing in between: "
          f"{', '.join(map(str, missing)) or 'none'}; largest share of EB-4 "
          f"{100 * top['sij_green_cards'] / top['eb4_total']:.1f}% (FY{top['fiscal_year']})")

    print("\nCHECK 3  EB-4 total here (each year's own edition) minus green_cards_by_class_long.csv "
          "(its edition in brackets)")
    long_file = long_file_eb4()
    same, apart, equal = [], [], []
    for r in rows:
        fy = r["fiscal_year"]
        if fy not in long_file:
            failures.append(f"FY{fy}: no EB-4 row in green_cards_by_class_long.csv")
            continue
        total, edition = long_file[fy]
        diff = r["eb4_total"] - total
        if edition == r["edition"]:
            same.append(fy)
            if diff:
                failures.append(f"FY{fy}: EB-4 {r['eb4_total']:,} here, {total:,} in the long file, same edition")
        elif diff == 0:
            equal.append(fy)
        else:
            rounding = " rounding" if max(edition, r["edition"]) >= ROUNDED_FROM and abs(diff) <= 5 else ""
            apart.append(f"{fy}: {diff:+,} [{edition}]{rounding}")
    print(f"  same edition, must be equal: {', '.join(f'FY{fy}' for fy in same) or 'none'}")
    print(f"  another edition, equal anyway: {', '.join(map(str, equal)) or 'none'}")
    print("  another edition, different (reported, not a failure):")
    for i in range(0, len(apart), 5):
        print("    " + "   ".join(apart[i:i + 5]))

    print("\nLEFT OUT")
    for line in left_out:
        print("  " + line)

    if failures:
        print(f"\nFAILED: {len(failures)} problem(s); nothing written")
        for f in failures:
            print("  " + f)
        return 1
    print("\nall checks passed")
    path = OUT / "green_cards_special_immigrant_juveniles.csv"
    columns = ["fiscal_year", "sij_green_cards", "eb4_total", "label_printed", "table", "edition",
               "source_file", "note"]
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=columns, lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {path.relative_to(ROOT).as_posix()}: {len(rows)} rows")
    return 0


if __name__ == "__main__":
    sys.exit(main())
