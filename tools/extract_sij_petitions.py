"""Petitions for special immigrant juvenile status (Form I-360), by year and quarter.

One-time reader (rerun when the archive gains a newer quarterly report). It reads
USCIS's own reports, held verbatim under data/raw/uscis and data/raw/uscis_reports,
and writes three files to data/history. Nothing is downloaded.

Run:  python tools/extract_sij_petitions.py        (about a minute; most of it is PDFs)
The files are written only if every check passes; otherwise the exit code is 1.


What is counted

A special immigrant juvenile (SIJ) is a child a state juvenile court found abused,
abandoned or neglected. The child (not a relative or an employer) files Form I-360
with USCIS. An approved petition is not a green card: it only lets the child apply
for one, and green cards for these children are counted against the fourth
employment preference (EB-4), which has a yearly limit. So there are two lines:
petitions waiting for a USCIS decision (the `pending` column here), and children
whose petition is approved but who are waiting for a visa number (not in these
reports; see data/history/uscis_petitions_awaiting_visa.csv, category EB4, which
counts all of EB-4 and not juveniles alone).

    uscis_sij_petitions.csv
    period_type, fiscal_year, quarter, period_start, period_end, received, approved,
    denied, pending, withheld, edition, source_file, note

    period_type   "fiscal_year" or "quarter". Never add the two kinds together.
    received      petitions received and entered into USCIS's case-tracking system.
    approved      petitions approved in the period (some were received earlier).
    denied        petitions denied in the period. Editions to FY2021 say "denied,
                  terminated, or withdrawn"; from FY2022 the footnote says "denied".
                  The figures printed for the earlier years did not change with it.
    pending       petitions awaiting a decision at the END of the period.
    withheld      names of the measures USCIS printed as "D" (withheld to protect
                  privacy) in this row; those cells are left empty, never 0. No cell
                  is withheld in any edition held, so the column is empty today.
    edition       the report the row was taken from ("FY2026 Q3" = the report for
                  the third quarter of fiscal 2026).
    note          what other editions printed for the same period, when they differ.

    uscis_sij_petitions_by_country.csv
    period, first_fiscal_year, last_fiscal_year, level, country, petitions_received,
    pct_of_total_printed, table, page, source_file, note

    Petitions received by the child's country of birth. The quarterly reports have
    no country table; these figures are from the one USCIS publication in the
    archive that prints them (see "Sources"). level is "country" or "group".

    uscis_sij_pending_detail.csv
    as_of, fiscal_year, quarter, row_type, length_of_time_pending, days_min, days_max,
    petitions, source_file

    Pending petitions on the last day of each quarter by how long they had been
    pending, December 31, 2022 to the newest report. row_type is "total" or "bucket".


Sources

  1. "Number of I-360 Petitions for Special Immigrant with a Classification of Special
     Immigrant Juvenile (SIJ) by Fiscal Year, Quarter and Case Status", one edition a
     quarter, FY2017 Q4 to the newest (EDITIONS below; csv, xlsx, or PDF where USCIS
     posted nothing else), plus a one-off table of FY2010-2012 posted in March 2013.
     Every edition prints the yearly totals since FY2010 and the quarters of its own
     fiscal year only. So:
       - yearly rows are taken from the newest edition;
       - quarterly rows are taken from the newest edition that prints the quarter,
         which is the fourth-quarter edition of that fiscal year.
     Quarters therefore exist from FY2017 Q1 only.
  2. "Form I-360 ... Special Immigrant Juvenile (SIJ) Pending, Adjudications, Processing
     Times, RFEs and NOIDs" (the "congressional" report, FY2023 Q1 on): the pending
     count by length of time pending. The same report also prints approvals and denials
     by month with the average days each took, the average days to "first touch", and
     requests for evidence and notices of intent to deny by month; those are not
     extracted here.
  3. "Criminality, Gangs, and Program Integrity Concerns in Special Immigrant Juvenile
     Petitions", USCIS Fraud Detection and National Security Directorate, July 2025
     (data/raw/uscis_reports/document/reports/DO_SIJ_Report.pdf). Only three counting
     tables in its "SIJ Filing Trends" chapter are read: Chart 25 (petitions received
     by country, FY2014 to FY2024 together, 15 countries), Table 20 (the ten largest
     countries of birth by fiscal year, FY2016 to FY2024) and Chart 26 (Central
     America, Mexico and all other countries by fiscal year, FY2012 to FY2024).
     Nothing else in that report is used.


Caveats

  - USCIS revises its counts. Each edition is a fresh query of its database ("counts
    may differ from previous periods due to system updates and post-adjudicative
    outcomes"). The yearly figures for FY2010-FY2018 have not changed since the
    FY2019 Q1 edition. CHECK 3 lists every period that two editions print differently;
    the `note` column carries the same information row by row.
  - The quarters of a fiscal year add up to the total printed in the same edition
    (CHECK 1), but a later edition may restate the year. Three years were restated
    after their fourth-quarter edition: FY2017 (22,161 received in the yearly row
    against 20,914 for its four quarters, 6% more), FY2018 (117 more) and FY2021 (88
    more). The yearly row is the better figure; the quarters show the shape of the
    year. `note` says so on the yearly row and on each of those quarters.
  - Pending is not a running balance. USCIS: "Some actions taken on cases are not
    reflected in this report such as administrative closures and transfers between
    offices, thus the total pending counts cannot be calculated using data from
    previous reporting periods." CHECK 6 measures the gap: no quarter is exact, and
    the largest yearly gap is 2,586 (FY2022).
  - The March 2013 table and the editions from FY2017 Q4 to FY2018 Q4 print far lower
    pending counts for the first years (35 for FY2010 against 1,294 from FY2019 Q1 on).
    The 2013 table explains its own column: "the number in the Pending column for 2010
    represents cases that went into a pending status during that fiscal year and have
    not yet been adjudicated", which is not the number waiting at the end of the year;
    the FY2017 and FY2018 editions repeat its figures for FY2010-FY2012. Those
    editions are used only for the quarters of FY2017 and FY2018, which no later
    edition prints; their yearly rows are never used.
  - Every figure counts petitions. A petition approved is not a green card issued.
    CHECK 7 sets approvals beside the green cards in
    data/history/green_cards_special_immigrant_juveniles.csv.
  - The country figures are the largest countries only. Table 20 prints ten countries
    a year and no total; the rest of each year can be had only as Chart 26's three
    groups, whose member countries the report does not list. Chart 26's yearly sums
    are within 1.6% of the quarterly report's yearly receipts except FY2014 (3.5%
    lower) (CHECK 9); the two were queried at different times. Table 20's own title
    does not say "received"; its Mexico row is identical to the Mexico row of
    Chart 26 ("Filing Volume"), which is why it is read as petitions received.
  - The pending-by-length totals are those of the report for that quarter. The
    quarterly report later revised some quarter-end pending counts (March 31, 2024:
    14,522 then, 15,034 now), so a total here can differ from `pending` in
    uscis_sij_petitions.csv; CHECK 10 prints both comparisons. The first bucket was
    "60 or fewer days" until December 31, 2023 and is two buckets from then on.
  - PDFs: nine editions exist only as PDF. In them a number is sometimes stored as two
    pieces ("1" "07", or "5" ",018"); pieces that touch are joined, every row must
    then have exactly four figures, and the quarters must add to the printed total.
    Where USCIS posted a csv and a PDF of the same edition, both are read and compared
    figure by figure (CHECK 2: 840 figures, all equal).
"""
from __future__ import annotations

import csv
import io
import re
import sys
from datetime import date, datetime
from pathlib import Path

import openpyxl
import pdfplumber

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "uscis"
RAW_REPORTS = ROOT / "data" / "raw" / "uscis_reports"
OUT = ROOT / "data" / "history"

MEASURES = ("received", "approved", "denied", "pending")
WITHHELD = "D"
DASH = "-"

# (edition, fiscal year, quarter, file read, second copy of the same edition or None)
EDITIONS = [
    ("2013-01", None, None, "data/I360-performancedata-2013-Jan.csv", "data/I360-performancedata-2013-jan.pdf"),
    ("FY2017 Q4", 2017, 4, "data/I360_sij_performancedata_fy2017_qtr4.csv", "data/I360_sij_performancedata_fy2017_qtr4.pdf"),
    ("FY2018 Q1", 2018, 1, "data/I360_sij_performancedata_fy2018_qtr1.csv", "data/I360_sij_performancedata_fy2018_qtr1.pdf"),
    ("FY2018 Q2", 2018, 2, "data/I360_sij_performancedata_fy2018_qtr2.csv", "data/I360_sij_performancedata_fy2018_qtr2.pdf"),
    ("FY2018 Q3", 2018, 3, "data/I360_sij_performancedata_fy2018_qtr3.csv", "data/I360_sij_performancedata_fy2018_qtr3.pdf"),
    ("FY2018 Q4", 2018, 4, "data/I360_sij_performancedata_fy2018_qtr4.csv", "data/I360_sij_performancedata_fy2018_qtr4.pdf"),
    ("FY2019 Q1", 2019, 1, "data/I360_sij_performancedata_fy2019_qtr1.csv", "data/I360_sij_performancedata_fy2019_qtr1.pdf"),
    ("FY2019 Q2", 2019, 2, "data/I360_sij_performancedata_fy2019_qtr2.csv", "data/I360_sij_performancedata_fy2019_qtr2.pdf"),
    ("FY2019 Q3", 2019, 3, "data/I360_sij_performancedata_fy2019_qtr3.pdf", None),
    ("FY2019 Q4", 2019, 4, "data/I360_sij_performancedata_fy2019_qtr4.pdf", None),
    ("FY2020 Q1", 2020, 1, "data/I360_sij_performancedata_fy2020_qtr1.pdf", None),
    ("FY2020 Q2", 2020, 2, "data/I360_sij_performancedata_fy2020_qtr2.pdf", None),
    ("FY2020 Q3", 2020, 3, "reports/I360_sij_performancedata_fy2020_qtr3.pdf", None),
    ("FY2020 Q4", 2020, 4, "reports/I360_sij_performancedata_fy2020_qtr4.pdf", None),
    ("FY2021 Q1", 2021, 1, "reports/I360_sij_performancedata_fy2021_qtr1.pdf", None),
    ("FY2021 Q2", 2021, 2, "reports/I360_sij_performancedata_fy2021_qtr2.pdf", None),
    ("FY2021 Q3", 2021, 3, "data/I360_sij_performancedata_fy2021_qtr3.pdf", None),
    ("FY2021 Q4", 2021, 4, "reports/I360_sij_performancedata_fy2021_qtr4.csv", "data/I360_sij_performancedata_fy2021_qtr4.pdf"),
    ("FY2022 Q1", 2022, 1, "reports/I360_sij_performancedata_fy2022_qtr1.csv", "reports/I360_sij_performancedata_fy2022_qtr1.pdf"),
    ("FY2022 Q2", 2022, 2, "data/I360_sij_performancedata_fy2022_qtr2.csv", "data/I360_sij_performancedata_fy2022_qtr2.pdf"),
    ("FY2022 Q3", 2022, 3, "data/I360_sij_performancedata_fy2022_qtr3.csv", "data/I360_sij_performancedata_fy2022_qtr3.pdf"),
    ("FY2022 Q4", 2022, 4, "data/I360_sij_performancedata_fy2022_qtr4.csv", "data/I360_sij_performancedata_fy2022_qtr4.pdf"),
    ("FY2023 Q1", 2023, 1, "data/I360_sij_performancedata_fy2023_qtr1.csv", "data/I360_sij_performancedata_fy2023_qtr1.pdf"),
    ("FY2023 Q2", 2023, 2, "data/I360_sij_performancedata_fy2023_qtr2.csv", "data/I360_sij_performancedata_fy2023_qtr2.pdf"),
    ("FY2023 Q3", 2023, 3, "data/i360_sij_performancedata_fy2023_qtr3.csv", "data/i360_sij_performancedata_fy2023_qtr3.pdf"),
    ("FY2023 Q4", 2023, 4, "reports/i360_sij_performancedata_fy2023_q4.csv", None),
    ("FY2024 Q1", 2024, 1, "data/i360_sij_performancedata_fy2024_q1.xlsx", None),
    ("FY2024 Q2", 2024, 2, "reports/i360_sij_performancedata_fy2024_q2.xlsx", None),
    ("FY2024 Q3", 2024, 3, "data/i360_sij_performancedata_fy2024_q3.xlsx", None),
    ("FY2024 Q4", 2024, 4, "data/i360_sij_performancedata_fy2024_q4.xlsx", None),
    ("FY2025 Q1", 2025, 1, "data/i360_sij_performancedata_fy2025_q1.xlsx", None),
    ("FY2025 Q2", 2025, 2, "data/i360_sij_performancedata_fy2025_q2.xlsx", None),
    ("FY2025 Q3", 2025, 3, "data/i360_sij_performancedata_fy2025_q3.xlsx", None),
    ("FY2025 Q4", 2025, 4, "data/i360_sij_performance_data_fy2025_q4_v1.xlsx", None),
    ("FY2026 Q1", 2026, 1, "reports/i360_sij_performance_data_fy2026_q1_v1.xlsx", None),
    ("FY2026 Q2", 2026, 2, "data/i360_sij_performance_data_fy2026_q2_v1.xlsx", None),
    ("FY2026 Q3", 2026, 3, "data/i360_sij_performance_data_fy2026_q3_v1.xlsx", None),
]

# The 2013 table and the editions to FY2018 Q4 print far lower pending counts for the
# first years (see the docstring). This only words the note; yearly rows always come
# from the newest edition.
OLD_PENDING_EDITIONS = {"2013-01", "FY2017 Q4", "FY2018 Q1", "FY2018 Q2", "FY2018 Q3", "FY2018 Q4"}
EARLY_PENDING_YEARS = {2010, 2011, 2012}             # the years of the 2013 table

# (fiscal year, quarter, file with the pending-by-length table)
CONGRESSIONAL = [
    (2023, 1, "data/I360_SIJ_Congressional_FY23Q1.csv"),
    (2023, 2, "data/I360_SIJ_Pending_FY23Q2.csv"),
    (2023, 3, "data/i360_sij_pending_fy23q3.csv"),
    (2023, 4, "data/i360_sij_pending_fy23q4.csv"),
    (2024, 1, "data/i360_sij_congressional_fy2024_q1.xlsx"),
    (2024, 2, "reports/i360_sij_congressional_fy2024_q2.xlsx"),
    (2024, 3, "data/i360_sij_congressional_fy2024_q3.xlsx"),
    (2024, 4, "data/i360_sij_congressional_fy2024_q4.xlsx"),
    (2025, 1, "data/i360_sij_congressional_fy2025_q1.xlsx"),
    (2025, 2, "data/i360_sij_congressional_fy2025_q2.xlsx"),
    (2025, 3, "data/i360_sij_congressional_fy2025_q3.xlsx"),
    (2025, 4, "data/i360_sij_congressional_fy2025_q4_v1.xlsx"),
    (2026, 1, "reports/i360_sij_congressional_fy2026_q1_v1.1.xlsx"),
    (2026, 2, "data/i360_sij_congressional_fy2026_q2_v1.xlsx"),
    (2026, 3, "data/i360_sij_congressional_fy2026_q3_v1.xlsx"),
]

COUNTRY_REPORT = "document/reports/DO_SIJ_Report.pdf"      # under data/raw/uscis_reports

FAILS: list[str] = []


def fail(msg):
    FAILS.append(msg)
    print(f"  FAIL: {msg}")


def n(v):
    return "" if v is None else f"{v:,}"


# --------------------------------------------------------------------------
# Reading the files
# --------------------------------------------------------------------------

def csv_rows(path):
    """Rows of a csv as lists of the non-empty cells, stripped."""
    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1252")
    return [[c.strip() for c in row if c.strip()] for row in csv.reader(io.StringIO(text))]


def xlsx_sheets(path):
    """[(sheet name, rows)]; rows are lists of the non-empty cells."""
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    out = []
    for ws in wb.worksheets:
        rows = []
        for r in ws.iter_rows(values_only=True):
            rows.append([c.strip() if isinstance(c, str) else c for c in r
                         if c is not None and not (isinstance(c, str) and not c.strip())])
        out.append((ws.title, rows))
    return out


NUMBER = re.compile(r"^\d[\d,]*$")
PIECE = re.compile(r"^[\d,]+$")                # a number or a fragment of one ("5" then ",018")


def pdf_text_and_rows(path):
    """(all text, rows) of a PDF. A row is the words of one printed line, left to
    right; pieces of one number that touch each other (gap under 1.5 points) are joined."""
    text, rows = [], []
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            text.append(page.extract_text() or "")
            words = sorted(page.extract_words(x_tolerance=3, y_tolerance=3), key=lambda w: (w["top"], w["x0"]))
            lines, top = [], None
            for w in words:
                if top is None or w["top"] - top > 2.5:
                    lines.append([])
                    top = w["top"]
                lines[-1].append(w)
            for line in lines:
                line.sort(key=lambda w: w["x0"])
                toks = []
                for w in line:
                    if (toks and PIECE.match(w["text"]) and PIECE.match(toks[-1][0])
                            and w["x0"] - toks[-1][1] < 1.5):
                        toks[-1] = (toks[-1][0] + w["text"], w["x1"])
                    else:
                        toks.append((w["text"], w["x1"]))
                rows.append([t for t, _ in toks])
    return "\n".join(text), rows


def value(v, where):
    """A printed cell: an int, WITHHELD, DASH, or None when nothing is printed."""
    if v is None:
        return None
    if isinstance(v, (int, float)):
        if v != int(v):
            raise SystemExit(f"FAIL: {where}: fractional count {v!r}")
        return int(v)
    s = str(v).strip()
    if s == "":
        return None
    if s in ("-", "–", "—"):
        return DASH
    if s == "D":
        return WITHHELD
    if NUMBER.match(s):
        return int(s.replace(",", ""))
    raise SystemExit(f"FAIL: {where}: unreadable cell {v!r}")


YEAR_ROW = re.compile(r"^(?:19|20)\d\d$")
QUARTER_HEAD = re.compile(r"^Fiscal Year (20\d\d) by Quarter", re.I)
QUARTER_ROW = re.compile(r"^Q([1-4])\b")
TOTAL_ROW = re.compile(r"^(?:Grand Total|Total|Fiscal Year (20\d\d) Total)$", re.I)
VALUE_LIKE = re.compile(r"^(?:\d[\d,]*|-|–|—|D)$")


def label_and_cells(row, from_pdf):
    """(label, cells) of one row. In a PDF the cells are the value-like words at the
    end of the line (so the hyphen in "October - December" stays in the label)."""
    if not row:
        return "", []
    if not from_pdf:
        first = row[0]
        label = str(int(first)) if isinstance(first, (int, float)) else str(first)
        return re.sub(r"\s+", " ", label).strip(), list(row[1:])
    k = len(row)
    while k > 1 and VALUE_LIKE.match(row[k - 1]):
        k -= 1
    return " ".join(row[:k]).strip(), row[k:]


def parse_edition(rows, from_pdf, where):
    """{'annual': {fy: [4]}, 'qfy': fy, 'quarters': {q: [4]}, 'total': [4] or None}"""
    out = {"annual": {}, "qfy": None, "quarters": {}, "total": None}
    in_quarters = False
    for row in rows:
        label, cells = label_and_cells(row, from_pdf)
        m = QUARTER_HEAD.match(label)
        if m:
            out["qfy"], in_quarters = int(m.group(1)), True
            continue
        is_year = YEAR_ROW.match(label) and not in_quarters
        mq = QUARTER_ROW.match(label) if in_quarters else None
        mt = TOTAL_ROW.match(label) if in_quarters else None
        if not (is_year or mq or mt):
            continue
        vals = [value(c, f"{where}, row {label!r}") for c in cells]
        if mq and (not vals or all(v == DASH for v in vals)):
            continue                                   # a quarter that had not happened yet
        if len(vals) != 4:
            raise SystemExit(f"FAIL: {where}: row {label!r} has {len(vals)} figures, expected 4: {cells!r}")
        vals = [0 if v == DASH else v for v in vals]   # "- Represents zero."
        if is_year:
            fy = int(label)
            if fy in out["annual"]:
                raise SystemExit(f"FAIL: {where}: fiscal year {fy} printed twice")
            out["annual"][fy] = vals
        elif mq:
            q = int(mq.group(1))
            if q in out["quarters"]:
                raise SystemExit(f"FAIL: {where}: quarter {q} printed twice")
            out["quarters"][q] = vals
        else:
            if mt.group(1) and int(mt.group(1)) != out["qfy"]:
                raise SystemExit(f"FAIL: {where}: total row is for another year: {label!r}")
            out["total"] = vals
            in_quarters = False
    return out


def parse_2013(rows, from_pdf, where):
    """The March 2013 table: one row per measure, one column per fiscal year."""
    years, got = None, {}
    names = {"receipts": 0, "approved": 1, "denied": 2, "pending": 3}
    for row in rows:
        label, cells = label_and_cells(row, from_pdf)
        if label.lower() == "type" and cells:
            years = [int(str(c)) for c in cells]
        elif label.lower() in names and years and len(cells) == len(years):
            got[names[label.lower()]] = [value(c, where) for c in cells]
    if years is None or sorted(got) != [0, 1, 2, 3]:
        raise SystemExit(f"FAIL: {where}: could not read the 2013 table (years {years}, rows {sorted(got)})")
    return {"annual": {fy: [got[k][i] for k in range(4)] for i, fy in enumerate(years)},
            "qfy": None, "quarters": {}, "total": None}


def read_performance(rel):
    """(parsed edition, all text) of one performance-data file."""
    path = RAW / rel
    if not path.is_file():
        raise SystemExit(f"FAIL: missing {path}")
    ext = path.suffix.lower()
    if ext == ".csv":
        rows = csv_rows(path)
        text = "\n".join(" ".join(str(c) for c in r) for r in rows)
        from_pdf = False
    elif ext == ".xlsx":
        sheets = xlsx_sheets(path)
        if len(sheets) != 1:
            raise SystemExit(f"FAIL: {rel}: expected one sheet, found {[s for s, _ in sheets]}")
        rows = sheets[0][1]
        text = "\n".join(" ".join(str(c) for c in r) for r in rows)
        from_pdf = False
    else:
        text, rows = pdf_text_and_rows(path)
        from_pdf = True
    flat = re.sub(r"\s+", " ", text)
    if "special immigrant juvenile" not in flat.lower():
        raise SystemExit(f"FAIL: {rel}: the title does not say Special Immigrant Juvenile")
    if "2013" in rel and "performancedata-2013" in rel.lower():
        if not re.search(r"Receipts.*Approved.*Denied.*Pending", flat, re.S):
            raise SystemExit(f"FAIL: {rel}: rows are not Receipts, Approved, Denied, Pending")
        return parse_2013(rows, from_pdf, rel), flat
    if not re.search(r"Received\W*\d?\W*Approved\W*\d?\W*Denied\W*\d?\W*Pending", flat):
        raise SystemExit(f"FAIL: {rel}: columns are not Received, Approved, Denied, Pending in that order")
    return parse_edition(rows, from_pdf, rel), flat


# --------------------------------------------------------------------------
# Part 1. Petitions by year and quarter
# --------------------------------------------------------------------------

def quarter_dates(fy, q):
    start = [date(fy - 1, 10, 1), date(fy, 1, 1), date(fy, 4, 1), date(fy, 7, 1)][q - 1]
    end = [date(fy - 1, 12, 31), date(fy, 3, 31), date(fy, 6, 30), date(fy, 9, 30)][q - 1]
    return start, end


def petitions():
    print("CHECK 1  each edition: title, column order, quarters printed, quarters add to the printed total")
    parsed = []
    for label, fy, q, rel, _second in EDITIONS:
        ed, _ = read_performance(rel)
        parsed.append(ed)
        if fy is None:
            print(f"  {label:<10} {rel}: yearly rows {min(ed['annual'])}-{max(ed['annual'])}, no quarters")
            continue
        problems = []
        if ed["qfy"] != fy:
            problems.append(f"quarters are for FY{ed['qfy']}, expected FY{fy}")
        if sorted(ed["quarters"]) != list(range(1, q + 1)):
            problems.append(f"prints quarters {sorted(ed['quarters'])}, expected 1 to {q}")
        years = sorted(ed["annual"])
        if years != list(range(2010, fy)):
            problems.append(f"yearly rows are {years[0]}-{years[-1]} ({len(years)}), expected 2010-{fy - 1}")
        if ed["total"] is None:
            problems.append("no total row for the quarters")
        elif not problems:
            qs = [ed["quarters"][k] for k in sorted(ed["quarters"])]
            if any(v == WITHHELD for row in qs + [ed["total"]] for v in row):
                problems.append("a withheld cell: the total cannot be checked")
            else:
                sums = [sum(row[i] for row in qs) for i in range(3)] + [qs[-1][3]]
                if sums != ed["total"]:
                    problems.append(f"quarters give {sums}, the printed total is {ed['total']}")
        for p in problems:
            fail(f"{label} ({rel}): {p}")
        if not problems:
            print(f"  {label:<10} ok  FY2010-{fy - 1} yearly, Q1-Q{q} of FY{fy}, total "
                  f"{n(ed['total'][0])} / {n(ed['total'][1])} / {n(ed['total'][2])} / {n(ed['total'][3])}")

    print("\nCHECK 2  second reading: the PDF of an edition against its csv, figure by figure")
    compared = 0
    for (label, _fy, _q, rel, second), ed in zip(EDITIONS, parsed):
        if second is None:
            continue
        other, _ = read_performance(second)
        a = {("y", k): v for k, v in ed["annual"].items()} | {("q", k): v for k, v in ed["quarters"].items()}
        b = {("y", k): v for k, v in other["annual"].items()} | {("q", k): v for k, v in other["quarters"].items()}
        a["total"], b["total"] = ed["total"], other["total"]
        diffs = [(k, a.get(k), b.get(k)) for k in sorted(set(a) | set(b), key=str) if a.get(k) != b.get(k)]
        figures = 4 * sum(1 for v in a.values() if v)
        compared += figures
        if diffs:
            fail(f"{label}: {rel} and {second} differ: {diffs[:4]}")
        else:
            print(f"  {label:<10} {figures:>3} figures agree ({second.rsplit('/', 1)[-1]})")
    pdf_only = [label for label, _fy, _q, rel, second in EDITIONS if rel.endswith(".pdf")]
    print(f"  {compared} figures compared. Editions held only as PDF (no second copy): {', '.join(pdf_only)}")

    # every printing of every period
    printings = {}                                   # ("y", fy) or ("q", fy, q) -> [(edition index, values)]
    for i, ((label, fy, q, _rel, _s), ed) in enumerate(zip(EDITIONS, parsed)):
        for y, vals in ed["annual"].items():
            printings.setdefault(("y", y), []).append((i, vals))
        if fy is not None and q == 4 and ed["total"]:
            printings.setdefault(("y", fy), []).append((i, ed["total"]))
        for k, vals in ed["quarters"].items():
            printings.setdefault(("q", fy, k), []).append((i, vals))

    def chosen(key):
        """The newest printing of a period."""
        return max(printings[key], key=lambda c: c[0])

    print("\nCHECK 3  periods that two editions print differently (the newest printing is kept)")
    notes = {}
    n_periods = n_differ = 0
    for key in sorted(printings, key=lambda k: (k[1], 0 if k[0] == "y" else k[2])):
        n_periods += 1
        ci, cvals = chosen(key)
        others = [(i, vals) for i, vals in printings[key] if i != ci and vals != cvals]
        if not others:
            continue
        n_differ += 1
        name = f"FY{key[1]}" if key[0] == "y" else f"FY{key[1]} Q{key[2]}"
        bits = []
        for m, measure in enumerate(MEASURES):
            seen = sorted({v[m] for _i, v in others if v[m] != cvals[m]})
            if seen:
                bits.append(f"{measure} {n(seen[0])}" if len(seen) == 1 else f"{measure} {n(seen[0])} to {n(seen[-1])}")
        eds = sorted({i for i, _v in others})
        span = EDITIONS[eds[0]][0] if len(eds) == 1 else f"{EDITIONS[eds[0]][0]} to {EDITIONS[eds[-1]][0]}"
        note = f"{len(eds)} earlier edition{'s' if len(eds) > 1 else ''} ({span}) printed " + ", ".join(bits)
        if key[0] == "y" and key[1] in EARLY_PENDING_YEARS and any(EDITIONS[i][0] in OLD_PENDING_EDITIONS for i in eds):
            note += ("; that pending figure is the 2013 table's count of the year's petitions still undecided "
                     "when the table was made, not the number waiting at the end of the year")
        notes[key] = note
        big = max(abs(v[m] - cvals[m]) for _i, v in others for m in range(4))
        print(f"  {name:<10} kept {EDITIONS[ci][0]}: {' / '.join(n(v) for v in cvals)}; largest difference {n(big)}")
        print(f"             {note}")
    print(f"  {n_differ} of {n_periods} periods differ between editions")

    # the rows
    rows = []
    newest = len(EDITIONS) - 1
    years = sorted(k[1] for k in printings if k[0] == "y")
    for fy in years:
        ci, vals = chosen(("y", fy))
        if ci != newest:
            fail(f"FY{fy}: the newest edition does not print the year (taken from {EDITIONS[ci][0]})")
        rows.append(("fiscal_year", fy, None, date(fy - 1, 10, 1), date(fy, 9, 30), vals, ci, notes.get(("y", fy), "")))
    quarters = sorted((k[1], k[2]) for k in printings if k[0] == "q")
    for fy, q in quarters:
        ci, vals = chosen(("q", fy, q))
        start, end = quarter_dates(fy, q)
        rows.append(("quarter", fy, q, start, end, vals, ci, notes.get(("q", fy, q), "")))

    print("\nCHECK 4  coverage and plausibility")
    if years != list(range(years[0], years[-1] + 1)):
        fail(f"yearly rows are not continuous: {years}")
    expected_q = [(fy, q) for fy in range(quarters[0][0], quarters[-1][0] + 1) for q in (1, 2, 3, 4)]
    expected_q = [p for p in expected_q if quarters[0] <= p <= quarters[-1]]
    if quarters != expected_q:
        fail(f"quarterly rows are not continuous: missing {sorted(set(expected_q) - set(quarters))}")
    withheld_cells = sum(1 for r in rows for v in r[5] if v == WITHHELD)
    negatives = sum(1 for r in rows for v in r[5] if isinstance(v, int) and v < 0)
    if negatives:
        fail(f"{negatives} negative figures")
    print(f"  yearly rows FY{years[0]}-FY{years[-1]} ({len(years)}), all from {EDITIONS[newest][0]}")
    print(f"  quarterly rows FY{quarters[0][0]} Q{quarters[0][1]} to FY{quarters[-1][0]} Q{quarters[-1][1]} ({len(quarters)})")
    print(f"  withheld cells: {withheld_cells}; negative figures: {negatives}")

    print("\nCHECK 5  the quarters kept for a fiscal year against the yearly row kept (newest edition)")
    annual = {r[1]: r for r in rows if r[0] == "fiscal_year"}
    by_fy = {}
    for r in rows:
        if r[0] == "quarter":
            by_fy.setdefault(r[1], []).append(r)
    for fy, qs in sorted(by_fy.items()):
        if len(qs) != 4 or fy not in annual:
            print(f"  FY{fy}: {len(qs)} quarters so far, no yearly row yet")
            continue
        sums = [sum(r[5][i] for r in qs) for i in range(3)] + [qs[-1][5][3]]
        a = annual[fy][5]
        diff = [a[i] - sums[i] for i in range(4)]
        if any(diff):
            print(f"  FY{fy}: yearly row minus quarters = received {diff[0]:+,}, approved {diff[1]:+,}, "
                  f"denied {diff[2]:+,}, pending {diff[3]:+,}")
            extra = (f"the quarters are from the {EDITIONS[qs[0][6]][0]} edition and add to {n(sums[0])} received, "
                     f"{n(sums[1])} approved, {n(sums[2])} denied, with {n(sums[3])} pending at the end")
            i = rows.index(annual[fy])
            rows[i] = annual[fy][:7] + ("; ".join(x for x in (extra, annual[fy][7]) if x),)
            restated = (f"USCIS restated FY{fy} after this edition: the yearly row has {n(a[0])} received, "
                        f"{n(a[1])} approved, {n(a[2])} denied; the four quarters add to {n(sums[0])}, "
                        f"{n(sums[1])}, {n(sums[2])}")
            for r in qs:
                j = rows.index(r)
                rows[j] = r[:7] + ("; ".join(x for x in (restated, r[7]) if x),)
        else:
            print(f"  FY{fy}: quarters add to the yearly row exactly")

    print("\nCHECK 6  pending against last period's pending + received - approved - denied (reported, not required)")
    ann = [r for r in rows if r[0] == "fiscal_year"]
    gaps = []
    for prev, cur in zip(ann, ann[1:]):
        expect = prev[5][3] + cur[5][0] - cur[5][1] - cur[5][2]
        gaps.append((cur[1], cur[5][3] - expect))
    print("  yearly, printed minus computed: " + ", ".join(f"FY{fy} {g:+,}" for fy, g in gaps))
    qr = [r for r in rows if r[0] == "quarter"]
    qgaps = []
    for prev, cur in zip(qr, qr[1:]):
        expect = prev[5][3] + cur[5][0] - cur[5][1] - cur[5][2]
        qgaps.append((cur[1], cur[2], cur[5][3] - expect))
    worst = sorted(qgaps, key=lambda g: -abs(g[2]))[:5]
    exact = sum(1 for g in qgaps if g[2] == 0)
    print(f"  quarterly: {exact} of {len(qgaps)} quarters exact; largest gaps "
          + ", ".join(f"FY{fy} Q{q} {g:+,}" for fy, q, g in worst))
    first_pending = {(fy, q): ed["quarters"][q][3] for (_l, fy, q, _r, _s), ed in zip(EDITIONS, parsed)
                     if fy is not None and q in ed["quarters"]}
    return rows, first_pending


def compare_green_cards(rows):
    print("\nCHECK 7  petitions approved against green cards issued to juveniles (reported)")
    path = OUT / "green_cards_special_immigrant_juveniles.csv"
    if not path.is_file():
        print(f"  {path.name} not found; skipped")
        return
    with open(path, encoding="utf-8", newline="") as f:
        cards = {int(r["fiscal_year"]): int(r["sij_green_cards"]) for r in csv.DictReader(f) if r["sij_green_cards"]}
    cum_a = cum_c = 0
    print("  fiscal year   approved   green cards   approved minus cards   cumulative since FY2010")
    for r in rows:
        if r[0] != "fiscal_year" or r[1] not in cards:
            continue
        a, c = r[5][1], cards[r[1]]
        cum_a, cum_c = cum_a + a, cum_c + c
        print(f"  {r[1]}        {a:>9,}   {c:>11,}   {a - c:>20,}   {cum_a - cum_c:>23,}")
    later = [r for r in rows if r[0] == "fiscal_year" and r[1] > max(cards)]
    print(f"  FY2010-FY{max(cards)}: {cum_a:,} petitions approved, {cum_c:,} green cards, difference {cum_a - cum_c:,}")
    if later:
        print("  years with approvals and no green-card figure yet: "
              + ", ".join(f"FY{r[1]} {r[5][1]:,} approved" for r in later))
    print("  (not everyone approved gets a green card as a juvenile: some adjust another way, some petitions\n"
          "   are later revoked, and approvals before FY2010 are not counted here)")

    print("\nCHECK 8  approved EB-4 petitions awaiting a visa number, newest snapshot (all of EB-4, reported)")
    path = OUT / "uscis_petitions_awaiting_visa.csv"
    if not path.is_file():
        print(f"  {path.name} not found; skipped")
        return
    with open(path, encoding="utf-8", newline="") as f:
        eb4 = [r for r in csv.DictReader(f) if r["category"] == "EB4"]
    last = max(r["as_of"] for r in eb4)
    for r in eb4:
        if r["as_of"] == last:
            print(f"  {last}  {r['country']:<18} {int(r['petitions']):>9,}")


# --------------------------------------------------------------------------
# Part 2. Petitions received by country of birth (one USCIS report)
# --------------------------------------------------------------------------

def ints(s):
    return [int(x.replace(",", "")) for x in s.split()]


def by_country(petition_rows):
    print("\nCHECK 9  petitions received by country of birth (USCIS report of July 2025)")
    path = RAW_REPORTS / COUNTRY_REPORT
    if not path.is_file():
        raise SystemExit(f"FAIL: missing {path}")
    src = f"uscis_reports/{COUNTRY_REPORT}"
    with pdfplumber.open(path) as pdf:
        pages = [(i + 1, (p.extract_text() or "").splitlines()) for i, p in enumerate(pdf.pages)]
    title = " ".join(pages[0][1][:4])
    if "Special Immigrant Juvenile" not in title:
        raise SystemExit(f"FAIL: {src}: unexpected title {title!r}")
    out = []

    # Chart 25: country, received, % of total, for a span of fiscal years
    c25 = {}
    for pno, lines in pages:
        for i, line in enumerate(lines):
            m = re.match(r"Chart 25: .*Received by Country for FY (20\d\d) to FY (20\d\d)$", line)
            if not m or not lines[i + 1].startswith("Country Received % of Total"):
                continue
            first, last = int(m.group(1)), int(m.group(2))
            for row in lines[i + 2:]:
                mm = re.match(r"^([A-Z][A-Za-z. ]+?) (\d[\d,]*) (\d+\.\d)%$", row)
                if not mm:
                    break
                c25[mm.group(1)] = (int(mm.group(2).replace(",", "")), mm.group(3))
                out.append((f"FY{first}-FY{last}", first, last, "country", mm.group(1), c25[mm.group(1)][0],
                            mm.group(3), "Chart 25", pno, src, "largest 15 countries; no total is printed"))
            span25 = (first, last)
    if len(c25) != 15:
        fail(f"Chart 25: read {len(c25)} countries, expected 15")

    # Chart 26: three groups by fiscal year
    c26 = {}
    for pno, lines in pages:
        for i, line in enumerate(lines):
            if not line.startswith("Chart 26:"):
                continue
            years26 = None
            for row in lines[i + 1:]:
                if re.fullmatch(r"(?:20\d\d )+20\d\d", row):
                    years26 = ints(row)
                    continue
                mm = re.match(r"^(Central America|All Other Countries|Mexico) ((?:\d[\d,]* )*\d[\d,]*)$", row)
                if years26 and mm and len(ints(mm.group(2))) == len(years26):
                    c26[mm.group(1)] = dict(zip(years26, ints(mm.group(2))))
                    for fy, v in c26[mm.group(1)].items():
                        level = "country" if mm.group(1) == "Mexico" else "group"
                        out.append((f"FY{fy}", fy, fy, level, mm.group(1), v, "", "Chart 26", pno, src,
                                    "" if level == "country" else "group as printed; the report does not list its countries"))
    if sorted(c26) != ["All Other Countries", "Central America", "Mexico"]:
        fail(f"Chart 26: read groups {sorted(c26)}")

    # Table 20: ten countries by fiscal year, with a grand total
    t20, years20 = {}, None
    for pno, lines in pages:
        for i, line in enumerate(lines):
            m = re.search(r"Country of Birth ((?:20\d\d )+20\d\d) Grand Total$", line)
            if not m or "Table 20:" not in lines[i - 1]:
                continue
            years20 = ints(m.group(1))
            pat = re.compile(r"(?:^|\s)([A-Z][A-Za-z.]*(?: [A-Z][A-Za-z.]*)*) ((?:\d[\d,]* ){%d}\d[\d,]*)$" % len(years20))
            for row in lines[i + 1:]:
                mm = pat.search(row)
                if not mm:
                    continue
                vals = ints(mm.group(2))
                t20[mm.group(1)] = (dict(zip(years20, vals[:-1])), vals[-1])
                for fy, v in zip(years20, vals[:-1]):
                    out.append((f"FY{fy}", fy, fy, "country", mm.group(1), v, "", "Table 20", pno, src,
                                "one of the ten largest countries of FY2016-FY2024 together"))
                out.append((f"FY{years20[0]}-FY{years20[-1]}", years20[0], years20[-1], "country", mm.group(1),
                            vals[-1], "", "Table 20", pno, src, "the table's Grand Total column"))
    if len(t20) != 10:
        fail(f"Table 20: read {len(t20)} countries, expected 10: {sorted(t20)}")
    if FAILS:
        return out

    bad = [c for c, (by_year, total) in t20.items() if sum(by_year.values()) != total]
    if bad:
        fail(f"Table 20: years do not add to the printed Grand Total for {bad}")
    else:
        print(f"  Table 20: {len(t20)} countries x FY{years20[0]}-FY{years20[-1]}; every row adds to its printed Grand Total")
    mex = [fy for fy in years20 if t20["Mexico"][0][fy] != c26["Mexico"][fy]]
    if mex:
        fail(f"Mexico differs between Table 20 and Chart 26 in {mex}")
    else:
        print("  Mexico is the same in Table 20 and in Chart 26 for every year both print")
    received = {r[1]: r[5][0] for r in petition_rows if r[0] == "fiscal_year"}
    print("  Chart 26, three groups added, against the yearly receipts in uscis_sij_petitions.csv:")
    worst = 0.0
    for fy in sorted(c26["Mexico"]):
        total = sum(c26[g][fy] for g in c26)
        top10 = sum(t20[c][0][fy] for c in t20) if fy in years20 else None
        rec = received.get(fy)
        pct = (total - rec) / rec * 100
        worst = max(worst, abs(pct))
        extra = "" if top10 is None else f"; Table 20's ten countries {top10:,} ({top10 / total * 100:.1f}% of the groups)"
        print(f"    FY{fy}: groups {total:>7,}  quarterly report {rec:>7,}  ({pct:+.2f}%){extra}")
        if top10 is not None and top10 > total:
            fail(f"FY{fy}: Table 20's ten countries exceed Chart 26's total")
    if worst > 5:
        fail(f"Chart 26 differs from the quarterly report by {worst:.1f}% in some year (more than 5%)")
    span = range(span25[0], span25[1] + 1)
    total25 = sum(c26[g][fy] for g in c26 for fy in span)
    for c, (v, pct) in c25.items():
        if abs(v / total25 * 100 - float(pct)) > 0.06:
            fail(f"Chart 25: {c} is {v / total25 * 100:.2f}% of Chart 26's total, printed {pct}%")
        if c in t20 and v < t20[c][1]:
            fail(f"Chart 25: {c} FY{span25[0]}-FY{span25[1]} is below Table 20's shorter total")
    print(f"  Chart 25: 15 countries, FY{span25[0]}-FY{span25[1]}; each printed percentage agrees with Chart 26's "
          f"total for those years ({total25:,}); the 15 are {sum(v for v, _ in c25.values()) / total25 * 100:.1f}% of it")
    return out


# --------------------------------------------------------------------------
# Part 3. Pending petitions by length of time pending
# --------------------------------------------------------------------------

def bucket_days(label):
    m = re.fullmatch(r"(\d+) or fewer days", label)
    if m:
        return 0, int(m.group(1))
    m = re.fullmatch(r"(\d+) - (\d+) days", label)
    if m:
        return int(m.group(1)), int(m.group(2))
    m = re.fullmatch(r"(\d+) or more days", label)
    if m:
        return int(m.group(1)), None
    raise SystemExit(f"FAIL: unreadable length-of-time label {label!r}")


def pending_detail(petition_rows, first_pending):
    print("\nCHECK 10  pending by length of time pending: buckets add to the printed total; the total against the\n"
          "          quarterly report (the edition for the same quarter, and the row kept, which may be a later revision)")
    pend = {(r[1], r[2]): r[5][3] for r in petition_rows if r[0] == "quarter"}
    out = []
    for fy, q, rel in CONGRESSIONAL:
        path = RAW / rel
        if not path.is_file():
            raise SystemExit(f"FAIL: missing {path}")
        if path.suffix.lower() == ".csv":
            rows = csv_rows(path)
        else:
            hits = [rows for name, rows in xlsx_sheets(path) if "pending" in name.lower()]
            if len(hits) != 1:
                raise SystemExit(f"FAIL: {rel}: expected one Pending sheet")
            rows = hits[0]
        rows = [r for r in rows if r]
        head = next((i for i, r in enumerate(rows) if str(r[0]) == "Length of Time Pending"), None)
        if head is None or "Special Immigrant" not in " ".join(str(c) for r in rows[:head] for c in r):
            raise SystemExit(f"FAIL: {rel}: no 'Length of Time Pending' table for special immigrant petitions")
        asof = next((str(r[0]) for r in rows[:head] if str(r[0]).startswith("As of ")), None)
        as_of = datetime.strptime(asof[6:].strip(), "%B %d, %Y").date()
        if as_of != quarter_dates(fy, q)[1]:
            fail(f"{rel}: dated {as_of}, expected the end of FY{fy} Q{q}")
        total, buckets = None, []
        for r in rows[head + 1:]:
            label = re.sub(r"\s+", " ", str(r[0])).strip()
            if label.startswith("Note"):
                break
            v = value(r[1] if len(r) > 1 else None, f"{rel}, row {label!r}")
            if label.upper() == "TOTAL":
                total = v
            else:
                buckets.append((label, v))
        if total is None or not buckets:
            raise SystemExit(f"FAIL: {rel}: no TOTAL or no buckets")
        out.append((as_of, fy, q, "total", "TOTAL", None, None, total, rel))
        prev_hi = -1
        for label, v in buckets:
            lo, hi = bucket_days(label)
            if lo != prev_hi + 1 and not (prev_hi == -1 and lo == 0):
                fail(f"{rel}: bucket {label!r} does not follow the one before it")
            prev_hi = hi if hi is not None else 10 ** 9
            out.append((as_of, fy, q, "bucket", label, lo, hi, v, rel))
        withheld = [label for label, v in buckets if v == WITHHELD]
        if withheld or total == WITHHELD:
            print(f"  FY{fy} Q{q}: withheld cells {withheld}; sum not checked")
            continue
        s = sum(v for _l, v in buckets)
        if s != total:
            fail(f"{rel}: buckets add to {s:,}, the printed TOTAL is {total:,}")
        kept, same = pend.get((fy, q)), first_pending.get((fy, q))
        over = buckets[-1]
        print(f"  {as_of}  total {total:>6,}  {len(buckets)} buckets add up  same-quarter edition {n(same):>6} "
              f"({total - same if same is not None else 0:+,})  row kept {n(kept):>6} ({total - kept if kept is not None else 0:+,})  "
              f"{over[0]}: {over[1]:,} ({over[1] / total * 100:.0f}%)")
        if same is not None and abs(total - same) > 0.05 * same:
            fail(f"FY{fy} Q{q}: congressional total {total:,} is more than 5% from the quarterly report's {same:,}")
    return out


# --------------------------------------------------------------------------

def write(name, header, rows):
    path = OUT / name
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)
    print(f"  wrote {path.relative_to(ROOT).as_posix()}: {len(rows)} rows")


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    rows, first_pending = petitions()
    compare_green_cards(rows)
    countries = by_country(rows)
    detail = pending_detail(rows, first_pending)

    print()
    if FAILS:
        print(f"{len(FAILS)} check(s) failed; nothing written:")
        for f in FAILS:
            print(f"  - {f}")
        return 1

    out_rows = []
    for kind, fy, q, start, end, vals, ci, note in rows:
        cells = ["" if v == WITHHELD else v for v in vals]
        withheld = ";".join(m for m, v in zip(MEASURES, vals) if v == WITHHELD)
        out_rows.append([kind, fy, "" if q is None else q, start.isoformat(), end.isoformat(), *cells, withheld,
                         EDITIONS[ci][0], EDITIONS[ci][3], note])
    write("uscis_sij_petitions.csv",
          ["period_type", "fiscal_year", "quarter", "period_start", "period_end", *MEASURES, "withheld",
           "edition", "source_file", "note"], out_rows)
    write("uscis_sij_petitions_by_country.csv",
          ["period", "first_fiscal_year", "last_fiscal_year", "level", "country", "petitions_received",
           "pct_of_total_printed", "table", "page", "source_file", "note"],
          sorted(countries, key=lambda r: (r[7], r[1], r[2], -r[5])))
    write("uscis_sij_pending_detail.csv",
          ["as_of", "fiscal_year", "quarter", "row_type", "length_of_time_pending", "days_min", "days_max",
           "petitions", "source_file"],
          [[a.isoformat(), fy, q, kind, label, "" if lo is None else lo, "" if hi is None else hi,
            "" if v == WITHHELD else v, rel] for a, fy, q, kind, label, lo, hi, v, rel in detail])

    last_q = [r for r in rows if r[0] == "quarter"][-1]
    last_y = [r for r in rows if r[0] == "fiscal_year"][-1]
    print(f"\nLatest: {n(last_q[5][3])} petitions pending on {last_q[4]} (FY{last_q[1]} Q{last_q[2]}); "
          f"FY{last_y[1]}: {n(last_y[5][0])} received, {n(last_y[5][1])} approved, {n(last_y[5][2])} denied.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
