"""U visas (Form I-918) and T visas (Form I-914): petitions received, approved, denied
and pending, by fiscal year and quarter.

One-time reader (rerun when a newer quarterly report is added to the archive). It
reads USCIS's quarterly "by Fiscal Year, Quarter, and Case Status" reports exactly as
published, from data/raw/uscis, and writes three files to data/history. Nothing is
downloaded and nothing under data/raw is changed.

Run:  python tools/extract_u_t_visas.py        (one to two minutes)
The files are written only if every check passes; otherwise the exit code is 1.


What is counted

A U visa is for a victim of a serious crime who helped the police or a prosecutor;
a T visa is for a victim of human trafficking. Both are temporary statuses whose
holders can ask for a green card later. The victim files the form (the "principal") and
can ask for close family members (I-918 Supplement A; I-914 Supplement A). USCIS
prints three blocks in every report: the victims, their family members, and the two
together.

    uscis_u_visa_petitions.csv, uscis_t_visa_petitions.csv
    fiscal_year, period_type, quarter, period_end, applicant_type, received, approved,
    denied, pending, marks, edition, source_file, editions_printing, note

    period_type      year, quarter, or year_to_date (the newest report's running total
                     for a fiscal year that is not over; quarter = last quarter in it).
    period_end       last day of the period; pending is the count on that day.
    applicant_type   principal (the victim), family, total (as printed, not summed here).
    received ...     as printed. Empty where the report prints no number.
    marks            why a cell is empty or special, as "pending=D": D = withheld by USCIS
                     ("disclosure standards not met"), H = withheld so that D cannot be
                     worked out, - = a dash (see below). Never turned into 0.
    edition          the quarterly report the row was read from (its fiscal year and
                     quarter). Yearly rows come from the newest report; quarterly rows
                     from the last report of their own fiscal year, because a report
                     prints quarters only for the fiscal year it is in.
    editions_printing, note
                     how many reports in the archive print the same period, and, where
                     they do not all agree, the lowest and highest figure printed.

    uscis_u_visa_bona_fide.csv
    fiscal_year, period_type, quarter, period_end, applicant_type, bfd_granted,
    bfd_ineligible, edition, source_file, note
                     "Bona fide determinations", which USCIS began in 2021: a first look
                     at a pending U petition that gives the petitioner a work permit and
                     deferred action while waiting for a visa under the cap. Yearly rows
                     from the newest report, quarters from each year's last report.


The yearly limits, and where the archive states them

  U  10,000 a year, victims only. data/raw/uscis/data/i918u_visastatistics_fy2026_q3_v1.xlsx,
     note 6: "Congress set a cap of 10,000 visas per year. Principal petitioners only are
     counted against the cap; derivatives are not counted toward the annual cap of 10,000
     visas." The same note says system errors leave "slight overages" in some years, which
     is why approvals read 10,003 or 10,077 and not 10,000. Also data/raw/uscis_reports/
     document/data/fy24_immigration_applications_made_by_victims_of_abuse.pdf, page 10: "By
     statute, no more than 10,000 principal U visas may be granted in any fiscal year. USCIS
     has reached this statutory cap every year since fiscal year 2010."
  T  5,000 a year, victims only. No quarterly I-914 report states it. data/raw/uscis_reports/
     document/fact-sheets/Characteristics_of_T_Nonimmigrant_Status_TVisa_Applicants_FactSheet_
     FY08_FY22.pdf, page 1: "By statute, no more than 5,000 principal T visas may be granted in
     any fiscal year. Derivative family members are not subject to the annual cap. The T visa
     cap has not been reached since the creation of the T nonimmigrant status program."
CHECK 8 reads those three files again and fails if the wording is gone.


The checks (all printed; the files are written only if none fails)

   1  every report has yearly rows from the first year and one row per quarter to date
   2  second reading: 62 reports are held as a spreadsheet and as a PDF; both are read and
      every cell compared (two of the T PDFs, FY2023 Q2 and Q3, have a text layer the
      reader cannot place in columns and are skipped)
   3  inside each report, quarters add up to the report's own total row and victims +
      family = total. Exceptions are listed; none is in a row that is kept
   4  four quarters against the yearly row (measured: they come from different reports)
   5  how far yearly figures and quarters moved between first and last printing (measured)
   6  pending against last pending + received - approved - denied (measured)
   7  no gap in years or quarters, no negative, victims + family = total in every kept
      row, approvals against the yearly limit (U never more than 2% over, T never over)
   8  the wording of each limit is in the archived file
   9  bona fide determinations: parts add to totals, quarters to the year
  10  the totals for FY2025, FY2026 Q3 and FY2026 to date equal the I-914 and I-918 lines
      of USCIS's separate all-forms quarterly reports (data/quarterly_all_forms_fy2025_q4_v1.xlsx,
      data/quarterly_all_forms_fy2026_q3_v1.xlsx)


Which report each figure comes from

  Yearly rows    the newest report (FY2026 Q3: U FY2009-2025, T FY2008-2025).
  T FY2002-2007  the combined I-914 / I-918 report for FY2013 Q3, the newest that prints
                 those years. It has receipts, approvals and denials but no pending count.
  Quarterly rows FY2013 Q1 on, each fiscal year from its last report. FY2019 Q3 to FY2021 Q3
                 are held only as PDF, so FY2019 and FY2020 quarters are read from the page
                 (each piece of text is put under the nearest column heading, because the
                 PDF's text layer splits some numbers: "5 6" for 56, "1 ,059" for 1,059).
  Not read       the monthly reports of 2012 (FY2011 and FY2012 receipts, approvals and
                 denials by month, no pending), the FY2012 Q4 and FY2013 Q1 summaries, and two
                 one-off PDFs (I-918 receipts FY2014-2016, approval and denial ratios FY2016-
                 2020). The T report for FY2015 Q3 is not in the archive.


Caveats

  - USCIS restates old years. The U series from FY2009 changed in the FY2019 Q1 report
    (FY2012 victims received: 24,768 before, 21,141 since), and the T series from FY2008
    in the FY2019 Q2 report. CHECK 5 gives the size; `note` carries the range per row.
  - Yearly rows are the newest restatement; quarterly rows are as printed at the end of
    their own year. So four quarters need not add up to the yearly row (CHECK 4 measures
    it); they do add up to the total printed in their own report (CHECK 3).
  - Pending is a count on the last day, not last period's pending plus receipts minus
    decisions. USCIS says so in the reports: closures and transfers are not shown, and the
    count "cannot be calculated using data from previous reporting periods". CHECK 6
    measures the gap.
  - "Denied" is footnoted "denied, terminated, or withdrawn" in reports through FY2021 Q4
    and "denied" from FY2022 Q1. Quarterly rows for FY2013-2021 carry the wider wording;
    yearly rows all come from the newest report.
  - T family and total pending for FY2008-2011 are withheld (D, H) in reports from FY2019 Q2
    on. Earlier reports printed numbers. They are not copied: `note` says only that a
    figure was once printed, and the same goes for every cell a later report withholds.
  - T FY2002-2007 are on the basis USCIS used until FY2019 Q1. On that basis FY2008 read
    408 received, 243 approved, 78 denied for victims (now 389, 247, 56) and 118, 228, 40
    for family (now 321, 176, 23), so the family series in particular breaks at FY2008.
  - The newest quarter is incomplete when first printed. Receipts are counted when they
    are entered in the case system, and the next report raises them: U petitions from
    victims in FY2026 Q1 were 4,860 in the FY2026 Q1 report, 7,838 in Q2 and 10,658 in Q3;
    FY2025 Q3 was first printed as 68 and then as 11,403. Expect the last quarter in the
    file to rise. A fourth quarter is never reprinted, and the yearly rows for FY2023 to
    FY2025 still equal the four quarters printed at year end, so FY2025 Q4 (4,323 U
    petitions from victims, against 11,400 to 12,000 in the three quarters before) and the
    FY2025 total are probably too low. Nothing is adjusted. Pending counts move far less.
  - U pending for 31 March 2026 is printed in round hundreds (277,400 victims, 183,800
    family, 461,200 together), unlike every other period; the all-forms report for that
    quarter prints the same 461,200. Kept as printed.
  - A dash is kept as a mark and the number left empty. The reports' key says a dash
    "represents zero", but the FY2020 Q4 T report prints a dash where every other report
    prints 1,264, and the FY2014 reports print dashes for quarters that had not happened.
    A quarter that is all dashes or blank is not a row.
  - U family figures for FY2009-2012 come from a different system and are, USCIS says,
    incomplete before 2013.
  - Approvals are first decisions; a case can be reopened or revoked later.
  - These are petitions, not people admitted, and not green cards.
"""
from __future__ import annotations

import csv
import io
import re
import statistics
import sys
from pathlib import Path

import openpyxl
import pdfplumber

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "uscis"
REPORTS = ROOT / "data" / "raw" / "uscis_reports"
OUT = ROOT / "data" / "history"

MEASURES = ["received", "approved", "denied", "pending"]
TYPES = ["principal", "family", "total"]
FIRST_YEAR = {"U": 2009, "T": 2008}
VICTIMS = {"U": "Victims of Criminal Activities", "T": "Victims of Trafficking"}
FORM = {"U": "I-918", "T": "I-914"}
CAP = {"U": 10_000, "T": 5_000}
NEWEST = (2026, 3)


# --------------------------------------------------------------------------
# The reports. (fiscal year, quarter, spreadsheet or None, PDF or None), paths under
# data/raw/uscis. Where both exist the spreadsheet is read and the PDF is the second
# reading (CHECK 2).
# --------------------------------------------------------------------------

def _series(form):
    f = {"U": "I918u", "T": "I914t"}[form]
    low = f.lower()
    eds = []
    if form == "U":
        eds.append((2013, 4, "data/I-918UQtr4-2013.csv", "data/I-918_U-FY13Q4.pdf"))
    else:
        eds.append((2013, 4, "data/I-914TQtr4-2013.csv", "data/I-914_TQtr4-2013.pdf"))
    for q, stem in ((1, "fy2014qtr1"), (2, "fy2014qtr2"), (3, "fy2014_qtr3"), (4, "fy2014_qtr4")):
        eds.append((2014, q, f"data/{f}_visastatistics_{stem}.csv", f"data/{f}_visastatistics_{stem}.pdf"))
    for fy in (2015, 2016, 2017, 2018):
        for q in (1, 2, 3, 4):
            stem = f"data/{f}_visastatistics_fy{fy}_qtr{q}"
            eds.append((fy, q, stem + ".csv", stem + ".pdf"))
    for q in (1, 2):
        stem = f"data/{f}_visastatistics_fy2019_qtr{q}"
        eds.append((2019, q, stem + ".csv", stem + ".pdf"))
    for fy, q, folder in ((2019, 3, "data"), (2019, 4, "data"), (2020, 1, "data"), (2020, 2, "data"),
                          (2020, 3, "reports"), (2020, 4, "reports"), (2021, 1, "reports"),
                          (2021, 2, "reports"), (2021, 3, "data")):
        eds.append((fy, q, None, f"{folder}/{f}_visastatistics_fy{fy}_qtr{q}.pdf"))
    eds.append((2021, 4, f"reports/{f}_visastatistics_fy2021_qtr4.csv", f"data/{f}_visastatistics_fy2021_qtr4.pdf"))
    if form == "U":
        eds += [
            (2022, 1, "reports/I918_FY22_Q1.csv", "reports/I918u_visastatistics_fy2022_qtr1.pdf"),
            (2022, 2, "data/I918u_visastatistics_fy2022_qtr2.csv", "data/I918u_visastatistics_fy2022_qtr2.pdf"),
            (2022, 3, "data/I918_FY22_Q3.csv", "data/I918u_visastatistics_fy2022_qtr3.pdf"),
            (2022, 4, "data/I918_FY22_Q4.csv", "data/i918u_visastatistics_fy2022_q4.pdf"),
            (2023, 1, "data/I918_FY23_Q1.csv", "data/I918_FY23_Q1.pdf"),
            (2023, 2, "data/I918_FY23_Q2.csv", "data/I918u_visastatistics_fy2023_qtr2.pdf"),
            (2023, 3, "data/i918u_visastatistics_fy2023_qtr3.csv", "data/i918u_visastatistics_fy2023_qtr3.pdf"),
            (2023, 4, "data/i918_fy23_q4.csv", "data/i918u_visastatistics_fy2023_q4.pdf"),
        ]
    else:
        eds += [
            (2022, 1, "reports/I914t_visastatistics_fy2022_qtr1.csv", "reports/I914t_visastatistics_fy2022_qtr1.pdf"),
            (2022, 2, "data/I914t_visastatistics_fy2022_qtr2.csv", "data/I914t_visastatistics_fy2022_qtr2.pdf"),
            (2022, 3, "data/I914t_visastatistics_fy2022_qtr3.csv", "data/I914t_visastatistics_fy2022_qtr3.pdf"),
            (2022, 4, "data/I914t_visastatistics_fy2022_qtr4.csv", "data/I914t_visastatistics_fy2022_qtr4.pdf"),
            (2023, 1, "data/I914t_visastatistics_fy2023_qtr1.csv", "data/I914t_visastatistics_fy2023_qtr1.pdf"),
            (2023, 2, "data/I914t_visastatistics_fy2023_qtr2.csv", "data/I914t_visastatistics_fy2023_qtr2.pdf"),
            (2023, 3, "data/i914t_visastatistics_fy2023_qtr3.csv", "data/i914t_visastatistics_fy2023_qtr3.pdf"),
            (2023, 4, "reports/i914t_visastatistics_fy2023_q4.csv", "data/i914t_visastatistics_fy2023_q4.pdf"),
        ]
    for fy, q, folder, tail in ((2024, 1, "data", ""), (2024, 2, "reports", ""), (2024, 3, "data", ""),
                                (2024, 4, "data", ""), (2025, 1, "data", ""), (2025, 2, "data", ""),
                                (2025, 3, "data", ""), (2025, 4, "data", "_v1"), (2026, 1, "reports", "_v1"),
                                (2026, 2, "data", "_v1"), (2026, 3, "data", "_v1")):
        eds.append((fy, q, f"{folder}/{low}_visastatistics_fy{fy}_q{q}{tail}.xlsx", None))
    return eds


EDITIONS = {"U": _series("U"), "T": _series("T")}

# Exceptions to the naming pattern above, as the files are named in the archive.
RENAMED = {
    "data/I914t_visastatistics_fy2018_qtr1.csv": "data/I914t_visastatistics_fy2018_qt1.csv",
    "data/I918u_visastatistics_fy2021_qtr3.pdf": "data/I918u_visastatistics_fy2021_3.pdf",
}
MISSING_EDITIONS = {("T", 2015, 3)}                 # not in the archive
NO_SPREADSHEET = {("T", 2017, 2)}                   # PDF only

# The combined I-914 / I-918 reports of FY2013, which print T visas back to FY2002.
COMBINED = [((2013, 3), "data/I914t-I918u_visastatistics_fy2013_qtr3.csv"),
            ((2013, 2), "data/I914t-I918u_visastatistics_fy2013_qtr2.csv")]

# Bona fide determination tables: csv files to FY2023, then the second sheet of the I-918 workbook.
BFD_CSV = {
    (2022, 1): "reports/I918_Bona_Fide_Determination_FY22_Q1.csv",
    (2022, 2): "data/I918u_visastatistics_BFD_fy2022_qtr2.csv",
    (2022, 3): "data/I918_Bona_Fide_Determination_FY22_Q3.csv",
    (2022, 4): "data/I918_Bona_Fide_Determination_FY22_Q4.csv",
    (2023, 1): "data/I918_Bona_Fide_Determination_FY23_Q1.csv",
    (2023, 2): "data/I918_Bona_Fide_Determination_FY23_Q2.csv",
    (2023, 3): "data/i918_bona_fide_determination_fy23_q3.csv",
    (2023, 4): "data/i918_bona_fide_determination_fy23_q4.csv",
}

# USCIS's quarterly report on all forms prints the I-914 and I-918 lines (victims and family
# together). (report, period it covers) -> used in CHECK 10.
ALL_FORMS = [((2026, 3), "data/quarterly_all_forms_fy2026_q3_v1.xlsx"),
             ((2025, 4), "data/quarterly_all_forms_fy2025_q4_v1.xlsx")]

CAP_WORDING = [
    ("U", RAW / "data/i918u_visastatistics_fy2026_q3_v1.xlsx",
     "Congress set a cap of 10,000 visas per year. Principal petitioners only are counted against the cap"),
    ("U", REPORTS / "document/data/fy24_immigration_applications_made_by_victims_of_abuse.pdf",
     "no more than 10,000 principal U visas may be granted in any fiscal year"),
    ("T", REPORTS / "document/fact-sheets/Characteristics_of_T_Nonimmigrant_Status_TVisa_Applicants_FactSheet_FY08_FY22.pdf",
     "no more than 5,000 principal T visas may be granted in any fiscal year"),
]

failures = []


def fail(msg):
    failures.append(msg)
    print("  FAIL:", msg)


def squash(v):
    return re.sub(r"\s+", " ", "" if v is None else str(v)).strip()


def fmt(n):
    return f"{n:,}"


def ed_name(ed):
    return f"FY{ed[0]} Q{ed[1]}"


# --------------------------------------------------------------------------
# Cells
# --------------------------------------------------------------------------

def cell(v, where):
    """(number or None, mark). Marks: D, H (withheld), - (dash); '' for a number or a blank."""
    if v is None:
        return None, ""
    if isinstance(v, (int, float)):
        if v != int(v) or v < 0:
            raise SystemExit(f"FAIL: {where}: not a count: {v!r}")
        return int(v), ""
    s = str(v).strip()
    if s == "":
        return None, ""
    if s in ("D", "H"):
        return None, s
    if s in ("-", "\u2010", "\u2013", "\u2014"):
        return None, "-"
    t = s.replace(",", "")
    if re.fullmatch(r"\d+(\.0+)?", t):
        return int(float(t)), ""
    raise SystemExit(f"FAIL: {where}: unreadable cell {v!r}")


# --------------------------------------------------------------------------
# Reading a report into {"annual": {fy: cells}, "quarter": {(fy, q): cells}, "total": {fy: cells}}
# where cells is a list of (number, mark), one per printed column.
# --------------------------------------------------------------------------

def csv_rows(path):
    raw = path.read_bytes()
    for enc in ("utf-8-sig", "cp1252"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    return list(csv.reader(io.StringIO(text, newline="")))


def xlsx_sheets(path):
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    return [(ws.title, [list(r) for r in ws.iter_rows(values_only=True)]) for ws in wb.worksheets]


def classify(label, state):
    """('annual', fy) / ('quarter', (fy, q)) / ('total', fy) / None, for a row label."""
    m = re.fullmatch(r"((?:19|20)\d\d)(\.0)?", label)
    if m:
        return "annual", int(m.group(1))
    m = re.search(r"Fiscal Year ((?:19|20)\d\d) by Quarter", label, re.I)
    if m:
        state["qfy"] = int(m.group(1))
        return None
    m = re.match(r"Q([1-4])\b", label)
    if m and state.get("qfy"):
        return "quarter", (state["qfy"], int(m.group(1)))
    if state.get("qfy") and re.search(r"\btotal$", label, re.I):
        return "total", state["qfy"]
    return None


def empty(cells):
    return all(n is None and mark in ("", "-") for n, mark in cells)


def parse_grid(rows, key, groups, per_group, where):
    """A table laid out as a label column followed by len(groups) x per_group value columns."""
    n = len(groups) * len(per_group)
    hi = next((i for i, r in enumerate(rows) if sum(key in squash(c) for c in r) >= len(groups)), None)
    if hi is None:
        raise SystemExit(f"FAIL: {where}: no header row with {key!r}")
    hdr = [squash(c) for c in rows[hi]]
    h0 = next(j for j, c in enumerate(hdr) if key in c)
    names = (hdr + [""] * n)[h0:h0 + n]
    for k, name in enumerate(names):
        if per_group[k % len(per_group)].lower() not in name.lower():
            raise SystemExit(f"FAIL: {where}: column {k + 1} is {name!r}, expected {per_group[k % len(per_group)]!r}")
    above = [squash(c) for r in rows[max(0, hi - 3):hi] for c in r]
    for g in groups:
        if not any(g.lower() in c.lower() for c in above):
            raise SystemExit(f"FAIL: {where}: no column group {g!r} above the header")
    grp = next(([squash(c) for c in r] for r in reversed(rows[max(0, hi - 3):hi])
                if any(groups[0].lower() in squash(c).lower() for c in r)), [])
    for gi, g in enumerate(groups):                       # each group name sits over its own columns
        at = next((j for j, c in enumerate(grp) if g.lower() in c.lower()), None)
        lo = h0 + gi * len(per_group)
        if at is None or not lo <= at < lo + len(per_group):
            raise SystemExit(f"FAIL: {where}: group {g!r} is at column {at}, not over columns {lo}-{lo + len(per_group) - 1}")
    out, state = {"annual": {}, "quarter": {}, "total": {}}, {}
    for ri, r in enumerate(rows[hi + 1:], hi + 2):
        r = list(r) + [None] * (h0 + n - len(r))
        label = squash(" ".join(squash(c) for c in r[:h0] if squash(c)))
        kind = classify(label, state)
        if kind is None:
            continue
        cells = [cell(v, f"{where} row {ri}") for v in r[h0:h0 + n]]
        if empty(cells):
            continue
        if kind[1] in out[kind[0]]:
            raise SystemExit(f"FAIL: {where}: {kind} printed twice")
        out[kind[0]][kind[1]] = cells
    return out


def pdf_lines(path, page_no=0):
    """Lines of words on one page, top to bottom; each word a dict with text, x0, x1."""
    with pdfplumber.open(path) as pdf:
        words = pdf.pages[page_no].extract_words(x_tolerance=1.5, y_tolerance=3)
    words.sort(key=lambda w: (w["top"], w["x0"]))
    lines = []
    for w in words:
        if lines and abs(w["top"] - lines[-1][0]["top"]) <= 2.5:
            lines[-1].append(w)
        else:
            lines.append([w])
    return [sorted(line, key=lambda w: w["x0"]) for line in lines]


CELL_WORD = re.compile(r"[\d,]+|[DH]|[-\u2010\u2013\u2014]")
HEADER_WORD = re.compile(r"(Received|Approved|Denied|Pending)\d?(,\d)?")


def parse_pdf(lines, n, where):
    """The same table read from the PDF page. The text layer splits some numbers ("5 6" for
    56, "1 ,059" for 1,059), so each piece of text is put in the column whose header ends
    nearest to it, and the pieces of a cell are joined. Every cell must then end at its
    column's right edge and its pieces must touch, or the page is not read."""
    cand, state = [], {}
    for line in lines:
        text = squash(" ".join(w["text"] for w in line)).replace("\u2010", "-")
        m = re.match(r"((?:19|20)\d\d) (?=[\d,DH-])", text + " ")
        if m and all(CELL_WORD.fullmatch(w["text"]) for w in line[1:]):
            cand.append((("annual", int(m.group(1))), line[1:], line[0]["top"]))
            continue
        if re.search(r"Fiscal Year ((?:19|20)\d\d) by Quarter", text, re.I):
            classify(text, state)
            continue
        first = line[0]["text"]
        if not (re.match(r"Q[1-4]\b", first) or re.search(r"total", first, re.I) or first == "Fiscal"):
            continue
        last_word = max((i for i, w in enumerate(line[:6]) if len(re.findall(r"[A-Za-z]", w["text"])) >= 2), default=None)
        if last_word is None:
            continue
        label = squash(" ".join(w["text"] for w in line[:last_word + 1])).replace("\u2010", "-")
        kind = classify(label, state)
        if kind is not None and all(CELL_WORD.fullmatch(w["text"]) for w in line[last_word + 1:]):
            cand.append((kind, line[last_word + 1:], line[0]["top"]))
    if not cand:
        raise SystemExit(f"FAIL: {where}: no table rows found on the PDF page")
    first_top = min(top for _, _, top in cand)
    heads = sorted((w for line in lines for w in line if HEADER_WORD.fullmatch(w["text"]) and w["top"] < first_top),
                   key=lambda w: w["x0"])
    if len(heads) == n:
        anchors = [w["x1"] for w in heads]
    else:                                                   # headings not readable: use the rows that read cleanly
        clean = [vals for _, vals, _ in cand if len(vals) == n]
        if len(clean) < 3:
            raise SystemExit(f"FAIL: {where}: {len(heads)} column headings on the PDF page and "
                             f"{len(clean)} clean rows; cannot place the columns")
        anchors = [statistics.median(v[k]["x1"] for v in clean) for k in range(n)]
    placed = []
    for kind, vals, _ in cand:
        cols = [[] for _ in range(n)]
        for w in vals:
            cols[min(range(n), key=lambda k: abs(w["x1"] - anchors[k]))].append(w)
        placed.append((kind, cols))
    edges = []
    for k in range(n):
        ends = [c[k][-1]["x1"] for _, c in placed if c[k] and c[k][-1]["text"][-1].isdigit()]
        edges.append(statistics.median(ends) if ends else None)
    out = {"annual": {}, "quarter": {}, "total": {}}
    for kind, cols in placed:
        texts = []
        for k, ws in enumerate(cols):
            if ws and ws[-1]["text"][-1].isdigit() and abs(ws[-1]["x1"] - edges[k]) > 4.5:   # marks are not right-aligned
                raise SystemExit(f"FAIL: {where}: {kind}: column {k + 1} ends at x={ws[-1]['x1']:.0f}, its edge is {edges[k]:.0f}")
            for a, b in zip(ws, ws[1:]):
                if b["x0"] - a["x1"] > 3:
                    raise SystemExit(f"FAIL: {where}: {kind}: column {k + 1} has pieces that do not touch")
            t = "".join(w["text"] for w in ws).replace("\u2010", "-")
            if t and not re.fullmatch(r"\d{1,3}(,\d{3})*|\d+|[DH-]", t):
                raise SystemExit(f"FAIL: {where}: {kind}: column {k + 1} reads {t!r}")
            texts.append(t)
        cells = [cell(t, f"{where} {kind}") for t in texts]
        if empty(cells):
            continue
        if kind[1] in out[kind[0]]:
            raise SystemExit(f"FAIL: {where}: {kind} printed twice")
        out[kind[0]][kind[1]] = cells
    return out


def status_table(form, path, where):
    groups = [VICTIMS[form], "Family Members", "Total"]
    if path.suffix.lower() == ".pdf":
        lines = pdf_lines(path)
        head = squash(" ".join(w["text"] for line in lines[:25] for w in line))
        if FORM[form].replace("-", "") not in re.sub(r"[^A-Za-z0-9]", "", head) or VICTIMS[form].split()[-1] not in head:
            raise SystemExit(f"FAIL: {where}: the page is not the Form {FORM[form]} table")   # heading words wrap, so one word is tested
        return parse_pdf(lines, 12, where)
    if path.suffix.lower() == ".xlsx":
        sheets = [rows for _, rows in xlsx_sheets(path) if any(sum("Received" in squash(c) for c in r) >= 3 for r in rows)]
        if len(sheets) != 1:
            raise SystemExit(f"FAIL: {where}: {len(sheets)} sheets with a Received / Approved / Denied / Pending table")
        rows = sheets[0]
    else:
        rows = csv_rows(path)
    return parse_grid(rows, "Received", groups, ["Received", "Approved", "Denied", "Pending"], where)


def to_types(cells, per_group):
    """[(n, mark)] in printed order -> {type: {measure: (n, mark)}}."""
    k = len(per_group)
    return {t: dict(zip(per_group, cells[i * k:(i + 1) * k])) for i, t in enumerate(TYPES)}


def combined_tables(path):
    """The FY2013 combined report: {form: {fy: {type: {measure: (n, mark)}}}}, full years only."""
    rows, out, form = csv_rows(path), {"T": {}, "U": {}}, None
    for ri, r in enumerate(rows, 1):
        first = squash(r[0]) if r else ""
        if first.startswith("Form I-914 -"):
            form = "T"
        elif first.startswith("Form I-918 -"):
            form = "U"
        elif first == "FISCAL YEAR":
            names = [squash(c) for c in r[1:10]]
            if names != ["Receipts", "Approved", "Denied"] * 3:
                raise SystemExit(f"FAIL: {path.name}: header {names}")
        elif form and re.fullmatch(r"(19|20)\d\d", first):
            cells = [cell(v, f"{path.name} row {ri}") for v in r[1:10]]
            out[form][int(first)] = to_types(cells, ["received", "approved", "denied"])
    return out


# --------------------------------------------------------------------------
# Assembling the files
# --------------------------------------------------------------------------

def period_end(fy, q):
    return {1: f"{fy - 1}-12-31", 2: f"{fy}-03-31", 3: f"{fy}-06-30", 4: f"{fy}-09-30"}[q]


def read_editions(form):
    """{(fy, q): {"file": path read, "pdf": path of the PDF kept for the second reading or None, "table": ...}}"""
    out = {}
    for fy, q, sheet, pdf in EDITIONS[form]:
        if (form, fy, q) in MISSING_EDITIONS:
            continue
        if (form, fy, q) in NO_SPREADSHEET:
            sheet = None
        sheet = RENAMED.get(sheet, sheet) if sheet else None
        pdf = RENAMED.get(pdf, pdf) if pdf else None
        for rel in (sheet, pdf):
            if rel and not (RAW / rel).exists():
                raise SystemExit(f"FAIL: missing {rel}")
        main = sheet or pdf
        table = status_table(form, RAW / main, main)
        if q < 4 and fy in table["annual"]:                 # some reports list the unfinished year among the years
            table["running"] = table["annual"].pop(fy)
        out[fy, q] = {"file": main, "pdf": pdf if sheet else None, "table": table}
    return out


def check_shape(form, eds):
    """CHECK 1: every report has the years and quarters its date implies."""
    n_bad = 0
    for (fy, q), ed in sorted(eds.items()):
        t = ed["table"]
        years = sorted(t["annual"])
        want_end = fy if (q == 4 and fy in t["annual"]) else fy - 1
        problems = []
        if years != list(range(FIRST_YEAR[form], want_end + 1)):
            problems.append(f"yearly rows {years[0] if years else None}-{years[-1] if years else None}")
        qs = sorted(t["quarter"])
        if qs != [(fy, k) for k in range(1, q + 1)]:
            problems.append(f"quarter rows {qs}")
        if problems:
            n_bad += 1
            fail(f"{form} {ed_name((fy, q))} ({ed['file']}): " + "; ".join(problems))
    print(f"  {form}: {len(eds)} reports, {ed_name(min(eds))} to {ed_name(max(eds))}; "
          f"{len(eds) - n_bad} have yearly rows from FY{FIRST_YEAR[form]} and one row per quarter to date")


def second_reading(form, eds):
    """CHECK 2: where a report is held as a spreadsheet and a PDF, both readings agree."""
    n_files = n_cells = 0
    diffs, unread = [], []
    for key, ed in sorted(eds.items()):
        if not ed["pdf"]:
            continue
        try:
            pt = status_table(form, RAW / ed["pdf"], ed["pdf"])
            if key[1] < 4:
                pt["annual"].pop(key[0], None)
        except SystemExit as e:
            unread.append(f"{ed_name(key)}: {e}")
            continue
        n_files += 1
        for block in ("annual", "quarter", "total"):
            for k in sorted(set(ed["table"][block]) | set(pt[block]), key=str):
                a, b = ed["table"][block].get(k), pt[block].get(k)
                if a is None or b is None:
                    diffs.append((key, block, f"{ed_name(key)} {block} {k}: only in the {'spreadsheet' if b is None else 'PDF'}"))
                    continue
                n_cells += len(a)
                for i, (x, y) in enumerate(zip(a, b)):
                    if x != y:
                        diffs.append((key, block, f"{ed_name(key)} {block} {k} {TYPES[i // 4]} {MEASURES[i % 4]}: "
                                      f"spreadsheet {x[0] if x[0] is not None else x[1]!r}, PDF {y[0] if y[0] is not None else y[1]!r}"))
    print(f"  {form}: {n_files} reports held both ways, {n_cells:,} cells compared, {len(diffs)} differ; "
          f"{len(unread)} PDFs not read")
    for d in diffs[:40]:
        print("     ", d[2])
    if len(diffs) > 40:
        print(f"      ... and {len(diffs) - 40} more")
    for u in unread:
        print("      not read:", u[:200])
    return diffs, unread


def within_report(form, eds):
    """CHECK 3: in every report, quarters add up to the printed total, the last quarter's
    pending is the total's pending, and victims + family = total."""
    n_sum = n_parts = 0
    bad_sum, bad_parts = [], []
    for key, ed in sorted(eds.items()):
        t = ed["table"]
        for fy, total in t["total"].items():
            qs = [t["quarter"][k] for k in sorted(t["quarter"]) if k[0] == fy]
            for i in range(12):
                tn = total[i][0]
                if tn is None or any(c[i][0] is None for c in qs):
                    continue
                want = qs[-1][i][0] if MEASURES[i % 4] == "pending" else sum(c[i][0] for c in qs)
                n_sum += 1
                if want != tn:
                    bad_sum.append((key, f"{ed_name(key)} FY{fy} {TYPES[i // 4]} {MEASURES[i % 4]}: quarters give {want:,}, total row {tn:,}"))
        for block in ("annual", "quarter", "total"):
            for k, cells in t[block].items():
                for m in range(4):
                    p, f_, tot = cells[m][0], cells[4 + m][0], cells[8 + m][0]
                    if None in (p, f_, tot):
                        continue
                    n_parts += 1
                    if p + f_ != tot:
                        bad_parts.append((key, block, k, MEASURES[m], p, f_, tot))
    print(f"  {form}: quarters against the report's own total row: {n_sum:,} comparisons, {len(bad_sum)} differ")
    for b in bad_sum[:30]:
        print("     ", b[1])
    print(f"  {form}: victims + family = total: {n_parts:,} comparisons, {len(bad_parts)} differ")
    seen = {}
    for key, block, k, m, p, f_, tot in bad_parts:
        seen.setdefault((block, k, m, p, f_, tot), []).append(key)
    for (block, k, m, p, f_, tot), keys in sorted(seen.items(), key=str)[:40]:
        print(f"      {block} {k} {m}: {p:,} + {f_:,} = {p + f_:,}, printed {tot:,} "
              f"({ed_name(min(keys))}" + (f" to {ed_name(max(keys))}, {len(keys)} reports)" if len(keys) > 1 else ")"))
    return bad_sum, bad_parts


def assemble(form, eds, combined):
    """Rows of the output file, plus what CHECKS 4-7 need."""
    newest = max(eds)
    if newest != NEWEST:
        raise SystemExit(f"FAIL: newest {form} report is {ed_name(newest)}, the tool expects {ed_name(NEWEST)}")
    new = eds[newest]
    rows = []

    def versions_year(fy):
        """[(edition, kind, {type: {measure: (n, mark)}})] for one fiscal year, oldest first."""
        v = []
        for ed, path in sorted(combined):
            if fy in combined[ed, path][form]:
                v.append((ed, "combined report", combined[ed, path][form][fy]))
        for key in sorted(eds):
            t = eds[key]["table"]
            if fy in t["annual"]:
                v.append((key, "yearly row", to_types(t["annual"][fy], MEASURES)))
            elif key == (fy, 4) and fy in t["total"]:
                v.append((key, "total row", to_types(t["total"][fy], MEASURES)))
        return sorted(v, key=lambda x: x[0])

    def describe(kept, versions, measures):
        """The note for one row: where reports disagree, the range they print."""
        parts = []
        for m in measures:
            nums = [(ed, d[m][0]) for ed, d in versions if m in d and d[m][0] is not None]
            marks = sorted({d[m][1] for ed, d in versions if m in d and d[m][0] is None and d[m][1]})
            kn, kmark = kept.get(m, (None, ""))
            vals = sorted({n for _, n in nums})
            if kn is None and kmark in ("D", "H") and vals:      # the figure itself is not copied
                eds_with = sorted(ed for ed, _ in nums)
                parts.append(f"{m} was printed in {ed_name(eds_with[0])}"
                             + (f" to {ed_name(eds_with[-1])}" if len(eds_with) > 1 else "")
                             + f" and has been withheld ({kmark}) since")
            elif kn is None and kmark == "-" and vals:
                parts.append(f"{m} is a number in other reports of the year")
            elif len(vals) > 1:
                parts.append(f"{m} {fmt(vals[0])} to {fmt(vals[-1])}")
            elif kn is not None and marks:
                parts.append(f"{m} printed as {'/'.join(marks)} in some reports")
        return ("reports differ: " + "; ".join(parts)) if parts else ""

    def add(fy, ptype, q, typ, d, ed, src, n_eds, note, measures=MEASURES):
        marks = ";".join(f"{m}={d[m][1]}" for m in measures if d[m][0] is None and d[m][1])
        rows.append({
            "fiscal_year": fy, "period_type": ptype, "quarter": q if q else "",
            "period_end": period_end(fy, q or 4), "applicant_type": typ,
            **{m: (d[m][0] if m in d and d[m][0] is not None else "") for m in MEASURES},
            "marks": marks, "edition": ed_name(ed), "source_file": "data/raw/uscis/" + src,
            "editions_printing": n_eds, "note": note,
        })

    revisions = []                                          # (fy, type, measure, first printed, kept, n editions)

    # Yearly rows: the newest report; for T, FY2002-2007 from the newest combined report.
    newest_combined = max(combined)
    years_old = sorted(y for y in combined[newest_combined][form] if y < FIRST_YEAR[form]) if form == "T" else []
    for fy in years_old:
        vs = versions_year(fy)
        kept = combined[newest_combined][form][fy]
        for typ in TYPES:
            note = describe(kept[typ], [(ed, d[typ]) for ed, _, d in vs], ["received", "approved", "denied"])
            note = "; ".join(x for x in ("from the last report to print this year, on the basis USCIS used before it "
                                         "restated FY2008 on; no pending count is printed", note) if x)
            add(fy, "year", None, typ, {**kept[typ], "pending": (None, "")}, newest_combined[0], newest_combined[1],
                len(vs), note)
    for fy in sorted(new["table"]["annual"]):
        vs = versions_year(fy)
        kept = to_types(new["table"]["annual"][fy], MEASURES)
        for typ in TYPES:
            note = describe(kept[typ], [(ed, d[typ]) for ed, _, d in vs], MEASURES)
            add(fy, "year", None, typ, kept[typ], newest, new["file"], len(vs), note)
            for m in MEASURES:
                first = next(((ed, d[typ][m][0]) for ed, _, d in vs if m in d[typ] and d[typ][m][0] is not None), None)
                if first and kept[typ][m][0] is not None:
                    revisions.append((fy, typ, m, first[1], kept[typ][m][0], first[0]))
    # The running total of the fiscal year the newest report is in.
    fy, q = newest
    if fy in new["table"]["total"]:
        kept = to_types(new["table"]["total"][fy], MEASURES)
        for typ in TYPES:
            add(fy, "year" if q == 4 else "year_to_date", None if q == 4 else q, typ, kept[typ], newest, new["file"], 1,
                "" if q == 4 else f"October {fy - 1} to {['December', 'March', 'June'][q - 1]} {fy if q > 1 else fy - 1}; not a full year")
    # Quarterly rows: each fiscal year from its last report.
    q_source = {}
    for fy in sorted({k[0] for k in eds}):
        last = max(k for k in eds if k[0] == fy)
        q_source[fy] = last
        t = eds[last]["table"]
        for (_, qq) in sorted(k for k in t["quarter"] if k[0] == fy):
            vs = [(key, to_types(eds[key]["table"]["quarter"][fy, qq], MEASURES))
                  for key in sorted(eds) if (fy, qq) in eds[key]["table"]["quarter"]]
            kept = to_types(t["quarter"][fy, qq], MEASURES)
            total = to_types(t["total"][fy], MEASURES) if fy in t["total"] else None
            year_qs = [to_types(t["quarter"][k], MEASURES) for k in sorted(t["quarter"]) if k[0] == fy]
            for typ in TYPES:
                notes = [describe(kept[typ], [(ed, d[typ]) for ed, d in vs], MEASURES)]
                for m in MEASURES:
                    if kept[typ][m][1] != "-":
                        continue
                    text = f"{m}: a dash is printed, which the report's key reads as zero"
                    if m != "pending" and total and total[typ][m][0] is not None and all(
                            d[typ][m][0] is not None or d[typ][m][1] == "-" for d in year_qs):
                        rest = sum(d[typ][m][0] or 0 for d in year_qs)
                        text += (", and the report's total for the year equals the other quarters" if rest == total[typ][m][0]
                                 else f", but the report's total for the year is {fmt(total[typ][m][0] - rest)} more than the other quarters")
                    notes.append(text)
                add(fy, "quarter", qq, typ, kept[typ], last, eds[last]["file"], len(vs), "; ".join(x for x in notes if x))
    late = []                                               # (fy, q, type, measure, first printed, kept)
    for fy, last in q_source.items():
        for (_, qq) in sorted(k for k in eds[last]["table"]["quarter"] if k[0] == fy):
            first_ed = min(k for k in eds if (fy, qq) in eds[k]["table"]["quarter"])
            if first_ed == last:
                continue
            a = to_types(eds[first_ed]["table"]["quarter"][fy, qq], MEASURES)
            b = to_types(eds[last]["table"]["quarter"][fy, qq], MEASURES)
            for typ in ("principal", "family"):
                for m in MEASURES:
                    if a[typ][m][0] is not None and b[typ][m][0] is not None:
                        late.append((fy, qq, typ, m, a[typ][m][0], b[typ][m][0]))
    return rows, revisions, q_source, late


def check_quarter_revisions(form, late):
    """CHECK 5, quarters: a quarter as first printed against the same quarter in its year's last report."""
    for m in MEASURES:
        rs = [r for r in late if r[3] == m and r[2] == "principal"]
        if not rs:
            continue
        changed = [r for r in rs if r[4] != r[5]]
        pct = sorted(100 * (r[5] - r[4]) / max(r[4], 1) for r in rs)
        big = max(rs, key=lambda r: abs(r[5] - r[4]) / max(r[4], 1))
        print(f"  {form} victims, {m} by quarter: {len(changed)} of {len(rs)} quarters changed between first and last "
              f"printing in the year; median change {statistics.median(pct):+.1f}%; largest FY{big[0]} Q{big[1]}: "
              f"{big[4]:,} first, {big[5]:,} last ({100 * (big[5] - big[4]) / max(big[4], 1):+.1f}%)")


def check_quarters_vs_year(form, rows):
    """CHECK 4: four quarters (as printed in their own year) against the yearly row (newest report)."""
    year = {(r["fiscal_year"], r["applicant_type"]): r for r in rows if r["period_type"] == "year"}
    quarters = {}
    for r in rows:
        if r["period_type"] == "quarter":
            quarters.setdefault((r["fiscal_year"], r["applicant_type"]), []).append(r)
    worst = {m: (0, 0.0, None) for m in MEASURES}
    n = n_equal = 0
    for (fy, typ), qs in sorted(quarters.items()):
        if len(qs) != 4 or (fy, typ) not in year:
            continue
        y = year[fy, typ]
        for m in MEASURES:
            if y[m] == "" or any(q[m] == "" for q in qs):
                continue
            got = sorted(qs, key=lambda r: r["quarter"])[-1][m] if m == "pending" else sum(q[m] for q in qs)
            n += 1
            n_equal += got == y[m]
            d = got - y[m]
            pct = 100 * d / y[m] if y[m] else 0.0
            if abs(pct) > abs(worst[m][1]):
                worst[m] = (d, pct, f"FY{fy} {typ}")
    print(f"  {form}: {n} yearly figures with four quarters; {n_equal} equal the quarters exactly. Largest gap "
          "(quarters minus yearly row): " + "; ".join(f"{m} {worst[m][0]:+,} ({worst[m][1]:+.1f}%, {worst[m][2]})" for m in MEASURES))
    return worst


def check_revisions(form, revisions):
    """CHECK 5: how far the newest report's yearly figures are from the first printing."""
    for m in MEASURES:
        rs = [r for r in revisions if r[2] == m]
        changed = [r for r in rs if r[3] != r[4]]
        if not rs:
            continue
        big = max(rs, key=lambda r: abs(r[4] - r[3]) / max(r[3], 1))
        print(f"  {form} {m}: {len(changed)} of {len(rs)} yearly figures differ from the first printing; largest "
              f"FY{big[0]} {big[1]}: {big[3]:,} first ({ed_name(big[5])}), {big[4]:,} now "
              f"({100 * (big[4] - big[3]) / max(big[3], 1):+.1f}%)")


def check_pending_identity(form, rows):
    """CHECK 6: pending against last period's pending + received - approved - denied. Measured, not required."""
    for ptype in ("year", "quarter"):
        seq = {}
        for r in rows:
            if r["period_type"] == ptype:
                seq.setdefault(r["applicant_type"], []).append(r)
        for typ in ("principal", "family"):
            rs = sorted(seq.get(typ, []), key=lambda r: r["period_end"])
            gaps = []
            for a, b in zip(rs, rs[1:]):
                if "" in (a["pending"], b["pending"], b["received"], b["approved"], b["denied"]):
                    continue
                if ptype == "quarter" and a["edition"] != b["edition"] and a["quarter"] != 4:
                    continue
                expect = a["pending"] + b["received"] - b["approved"] - b["denied"]
                gaps.append((b["pending"] - expect, b))
            if not gaps:
                continue
            worst = max(gaps, key=lambda g: abs(g[0]))
            exact = sum(g[0] == 0 for g in gaps)
            label = f"FY{worst[1]['fiscal_year']}" + (f" Q{worst[1]['quarter']}" if ptype == "quarter" else "")
            print(f"  {form} {typ}, by {ptype}: {len(gaps)} steps, {exact} exact; median gap "
                  f"{statistics.median(abs(g[0]) for g in gaps):,.0f}; largest {worst[0]:+,} in {label} "
                  f"(printed pending {worst[1]['pending']:,})")


def check_coverage(form, rows, q_source):
    """CHECK 7: no gaps, no negatives, parts add to totals, approvals against the yearly limit."""
    years = sorted({r["fiscal_year"] for r in rows if r["period_type"] == "year"})
    if years != list(range(years[0], years[-1] + 1)):
        fail(f"{form}: yearly rows are not continuous: {years}")
    first = 2002 if form == "T" else 2009
    if years[0] != first or years[-1] != NEWEST[0] - (0 if NEWEST[1] == 4 else 1):
        fail(f"{form}: yearly rows run FY{years[0]}-FY{years[-1]}")
    qs = sorted({(r["fiscal_year"], r["quarter"]) for r in rows if r["period_type"] == "quarter"})
    want = [(fy, q) for fy in range(2013, NEWEST[0] + 1) for q in range(1, 5) if (fy, q) <= NEWEST]
    if qs != want:
        fail(f"{form}: quarterly rows are not FY2013 Q1 to {ed_name(NEWEST)} without a gap: missing {sorted(set(want) - set(qs))}")
    for r in rows:
        for m in MEASURES:
            if r[m] != "" and (not isinstance(r[m], int) or r[m] < 0):
                fail(f"{form}: bad {m} in {r['fiscal_year']} {r['period_type']} {r['applicant_type']}: {r[m]!r}")
    by = {}
    for r in rows:
        by.setdefault((r["fiscal_year"], r["period_type"], r["quarter"]), {})[r["applicant_type"]] = r
    n = bad = 0
    for k, d in sorted(by.items(), key=str):
        if set(d) != set(TYPES):
            fail(f"{form}: {k} has rows for {sorted(d)}")
            continue
        for m in MEASURES:
            p, f_, t = d["principal"][m], d["family"][m], d["total"][m]
            if "" in (p, f_, t):
                continue
            n += 1
            if p + f_ != t:
                bad += 1
                fail(f"{form}: {k} {m}: {p:,} + {f_:,} is not the printed total {t:,}")
    marks = [(r["fiscal_year"], r["period_type"], r["quarter"], r["applicant_type"], r["marks"]) for r in rows if r["marks"]]
    print(f"  {form}: yearly rows FY{years[0]}-FY{years[-1]} ({len(years)} years), quarterly rows FY2013 Q1 to "
          f"{ed_name(NEWEST)} ({len(qs)} quarters); victims + family = total in {n - bad} of {n} kept figures; "
          f"{len(marks)} rows carry a mark")
    for m in marks:
        print(f"      mark: FY{m[0]} {m[1]}{' Q' + str(m[2]) if m[2] else ''} {m[3]}: {m[4]}")
    approvals = [(r["fiscal_year"], r["approved"]) for r in rows
                 if r["period_type"] == "year" and r["applicant_type"] == "principal" and r["approved"] != ""]
    over = [(fy, a) for fy, a in approvals if a > CAP[form]]
    top = max(approvals, key=lambda x: x[1])
    print(f"  {form}: limit {CAP[form]:,} victims a year; approvals above it in {len(over)} of {len(approvals)} years, "
          f"highest {top[1]:,} (FY{top[0]})")
    if form == "U" and top[1] > CAP[form] * 1.02:
        fail(f"U: {top[1]:,} victims approved in FY{top[0]}, more than 2% over the limit")
    if form == "T" and over:
        fail(f"T: approvals above the limit in {over}")
    pdf_years = sorted(fy for fy, ed in q_source.items() if ed in ((2019, 4), (2020, 4)))
    print(f"  {form}: quarterly rows read from a PDF page: FY{', FY'.join(map(str, pdf_years))}")


def check_caps():
    """CHECK 8: the wording that states each limit is still in the archived file."""
    for form, path, wording in CAP_WORDING:
        if not path.exists():
            fail(f"{form} limit: {path.relative_to(ROOT).as_posix()} is not in the archive")
            continue
        if path.suffix == ".xlsx":
            text = " ".join(squash(c) for _, rows in xlsx_sheets(path) for r in rows for c in r if c is not None)
        else:
            with pdfplumber.open(path) as pdf:
                text = " ".join(squash(p.extract_text() or "") for p in pdf.pages)
        ok = squash(wording) in squash(text)
        print(f"  {form}: {'found' if ok else 'NOT FOUND'} in {path.relative_to(ROOT).as_posix()}: \"{wording}\"")
        if not ok:
            fail(f"{form} limit wording not found in {path.name}")


def check_all_forms(out):
    """CHECK 10: the totals kept against the all-forms report of the same quarter, a different file."""
    for (fy, q), rel in ALL_FORMS:
        rows = xlsx_sheets(RAW / rel)[0][1]
        hi = next(i for i, r in enumerate(rows) if sum("Forms Received" in squash(c) for c in r) == 2)
        hdr = [squash(c) for c in rows[hi]]
        starts = [j for j, c in enumerate(hdr) if "Forms Received" in c]
        for st in starts:
            if not (hdr[st + 1].startswith("Approved") and hdr[st + 2].startswith("Denied") and hdr[st + 4].startswith("Pending")):
                raise SystemExit(f"FAIL: {rel}: unexpected columns {hdr[st:st + 5]}")
        for form in ("T", "U"):
            line = [r for r in rows[hi + 1:] if re.fullmatch(FORM[form] + r"\d*", squash(r[0]))]
            if len(line) != 1:
                raise SystemExit(f"FAIL: {rel}: {len(line)} lines for Form {FORM[form]}")
            printed = {}
            for name, st in zip(("quarter", "year to date"), starts):
                printed[name] = [cell(line[0][st + k], rel)[0] for k in (0, 1, 2, 4)]
            kept = {(r["period_type"], r["fiscal_year"], r["quarter"]): r for r in out[form][0] if r["applicant_type"] == "total"}
            pairs = [("quarter", kept.get(("quarter", fy, q)))]
            pairs.append(("year to date", kept.get(("year", fy, "")) if q == 4 else kept.get(("year_to_date", fy, q))))
            for name, r in pairs:
                if r is None:
                    fail(f"{form}: no kept row to set against the all-forms report's {name} figures for {ed_name((fy, q))}")
                    continue
                mine = [r[m] for m in MEASURES]
                same = mine == printed[name]
                print(f"  {form} {ed_name((fy, q))} {name}: kept {mine}, all-forms report {printed[name]}: {'equal' if same else 'DIFFERENT'}")
                if not same:
                    fail(f"{form}: {ed_name((fy, q))} {name} total differs from {rel}")


def bona_fide(u_eds):
    """Rows of uscis_u_visa_bona_fide.csv: yearly rows from the newest report, quarters from each year's last."""
    groups, per = [VICTIMS["U"], "Family Members", "Total"], ["BFD Granted", "BFD Ineligible"]
    tables = {}
    for key, rel in BFD_CSV.items():
        tables[key] = (rel, parse_grid(csv_rows(RAW / rel), "BFD Granted", groups, per, rel))
    for key, ed in u_eds.items():
        if ed["file"].endswith(".xlsx"):
            sheets = [rows for _, rows in xlsx_sheets(RAW / ed["file"]) if any(sum("BFD Granted" in squash(c) for c in r) >= 3 for r in rows)]
            if len(sheets) != 1:
                raise SystemExit(f"FAIL: {ed['file']}: {len(sheets)} bona fide determination sheets")
            tables[key] = (ed["file"], parse_grid(sheets[0], "BFD Granted", groups, per, ed["file"] + " (BFD sheet)"))
    newest = max(tables)
    rows, bad = [], []

    def add(fy, ptype, q, cells, key, note=""):
        for i, typ in enumerate(TYPES):
            g, inel = cells[2 * i], cells[2 * i + 1]
            rows.append({"fiscal_year": fy, "period_type": ptype, "quarter": q or "", "period_end": period_end(fy, q or 4),
                         "applicant_type": typ, "bfd_granted": "" if g[0] is None else g[0],
                         "bfd_ineligible": "" if inel[0] is None else inel[0], "edition": ed_name(key),
                         "source_file": "data/raw/uscis/" + tables[key][0], "note": note})

    for key, (rel, t) in sorted(tables.items()):
        for block in t.values():
            for k, cells in block.items():
                for j in range(2):
                    p, f_, tot = cells[j][0], cells[2 + j][0], cells[4 + j][0]
                    if None not in (p, f_, tot) and p + f_ != tot:
                        bad.append(f"{ed_name(key)} {k} {per[j]}: {p:,} + {f_:,} is not {tot:,}")
        for fy, total in t["total"].items():
            qs = [t["quarter"][k] for k in sorted(t["quarter"]) if k[0] == fy]
            for j in range(6):
                if total[j][0] is not None and all(c[j][0] is not None for c in qs) and sum(c[j][0] for c in qs) != total[j][0]:
                    bad.append(f"{ed_name(key)} FY{fy} column {j + 1}: quarters {sum(c[j][0] for c in qs):,}, total row {total[j][0]:,}")
    t = tables[newest][1]
    for fy in sorted(t["annual"]):
        note = "determinations began during fiscal year 2021, so this is part of a year" if fy == 2021 else ""
        add(fy, "year", None, t["annual"][fy], newest, note)
    if newest[0] in t["total"] and newest[1] < 4:
        add(newest[0], "year_to_date", newest[1], t["total"][newest[0]], newest, "not a full year")
    for fy in sorted({k[0] for k in tables}):
        last = max(k for k in tables if k[0] == fy)
        tq = tables[last][1]["quarter"]
        for (_, q) in sorted(k for k in tq if k[0] == fy):
            add(fy, "quarter", q, tq[fy, q], last)
    years = sorted({r["fiscal_year"] for r in rows if r["period_type"] == "year"})
    qs = sorted({(r["fiscal_year"], r["quarter"]) for r in rows if r["period_type"] == "quarter"})
    want = [(fy, q) for fy in range(2022, NEWEST[0] + 1) for q in range(1, 5) if (fy, q) <= NEWEST]
    print(f"  bona fide determinations: {len(tables)} reports ({ed_name(min(tables))} to {ed_name(newest)}); yearly rows "
          f"FY{years[0]}-FY{years[-1]}, {len(qs)} quarters; parts and quarter sums checked, {len(bad)} differ")
    for b in bad[:20]:
        print("     ", b)
    if qs != want:
        fail(f"bona fide: quarterly rows are not FY2022 Q1 to {ed_name(NEWEST)}: missing {sorted(set(want) - set(qs))}")
    if years != list(range(2021, NEWEST[0])):
        fail(f"bona fide: yearly rows are {years}")
    return rows, bad


def write(name, rows, columns):
    path = OUT / name
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=columns, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"  wrote {path.relative_to(ROOT).as_posix()}: {len(rows)} rows")


COLUMNS = ["fiscal_year", "period_type", "quarter", "period_end", "applicant_type", "received", "approved",
           "denied", "pending", "marks", "edition", "source_file", "editions_printing", "note"]
BFD_COLUMNS = ["fiscal_year", "period_type", "quarter", "period_end", "applicant_type", "bfd_granted",
               "bfd_ineligible", "edition", "source_file", "note"]
ORDER = {"year": 0, "year_to_date": 1, "quarter": 2}


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    combined = {(ed, rel): combined_tables(RAW / rel) for ed, rel in COMBINED}
    eds = {form: read_editions(form) for form in ("U", "T")}

    print("CHECK 1  every report has the rows its date implies")
    for form in eds:
        check_shape(form, eds[form])

    print("\nCHECK 2  second reading: spreadsheet against the PDF of the same report")
    second = {form: second_reading(form, eds[form]) for form in eds}

    print("\nCHECK 3  inside each report: quarters add to the total row; victims + family = total")
    inside = {form: within_report(form, eds[form]) for form in eds}

    out = {}
    for form in eds:
        rows, revisions, q_source, late = assemble(form, eds[form], combined)
        rows.sort(key=lambda r: (ORDER[r["period_type"]], r["fiscal_year"], r["quarter"] or 0, TYPES.index(r["applicant_type"])))
        out[form] = (rows, revisions, q_source, late)

    print("\nCHECK 4  four quarters (printed in their own year) against the yearly row (newest report); measured")
    for form in out:
        check_quarters_vs_year(form, out[form][0])

    print("\nCHECK 5  restatements: the newest report against the first printing of each yearly figure; measured")
    for form in out:
        check_revisions(form, out[form][1])
    for form in out:
        check_quarter_revisions(form, out[form][3])

    print("\nCHECK 6  pending against last pending + received - approved - denied; measured (USCIS says it will not hold)")
    for form in out:
        check_pending_identity(form, out[form][0])

    print("\nCHECK 7  coverage, signs, parts and the yearly limit in the rows kept")
    for form in out:
        check_coverage(form, out[form][0], out[form][2])

    print("\nCHECK 8  the yearly limits are stated in the archive")
    check_caps()

    print("\nCHECK 9  bona fide determinations (U visas)")
    bfd_rows, bfd_bad = bona_fide(eds["U"])
    bfd_rows.sort(key=lambda r: (ORDER[r["period_type"]], r["fiscal_year"], r["quarter"] or 0, TYPES.index(r["applicant_type"])))
    for b in bfd_bad:
        fail(f"bona fide determinations: {b}")

    print("\nCHECK 10  totals against the all-forms quarterly report (victims and family together)")
    check_all_forms(out)

    # What must hold for the files to be written. Differences between a spreadsheet and its PDF,
    # and totals that do not add up inside a report, fail only if they touch a row that is kept.
    for form in out:
        kept_from = set(out[form][2].values())
        for key, block, text in second[form][0]:
            if block == "quarter" and key in kept_from:
                fail(f"{form}: spreadsheet and PDF differ in a kept row: {text}")
        for key, text in inside[form][0]:
            if key in kept_from:
                fail(f"{form}: quarters do not add to the total row in a report whose quarters are kept: {text}")

    if failures:
        print(f"\n{len(failures)} check(s) failed; nothing written.")
        return 1
    print("\nAll checks passed.")
    write("uscis_u_visa_petitions.csv", out["U"][0], COLUMNS)
    write("uscis_t_visa_petitions.csv", out["T"][0], COLUMNS)
    write("uscis_u_visa_bona_fide.csv", bfd_rows, BFD_COLUMNS)
    return 0


if __name__ == "__main__":
    sys.exit(main())
