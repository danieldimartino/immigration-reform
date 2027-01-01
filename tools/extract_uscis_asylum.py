"""Affirmative asylum at USCIS: applications received, completed and pending.

One-time reader (rerun when the archive gains a newer quarterly report). It reads
files already held verbatim under data/raw, exactly as INS, USCIS and DHS
published them, and writes two files to data/history. Nothing is downloaded.

Run:  python tools/extract_uscis_asylum.py        (several minutes: about 100 PDFs)
The files are written only if every check passes; otherwise the exit code is 1.


What is counted

"Affirmative" asylum is asylum asked for by filing Form I-589 with a USCIS
asylum office by someone who is not in removal proceedings. Asylum asked for
as a defence in immigration court ("defensive") is not here; neither are
credible-fear screenings at the border. The unit throughout is the application
(USCIS says "case"): one application can cover a principal applicant plus a
spouse and children, so these are not counts of people.

An asylum officer can approve an application (grant asylum), deny it (only when
the applicant still has lawful status), refer it to an immigration judge (the
usual outcome when asylum is not granted: the case continues in court, and is
then counted in the courts' figures), or close it without a decision on the
merits.


The two files

    uscis_affirmative_asylum.csv      one row per series, period
    series, period_type, fiscal_year, fiscal_quarter, month, period_end,
    received, reopened, completed, approved, denied, referred, referred_interviewed,
    referred_filing_deadline, referred_uninterviewed, denied_or_referred, closed,
    dismissed_no_fingerprints, revoked, terminated, adjudicated, pending_end,
    unit, rounding, source_file, source_detail, note

    period_type     month, quarter, fiscal_year, or transition_quarter (July-September 1976).
    month           calendar month, YYYY-MM, on month rows.
    period_end      last day of the period. Fiscal years end September 30 (June 30 before 1977).
    received        new applications received in the period (see the series notes).
    reopened        applications reopened (monthly series only; not part of `received`).
    completed       all completions in the period, where the source prints a total.
    approved        asylum granted.
    denied          denied, where the source counts denials apart from referrals.
    referred        referred to an immigration judge, where the source prints one figure.
    referred_...    the three kinds of referral the monthly series prints.
    denied_or_referred  where the source prints denials and referrals as one figure.
    closed          administratively closed (no-shows, withdrawals, no jurisdiction...).
    terminated      "asylum terminated", printed by one series; "*" is USCIS's mark for 1 to 9.
    adjudicated     decided after interview: approved + denied + referred after interview
                    (+ referred for missing the one-year filing deadline).
    pending_end     applications with no decision at the end of the period.
    An empty cell means the source does not print the figure. It never means zero.

    uscis_affirmative_asylum_by_nationality.csv      one row per fiscal year, nationality
    fiscal_year, nationality, level, cases_filed, cases_granted, cases_denied,
    cases_referred, cases_closed, cases_filed_still_pending, pending_as_of,
    rounding, source_file


The series (keep them apart: they are different reports with different rules)

  yearbook_cases      Yearbook of Immigration Statistics 2004, Table 16, fiscal years
                      1973-2004. "Received" includes reopened cases from 1992 on.
  yearbook_pending    Cases pending at the end of fiscal years 1995-1999, from the "All
                      nationalities" line of the yearbooks' asylum-by-nationality table
                      (1996, 1998 and 1999 editions) and from the footnote of the 1996 and
                      1998 tables that quotes the previous year's count.
  asylum_office_workload   The Asylum Division's monthly "Affirmative Asylum Statistics"
                      PDFs, February 2010 to September 2019 (April-June 2011 are not in the
                      archive). Each month is read twice: from the totals of the detail
                      pages (applications filed, cases completed, applications pending),
                      which is what is kept, and from the summary page.
  all_forms_quarterly "Number of Service-wide Forms" quarterly reports, fiscal 2013 Q1 to
                      the newest quarter. Through fiscal 2020 each fourth-quarter edition
                      restates the year's four quarters, and that restatement is what is
                      kept; from fiscal 2021 each edition prints its own quarter and the
                      year to date. Through fiscal 2019 "denied" leaves out referrals to an
                      immigration judge; from fiscal 2020 it includes them. Total
                      completions (which add closed cases) are printed from fiscal 2021.
  asylum_division_monthly  "Asylum Division Monthly Statistics Report" workbooks: fiscal
                      2022, fiscal 2023 and October-December 2024. The fiscal 2024 workbook
                      is not in the archive.
  ohss_asylum_workload     DHS Office of Homeland Security Statistics, "USCIS Asylum
                      Workload", fiscal 2014-2024, every cell rounded to the nearest 10.
                      Filed by filing date, outcomes by decision date. It prints no
                      year-end backlog; its pending column is a snapshot (see below).


Caveats

  - No series spans the whole period and they do not agree where they overlap; the run
    prints every overlap. The quarterly report is a snapshot taken a few weeks after the
    quarter and is never revised, while USCIS was months behind in entering new
    applications in fiscal 2022: that year it shows 195,279 received where the later
    monthly workbook shows 240,617 and OHSS 245,230.
  - Fiscal 2005-2009 has no received, completed or pending count in the archive, and
    October 2009-January 2010 has none either.
  - Pending is a count taken at one moment. USCIS says of the quarterly report that
    pending "cannot be calculated using data from previous reporting periods"; CHECK 6
    measures how far it is from last period's pending + received - completed.
  - In the quarterly report, pending at June and September 2013 (64,359 and 92,122)
    and the fiscal 2014 restatement of December 2013 and March 2014 (26,942 and 29,494,
    where the earlier editions printed 38,892 and 45,193) disagree with the monthly
    series, which prints 26,386, 32,560, 38,892 and 45,193 for the same four dates and
    rises steadily. December 2016 is 233,433 in the quarterly report and 223,433 in the
    monthly series. All are kept as printed and the note column says so. For the
    backlog before October 2019 the monthly series is the steadier of the two.
  - In the monthly series the summary page and the detail pages of the same file often
    differ by a few dozen in cases completed and cases closed (58 of 113 months). The
    detail pages are kept and the note column gives the summary page's figures. In
    February and October 2012 the total line of the applications-filed page prints
    received and reopened in the other order; they are read as on the summary page.
  - The monthly series was published a few weeks after each month and never revised.
    For January-September 2019 the quarterly report's year-end restatement shows more
    applications received than the monthly files (73,323 against 59,410).
  - The OHSS pending column counts, of the cases filed in a fiscal year, those still
    undecided on one later date (January 31, 2025 in the newest edition). It is in the
    nationality file and in the note of the yearly rows, never in pending_end.
  - The monthly workbook prints the months that have not happened yet as 0; they are
    not read.
"""
from __future__ import annotations

import calendar
import csv
import io
import re
import sys
import zipfile
from pathlib import Path

import openpyxl
import pdfplumber

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "history"
MANIFEST = ROOT / "data" / "catalog" / "uscis_data_library_manifest_2026-12-07.csv"

sys.path.insert(0, str(Path(__file__).resolve().parent))
from extract_lpr_classes_history import xls_sheets  # noqa: E402  (old binary .xls reader)

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except AttributeError:
    pass

COLUMNS = ["series", "period_type", "fiscal_year", "fiscal_quarter", "month", "period_end",
           "received", "reopened", "completed", "approved", "denied", "referred",
           "referred_interviewed", "referred_filing_deadline", "referred_uninterviewed",
           "denied_or_referred", "closed", "dismissed_no_fingerprints", "revoked", "terminated",
           "adjudicated", "pending_end", "unit", "rounding", "source_file", "source_detail", "note"]
COUNTS = COLUMNS[6:22]
NAT_COLUMNS = ["fiscal_year", "nationality", "level", "cases_filed", "cases_granted", "cases_denied",
               "cases_referred", "cases_closed", "cases_filed_still_pending", "pending_as_of",
               "rounding", "source_file"]

UNIT = "applications (cases); one can cover a principal applicant and family members"
MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september",
          "october", "november", "december"]
FY_MONTHS = MONTHS[9:] + MONTHS[:9]              # October ... September

failures: list[str] = []


def fail(msg):
    failures.append(msg)
    print("  FAIL:", msg)


def die(msg):
    raise SystemExit("FAIL: " + msg)


def fmt(n):
    return "" if n is None or n == "" else (f"{n:,}" if isinstance(n, int) else str(n))


def month_end(y, m):
    return f"{y:04d}-{m:02d}-{calendar.monthrange(y, m)[1]:02d}"


def quarter_end(fy, q):
    return [month_end(fy - 1, 12), month_end(fy, 3), month_end(fy, 6), month_end(fy, 9)][q - 1]


def fy_of(y, m):
    """(fiscal year, quarter) of a calendar month, for fiscal years starting in October."""
    return (y + 1 if m >= 10 else y), ((m - 10) % 12) // 3 + 1


def row(series, period_type, fiscal_year, period_end, source_file, **kw):
    r = dict.fromkeys(COLUMNS, "")
    r.update(series=series, period_type=period_type, fiscal_year=fiscal_year, period_end=period_end,
             unit=UNIT, source_file=source_file)
    for k, v in kw.items():
        if k not in r:
            die(f"unknown column {k}")
        r[k] = "" if v is None else v
    return r


def to_int(tok):
    """An integer cell; None for an empty or not-applicable cell."""
    if tok is None:
        return None
    if isinstance(tok, bool):
        die(f"unexpected cell {tok!r}")
    if isinstance(tok, (int, float)):
        if tok != int(tok):
            die(f"fractional count {tok!r}")
        return int(tok)
    s = str(tok).strip()
    if s in ("", "N/A", "NA", "na"):
        return None
    s2 = re.sub(r"[,\s]", "", s)
    if not re.fullmatch(r"-?\d+", s2):
        die(f"unreadable number {tok!r}")
    return int(s2)


def squash(v):
    if isinstance(v, float) and v == int(v):
        v = int(v)                                   # 2004.0 in a spreadsheet cell is 2004
    return re.sub(r"\s+", " ", "" if v is None else str(v)).strip()


def csv_rows(path):
    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1252")
    return list(csv.reader(io.StringIO(text)))


def xlsx_rows(path, sheet=None, max_row=400):
    """Rows of one sheet (first sheet, or the one whose name matches `sheet`)."""
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    names = [ws.title for ws in wb.worksheets]
    if sheet is None:
        ws = wb.worksheets[0]
    else:
        hits = [ws for ws in wb.worksheets if re.search(sheet, ws.title, re.I)]
        if len(hits) != 1:
            die(f"{path.name}: {len(hits)} sheets match {sheet!r} among {names}")
        ws = hits[0]
    rows = [tuple(r) for r in ws.iter_rows(values_only=True, max_row=max_row)]
    wb.close()
    return ws.title, rows


# --------------------------------------------------------------------------
# Part 1. The quarterly "all forms" report: the I-589 line
# --------------------------------------------------------------------------

# (fiscal year, quarter of the edition, path under data/raw/uscis). Editions before the
# fourth quarter of fiscal 2013 print monthly receipts only and are not read. Fiscal 2015
# Q1-Q3 are not in the archive; the Q4 edition restates them.
ALL_FORMS_OLD = [   # four quarters side by side: received, approved, denied, pending; then year to date
    (2013, 4, "data/AllForm-2013Q4.csv"),
    (2014, 1, "data/allformtypes_performancedata_fy2014_qtr1.csv"),
    (2014, 2, "data/allformtypes_performancedata_fy2014_qtr2.csv"),
    (2014, 3, "data/all_forms_performancedata_fy2014_qtr3.csv"),
    (2014, 4, "data/all_forms_performancedata_fy2014_qtr4.pdf"),
    (2015, 4, "data/all_forms_performancedata_fy2015_qtr4.csv"),
    (2016, 1, "data/all_forms_performancedata_fy2016_qtr1.csv"),
    (2016, 2, "data/all_forms_performancedata_fy2016_qtr2.csv"),
    (2016, 3, "data/all_forms_performancedata_fy2016_qtr3.csv"),
    (2016, 4, "data/all_forms_performancedata_fy2016_qtr4.csv"),
    (2017, 1, "data/ECN_1893_-_Quarterly_-_All_Forms_FY17Q1_Final.csv"),
    (2017, 2, "data/Quarterly_All_Forms_FY17Q2_Final.csv"),
    (2017, 3, "data/Quarterly_All_Forms_FY17Q3.csv"),
    (2017, 4, "data/Quarterly_All_Forms_FY17Q4.csv"),
    (2018, 1, "data/Quarterly_All_Forms_FY18Q1.csv"),
    (2018, 2, "data/Quarterly_All_Forms_FY18Q2.csv"),
    (2018, 3, "data/Quarterly_All_Forms_FY18Q3.csv"),
    (2018, 4, "data/Quarterly_All_Forms_FY18Q4.csv"),
    (2019, 1, "data/Quarterly_All_Forms_FY19Q1.csv"),
    (2019, 2, "data/Quarterly_All_Forms_FY19Q2.csv"),
    (2019, 3, "data/Quarterly_All_Forms_FY19Q3.pdf"),
    (2019, 4, "reports/Quarterly_All_Forms_FY2019Q4.pdf"),
    (2020, 1, "data/Quarterly_All_Forms_FY2020Q1.pdf"),
    (2020, 2, "data/Quarterly_All_Forms_FY2020Q2.pdf"),
    (2020, 3, "reports/Quarterly_All_Forms_FY2020Q3.pdf"),
    (2020, 4, "reports/Quarterly_All_Forms_FY2020Q4.pdf"),
]
ALL_FORMS_NEW = [   # one quarter: received, approved, denied, total completions, pending; then year to date
    (2021, 1, "reports/Quarterly_All_Forms_FY2021Q1.pdf"),
    (2021, 2, "reports/Quarterly_All_Forms_FY2021Q2.pdf"),
    (2021, 3, "data/Quarterly_All_Forms_FY2021Q3.pdf"),
    (2021, 4, "reports/Quarterly_All_Forms_FY2021Q4.csv"),
    (2022, 1, "reports/Quarterly_All_Forms_FY2022_Q1.csv"),
    (2022, 2, "data/Quarterly_All_Forms_FY2022_Q2.csv"),
    (2022, 3, "data/Quarterly_All_Forms_FY2022_Q3.csv"),
    (2022, 4, "data/Quarterly_All_Forms_FY2022_Q4.csv"),
    (2023, 1, "data/Quarterly_All_Forms_FY2023_Q1.csv"),
    (2023, 2, "data/Quarterly_All_Forms_FY2023_Q2.csv"),
    (2023, 3, "data/quarterly_all_forms_fy2023_q3.csv"),
    (2023, 4, "reports/quarterly_all_forms_fy2023_q4.csv"),
    (2024, 1, "data/quarterly_all_forms_fy2024_q1.xlsx"),
    (2024, 2, "reports/quarterly_all_forms_fy2024_q2.xlsx"),
    (2024, 3, "data/quarterly_all_forms_fy2024_q3.xlsx"),
    (2024, 4, "data/quarterly_all_forms_fy2024_q4.xlsx"),
    (2025, 1, "data/quarterly_all_forms_fy2025_q1.xlsx"),
    (2025, 2, "data/quarterly_all_forms_fy2025_q2.xlsx"),
    (2025, 3, "data/quarterly_all_forms_fy2025_q3.xlsx"),
    (2025, 4, "data/quarterly_all_forms_fy2025_q4_v1.xlsx"),
    (2026, 1, "reports/quarterly_all_forms_fy2026_q1_v1.xlsx"),
    (2026, 2, "data/quarterly_all_forms_fy2026_q2_v1.xlsx"),
    (2026, 3, "data/quarterly_all_forms_fy2026_q3_v1.xlsx"),
]
# The fiscal 2016 first-quarter file is headed "Fiscal Year 2015 To-Date"; its figures are
# those the later fiscal 2016 editions print for the first quarter.
HEADER_YEAR_AS_PRINTED = {"data/all_forms_performancedata_fy2016_qtr1.csv": 2015}
# From the fiscal 2020 third-quarter edition the "denied" column includes referrals.
DENIED_INCLUDES_REFERRALS_FROM = (2020, 3)
FORM_CELL = re.compile(r"I-589\s*\d*")


def i589_tokens_table(rows, where):
    """Cells of the I-589 line after its description, and the text above the table."""
    for i, r in enumerate(rows):
        cells = [squash(c) for c in r]
        for k in (0, 1):
            if k < len(cells) and FORM_CELL.fullmatch(cells[k]):
                rest = [c for c in cells[k + 1:] if c != ""]
                if not rest or not re.search(r"asylum", rest[0], re.I):
                    die(f"{where}: I-589 line has no asylum description: {rest[:2]}")
                head = " ".join(squash(c) for rr in rows[:max(i, 1)][:12] for c in rr if squash(c))
                return rest[1:], head
    die(f"{where}: no I-589 line")


def i589_tokens_pdf(path, where):
    """The same from a PDF. Some PDFs split a number's first digit from the rest, so words
    on the line are rejoined by position: parts of one number touch, columns do not."""
    with pdfplumber.open(path) as pdf:
        head = (pdf.pages[0].extract_text() or "")[:700]
        for page in pdf.pages:
            words = page.extract_words(x_tolerance=1, y_tolerance=3)
            starts = [w for w in words if re.fullmatch(r"I-589\d*", w["text"])]
            for s in starts:
                line = sorted((w for w in words if abs(w["top"] - s["top"]) < 3), key=lambda w: w["x0"])
                merged = []
                for w in line:
                    if merged and w["x0"] - merged[-1][1] < 2.0:
                        merged[-1] = (merged[-1][0] + w["text"], w["x1"])
                    else:
                        merged.append((w["text"], w["x1"]))
                toks = [t for t, _ in merged]
                text = " ".join(toks)
                if not re.search(r"asylum", text, re.I) or re.search(r"except|provided", text, re.I):
                    continue
                last_word = max(i for i, t in enumerate(toks) if re.search(r"[A-Za-z]", t) and t != "N/A")
                return toks[last_word + 1:], squash(head)
    die(f"{where}: no I-589 line")


def i589_tokens(rel):
    path = RAW / "uscis" / rel
    if not path.exists():
        die(f"missing file {path}")
    if rel.endswith(".csv"):
        return i589_tokens_table(csv_rows(path), rel)
    if rel.endswith(".xlsx"):
        return i589_tokens_table(xlsx_rows(path, max_row=140)[1], rel)
    return i589_tokens_pdf(path, rel)


def read_all_forms():
    """{(fy, edition quarter): {'quarters': {q: (rec, app, den, comp, pend)}, 'ytd': (...), 'file': rel}}"""
    out = {}
    for fy, q, rel in ALL_FORMS_OLD:
        toks, head = i589_tokens(rel)
        nums = [to_int(t) for t in toks]
        # the year to date is two figures (received, approved); a few editions print all four
        if len(nums) not in (4 * q + 2, 4 * q + 4) or any(n is None for n in nums):
            die(f"{rel}: expected {4 * q + 2} or {4 * q + 4} figures on the I-589 line for quarter {q}, found {toks}")
        m = re.search(r"Fiscal Year (\d{4})", head)
        printed = int(m.group(1)) if m else None
        if printed != HEADER_YEAR_AS_PRINTED.get(rel, fy):
            die(f"{rel}: heading says fiscal year {printed}, expected {fy}")
        quarters = {k + 1: (nums[4 * k], nums[4 * k + 1], nums[4 * k + 2], None, nums[4 * k + 3]) for k in range(q)}
        ytd = nums[4 * q:]
        out[fy, q] = {"quarters": quarters, "ytd": (ytd[0], ytd[1], None, None, None), "file": rel}
    for fy, q, rel in ALL_FORMS_NEW:
        toks, head = i589_tokens(rel)
        if len(toks) not in (6, 11):
            die(f"{rel}: expected 6 or 11 cells on the I-589 line, found {toks}")
        nums = [to_int(t) for t in toks]
        m = re.search(r"Fiscal Year (\d{4}), Quarter (\d)", head)
        m2 = re.search(r"Fi+scal Year (\d{4}) (1st|2nd|3rd|4th) Quarter", head)     # one PDF doubles letters
        if m:
            got = (int(m.group(1)), int(m.group(2)))
        elif m2:
            got = (int(m2.group(1)), int(m2.group(2)[0]))
        else:
            m = re.search(r"([A-Z][a-z]+) (\d{1,2}), (\d{4})\s*-\s*([A-Z][a-z]+) (\d{1,2}), (\d{4})", head)
            if not m:
                die(f"{rel}: no period in the heading: {head[:200]!r}")
            got = fy_of(int(m.group(6)), MONTHS.index(m.group(4).lower()) + 1)
        if got != (fy, q):
            die(f"{rel}: heading says fiscal {got[0]} quarter {got[1]}, expected {fy} Q{q}")
        if any(n is None for n in nums[:5]):
            die(f"{rel}: empty figure on the I-589 line: {toks}")
        ytd = tuple(nums[6:11]) if len(nums) == 11 else None
        if ytd is None and q != 1:
            die(f"{rel}: no year-to-date figures in a quarter {q} edition")
        out[fy, q] = {"quarters": {q: tuple(nums[:5])}, "ytd": ytd or tuple(nums[:5]), "file": rel}
    return out


def all_forms_rows(editions):
    rows, notes = [], []
    S = "all_forms_quarterly"
    names = ("received", "approved", "denied", "completed", "pending")
    new_names = ("received", "approved", "denied or referred", "completed")
    print("\nCHECK 1  quarterly all-forms report: quarters against the printed year to date, and editions against each other")
    # fiscal 2013-2020: the fourth-quarter edition restates all four quarters
    for fy in sorted({f for f, _, _ in ALL_FORMS_OLD}):
        final = editions[fy, 4]
        src = "uscis/" + final["file"]
        incl = (fy, 4) >= DENIED_INCLUDES_REFERRALS_FROM
        for q in range(1, 5):
            rec, app, den, _, pend = final["quarters"][q]
            diffs = []
            for eq in range(q, 4):
                e = editions.get((fy, eq))
                if e is None:
                    continue
                old = e["quarters"][q]
                changed = [f"{n} {fmt(o)}" for n, o, new in zip(names, old, final["quarters"][q])
                           if o is not None and o != new]
                if changed:
                    diffs.append(f"the Q{eq} edition printed " + ", ".join(changed))
            note = "; ".join(diffs)
            if not incl:
                note = ("denied leaves out referrals to an immigration judge" + ("; " + note if note else ""))
            if diffs:
                notes.append(f"  FY{fy} Q{q}: {'; '.join(diffs)}")
            kw = dict(fiscal_quarter=q, received=rec, approved=app, pending_end=pend,
                      source_detail="I-589 line, fourth-quarter edition", note=note)
            kw["denied_or_referred" if incl else "denied"] = den
            rows.append(row(S, "quarter", fy, quarter_end(fy, q), src, **kw))
        yr, ya = final["ytd"][:2]
        sr = sum(final["quarters"][q][0] for q in range(1, 5))
        sa = sum(final["quarters"][q][1] for q in range(1, 5))
        ok = (sr, sa) == (yr, ya)
        print(f"  FY{fy}: four quarters sum to received {sr:,}, approved {sa:,}; year to date printed {yr:,}, {ya:,}"
              f"  {'ok' if ok else 'DIFFERENT'}")
        if not ok and (abs(sr - yr) > 0.02 * yr or abs(sa - ya) > 0.02 * max(ya, 1)):
            fail(f"all-forms FY{fy}: quarters and year to date differ by more than 2%")
        rows.append(row(S, "fiscal_year", fy, quarter_end(fy, 4), src, received=yr, approved=ya,
                        source_detail="I-589 line, year to date in the fourth-quarter edition",
                        note="" if ok else f"the four quarters printed beside it sum to received {sr:,}, approved {sa:,}"))
    # fiscal 2021 on: each edition prints its own quarter and the year to date
    for fy in sorted({f for f, _, _ in ALL_FORMS_NEW}):
        have = [q for q in range(1, 5) if (fy, q) in editions]
        for q in have:
            e = editions[fy, q]
            rec, app, den, comp, pend = e["quarters"][q]
            note = ""
            if q > 1 and (fy, q - 1) in editions:
                prev, cur = editions[fy, q - 1]["ytd"], e["ytd"]
                implied = [c - p for c, p in zip(cur[:4], prev[:4])]
                if implied != [rec, app, den, comp]:
                    d = [f"{n} {i - v:+,}" for n, i, v in zip(new_names, implied, (rec, app, den, comp)) if i != v]
                    note = "the year to date in this edition revises earlier quarters by " + ", ".join(d)
                    notes.append(f"  FY{fy} Q{q}: {note}")
            rows.append(row(S, "quarter", fy, quarter_end(fy, q), "uscis/" + e["file"], fiscal_quarter=q,
                            received=rec, approved=app, denied_or_referred=den, completed=comp,
                            pending_end=pend, source_detail="I-589 line, quarter columns", note=note))
        if 4 in have:
            e = editions[fy, 4]
            yr, ya, yd, yc, yp = e["ytd"]
            sums = [sum(editions[fy, q]["quarters"][q][k] for q in have) for k in range(4)] if len(have) == 4 else None
            note = ""
            if sums and sums != [yr, ya, yd, yc]:
                note = ("the four quarterly editions sum to received {:,}, approved {:,}, denied or referred {:,}, "
                        "completed {:,}".format(*sums))
            print(f"  FY{fy}: year to date received {yr:,}, completed {yc:,}, pending {yp:,}; "
                  + (f"four editions sum to received {sums[0]:,}, completed {sums[3]:,}" if sums else "not all four editions held"))
            if sums and abs(sums[0] - yr) > 0.25 * yr:
                fail(f"all-forms FY{fy}: quarterly editions and year to date differ by more than 25% in received")
            if yp != e["quarters"][4][4]:
                fail(f"all-forms FY{fy}: year-to-date pending differs from fourth-quarter pending")
            rows.append(row(S, "fiscal_year", fy, quarter_end(fy, 4), "uscis/" + e["file"], received=yr, approved=ya,
                            denied_or_referred=yd, completed=yc, pending_end=yp,
                            source_detail="I-589 line, fiscal year to date columns", note=note))
        else:
            e = editions[fy, max(have)]
            print(f"  FY{fy}: newest edition is Q{max(have)}; year to date received {e['ytd'][0]:,}, "
                  f"completed {fmt(e['ytd'][3])}, pending {fmt(e['ytd'][4])} (no fiscal-year row written)")
    print(f"  editions that disagree with the figure kept ({len(notes)} quarters; all are in the note column):")
    for n in notes:
        print("  " + n[:230])
    return rows


# --------------------------------------------------------------------------
# Part 2. Monthly "Affirmative Asylum Statistics" PDFs, February 2010 - September 2019
# --------------------------------------------------------------------------

PAGE_KINDS = [("workload", r"ASYLUM OFFICE WORKLOAD"), ("filed", r"ASYLUM APPLICATIONS FILED"),
              ("completed", r"ASYLUM CASES COMPLETED"), ("pending", r"ASYLUM APPLICATIONS PENDING")]
MONTH_YEAR = re.compile(r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?,?\s+(\d{4})\b", re.I)
EXPECTED_MONTHS = {(y, m) for y in range(2010, 2020) for m in range(1, 13)
                   if (2010, 2) <= (y, m) <= (2019, 9)} - {(2011, 4), (2011, 5), (2011, 6)}
NUM = re.compile(r"-?[\d,]*\d[\d,]*")
WORKLOAD_LABELS = [   # (key, label as printed, section it must follow)
    ("filed", "applications filed", None), ("received", "received", "applications filed"),
    ("reopened", "reopened", "applications filed"), ("adjudicated", "cases adjudicated", None),
    ("approved", "approvals", "cases adjudicated"), ("denied", "denials", "cases adjudicated"),
    ("ref_int", "referrals (interviewed cases)", "cases adjudicated"),
    ("ref_fd", "filing deadline referrals", "cases adjudicated"),
    ("completed", "cases completed", None), ("ref_unint", "referrals (uninterviewed cases)", "cases completed"),
    ("dismissed", "dismissals (no fingerprints)", "cases completed"),
    ("closed", "administratively closed/no-show", "cases completed"),
    ("revoked", "revocations", "cases completed"), ("pending", "pending end of month", None),
]


def month_of(lines):
    """(year, month) printed under a page heading; in one file it runs on from the heading."""
    m = MONTH_YEAR.search(" ".join(lines[:4]))
    if not m:
        return None
    return int(m.group(2)), [full[:3] for full in MONTHS].index(m.group(1).lower()) + 1


def total_numbers(lines):
    """Integers on the first line that starts with Total (percentages dropped)."""
    for ln in lines:
        if re.match(r"total\b", ln, re.I):
            toks = [t for t in ln.split()[1:] if not t.endswith("%")]
            if all(NUM.fullmatch(t) for t in toks):
                return [to_int(t) for t in toks]
            return None
    return None


def workload_reading(lines):
    """Second reading: figures on the summary page, by label. None if any is missing."""
    got, section = {}, None
    for ln in lines:
        m = re.match(r"^(.*?)\s+(-?[\d,]*\d[\d,]*)(?:\s+-?\d+%)?$", ln)
        if not m:
            continue
        label = m.group(1).strip().lower()
        for key, want, after in WORKLOAD_LABELS:
            if label.startswith(want) and key not in got and (after is None or section == after):
                if key in ("received", "reopened") and label != want:
                    continue
                got[key] = to_int(m.group(2))
                if after is None:
                    section = want
                break
    return got if len(got) == len(WORKLOAD_LABELS) else None


def read_monthly():
    with open(MANIFEST, encoding="utf-8-sig", newline="") as f:
        files = [r for r in csv.DictReader(f)
                 if r["title"].startswith("Affirmative Asylum Statistics") and r["ext"] == "pdf"]
    files.sort(key=lambda r: (r["date_posted"], r["local_path"]))
    if len(files) < 70:
        die(f"only {len(files)} monthly asylum statistics PDFs listed in the manifest")
    readings = {}            # (year, month) -> list of readings, oldest file first
    for r in files:
        path = RAW / "uscis" / r["local_path"]
        if not path.exists():
            die(f"missing file {path}")
        with pdfplumber.open(path) as pdf:
            in_file = {}                      # month -> reading; the pages of a month are not always in order
            for pi, page in enumerate(pdf.pages, start=1):
                lines = [squash(ln) for ln in (page.extract_text() or "").splitlines() if squash(ln)]
                kind = at = None
                if any(re.match(r"LEADING NATIONALITIES", ln, re.I) for ln in lines[:4]):
                    continue                  # its second line reads "ASYLUM APPLICATIONS FILED"
                for i, ln in enumerate(lines[:5]):
                    for k, pat in PAGE_KINDS:
                        if re.match(pat, ln, re.I):
                            kind, at = k, i
                    if kind:
                        break
                if kind is None:
                    continue
                ym = month_of(lines[at:])
                if ym is None:
                    die(f"{r['local_path']} page {pi}: no month under the {kind} heading")
                current = in_file.setdefault(ym, {"ym": ym, "file": r["local_path"], "pages": {}})
                if kind == "workload":
                    if "workload" in current["pages"]:
                        die(f"{r['local_path']} page {pi}: second summary page for {ym}")
                    current["workload"] = workload_reading(lines[at + 1:])
                    current["pages"]["workload"] = pi
                    continue
                nums = total_numbers(lines[at + 1:])
                if nums is None:
                    # early 2018: the last columns of the completions table run on to a second
                    # page with no row labels; its first line of figures is the total line
                    tail = next((ln.split() for ln in lines[at + 1:] if re.fullmatch(r"[\d,]+( [\d,]+){0,3}", ln)), None)
                    if kind == "completed" and tail and len(current.get("completed", [])) + len(tail) == 9:
                        current["completed"] = current["completed"] + [to_int(t) for t in tail]
                        current["pages"]["completed_continued"] = pi
                    continue
                if kind in current and current[kind] != nums:
                    die(f"{r['local_path']} page {pi}: second {kind} total differs")
                current[kind] = nums
                current["pages"].setdefault(kind, pi)
            for ym, reading in in_file.items():
                readings.setdefault(ym, []).append(reading)
    return readings


def monthly_rows(readings):
    S = "asylum_office_workload"
    print("\nCHECK 2  monthly asylum statistics PDFs: coverage, identities inside each month, two readings")
    got = set(readings)
    if got != EXPECTED_MONTHS:
        fail(f"monthly PDFs: months missing {sorted(EXPECTED_MONTHS - got)}, unexpected {sorted(got - EXPECTED_MONTHS)}")
    print(f"  {len(got)} months, {min(got)[0]}-{min(got)[1]:02d} to {max(got)[0]}-{max(got)[1]:02d}; "
          "not in the archive: 2011-04, 2011-05, 2011-06")
    rows, agree, unread, differ, dup_same, dup_diff, swapped, split_off = [], 0, [], [], 0, [], [], []
    for ym in sorted(readings):
        y, m = ym
        lst = readings[ym]
        keep = lst[-1]                                   # newest file
        for part, n in (("filed", 3), ("completed", 9), ("pending", 1)):
            if part not in keep or len(keep[part]) < n:
                die(f"{keep['file']} {y}-{m:02d}: no total line on the {part} page")
        filed, rec, reop = keep["filed"][:3]
        comp, app, den, ri, rfd, ru, dis, clo, rev = keep["completed"][:9]
        pend = keep["pending"][0]
        w = keep.get("workload")
        adjudicated, page_notes = "", []
        if rec < reop:
            # the total line of the filed page prints the two figures in the other order
            if w is None or (w["received"], w["reopened"]) != (reop, rec):
                fail(f"{keep['file']} {y}-{m:02d}: received {rec} is below reopened {reop}")
            rec, reop = reop, rec
            swapped.append(f"{y}-{m:02d}")
            page_notes.append("the total line of the applications-filed page prints received and reopened in the "
                              "other order; read as on the summary page")
        if filed != rec + reop:
            fail(f"{keep['file']} {y}-{m:02d}: filed {filed} is not received {rec} + reopened {reop}")
        if comp != app + den + ri + rfd + ru + dis + clo + rev:
            fail(f"{keep['file']} {y}-{m:02d}: completed {comp} is not the sum of its eight parts")
        if len(keep["pending"]) == 3 and pend != keep["pending"][1] + keep["pending"][2]:
            split_off.append(f"{y}-{m:02d}")
        if min(filed, rec, reop, comp, app, den, ri, rfd, ru, dis, clo, rev, pend) < 0:
            fail(f"{keep['file']} {y}-{m:02d}: negative figure")
        first = dict(filed=filed, received=rec, reopened=reop, completed=comp, approved=app, denied=den,
                     ref_int=ri, ref_fd=rfd, ref_unint=ru, dismissed=dis, closed=clo, revoked=rev, pending=pend)
        if w is None or w["adjudicated"] != w["approved"] + w["denied"] + w["ref_int"] + w["ref_fd"]:
            unread.append(f"{y}-{m:02d}")
        else:
            bad = [f"{k} {w[k]:,} against {v:,}" for k, v in first.items() if w[k] != v]
            if bad:
                differ.append(f"{y}-{m:02d}: summary page prints " + ", ".join(bad))
                page_notes.append("the summary page of the same file prints " + ", ".join(bad))
                if any(abs(w[k] - first[k]) > 0.05 * first[k] for k in ("filed", "received", "completed", "pending")):
                    fail(f"{keep['file']} {y}-{m:02d}: summary page and detail pages far apart: {bad}")
            else:
                agree += 1
            if w["approved"] == app and w["denied"] == den and w["ref_int"] == ri and w["ref_fd"] == rfd:
                adjudicated = w["adjudicated"]
        notes = page_notes
        for other in lst[:-1]:
            same = all(other.get(p, [None])[:n] == keep[p][:n] for p, n in (("filed", 3), ("completed", 9), ("pending", 1)))
            if same:
                dup_same += 1
            else:
                dup_diff.append(f"{y}-{m:02d}")
                notes.append(f"the earlier file {other['file']} prints received {fmt(other['filed'][1])}, "
                             f"completed {fmt(other['completed'][0])}, pending {fmt(other['pending'][0])}")
        fy, q = fy_of(y, m)
        pages = keep["pages"]
        rows.append(row(S, "month", fy, month_end(y, m), "uscis/" + keep["file"], fiscal_quarter=q, month=f"{y}-{m:02d}",
                        received=rec, reopened=reop, completed=comp, approved=app, denied=den,
                        referred_interviewed=ri, referred_filing_deadline=rfd, referred_uninterviewed=ru,
                        closed=clo, dismissed_no_fingerprints=dis, revoked=rev, adjudicated=adjudicated,
                        pending_end=pend,
                        source_detail=f"pages {pages['filed']}, {pages['completed']}"
                                      + (f"-{pages['completed_continued']}" if "completed_continued" in pages else "")
                                      + f", {pages['pending']} (Total lines)",
                        note="; ".join(notes)))
    print("  every month: filed = received + reopened and completed = sum of its eight parts")
    print(f"  received and reopened printed in the other order on the detail page, set right from the summary page: "
          f"{', '.join(swapped) or 'none'}")
    print(f"  pending total differs from local office + circuit ride (the total is kept): {', '.join(split_off) or 'none'}")
    print(f"  summary page read and equal to the detail pages in every figure: {agree} of {len(rows)} months")
    print(f"  summary page read but different from the detail pages (detail pages kept; see the note column): {len(differ)}")
    for d in differ:
        print("    " + d)
    print(f"  summary page not readable as text (labels and figures out of step), detail pages used alone: "
          f"{', '.join(unread) or 'none'}")
    print(f"  months printed in two files: {dup_same + len(dup_diff)}; identical {dup_same}; different: {', '.join(dup_diff) or 'none'}")
    if len(unread) > 6:
        fail(f"{len(unread)} monthly summary pages unreadable")
    return rows


# --------------------------------------------------------------------------
# Part 3. Asylum Division Monthly Statistics Report workbooks
# --------------------------------------------------------------------------

# (path under data/raw/uscis, fiscal year, months of the fiscal year that had happened)
DIVISION_BOOKS = [("data/AsylumFiscalYear2022ToDateStats.xlsx", 2022, 12),
                  ("data/asylumfiscalyear2023todatestats_230930.xlsx", 2023, 12),
                  ("data/asylumfiscalyear2025todatestats_241231.xlsx", 2025, 3)]
OUTCOMES = {"grant": "approved", "deny/referral": "denied_or_referred", "admin close/dismissal": "closed",
            "asylum terminated": "terminated"}
# An older edition of July-September 2022, for the size of later revisions (CHECK 3).
FY22_Q4_CSV = "data/AsylumDivisionQuarterlyStatsFY22Q4_I589_Stats_revised_I589_FilingCompletionPending.csv"


def cell_value(v, where):
    """int, or '*' (USCIS's mark for a count of 1 to 9)."""
    if isinstance(v, str) and v.strip() == "*":
        return "*"
    n = to_int(v)
    if n is None:
        die(f"{where}: empty cell")
    return n


def division_sheet(path, pattern, fy, n_months, outcome=False):
    title, rows = xlsx_rows(path, sheet=pattern, max_row=160)
    where = f"{path.name} sheet {title}"
    head = " ".join(squash(c) for r in rows[:3] for c in r if c is not None)
    if f"FY{fy}" not in head or "I-589" not in head:
        die(f"{where}: heading is not I-589 for FY{fy}: {head[:120]!r}")
    hi = next(i for i, r in enumerate(rows) if squash(r[0]) == "Office")
    header = [squash(c).lower() for c in rows[hi]]
    cols = [header.index(mn) for mn in FY_MONTHS]
    ytd = header.index("ytd total") if "ytd total" in header else None
    out, offices = {}, []
    for r in rows[hi + 1:]:
        name = squash(r[0])
        if name == "Footnotes":
            break
        if not name or (outcome and name != "Total"):
            continue
        key = squash(r[1]).lower() if outcome else ""
        vals = [cell_value(r[c], where) for c in cols]
        if any(v != 0 for v in vals[n_months:]):
            die(f"{where}: figures printed for months that had not happened")
        entry = {"months": vals[:n_months], "ytd": cell_value(r[ytd], where) if ytd is not None else None}
        if name == "Total":
            if key in out:
                die(f"{where}: two Total lines for {key!r}")
            out[key] = entry
        else:
            offices.append(entry["months"])
    if "" not in out:
        die(f"{where}: no Total line")
    if not outcome:
        if len(offices) < 8:
            die(f"{where}: only {len(offices)} office lines")
        for k in range(n_months):
            if sum(o[k] for o in offices) != out[""]["months"][k]:
                fail(f"{where}: offices do not add up to the total in month {k + 1}")
    for key, e in out.items():
        if e["ytd"] is not None and "*" not in e["months"] and e["ytd"] != "*" and sum(e["months"]) != e["ytd"]:
            fail(f"{where}: months do not add up to the year-to-date total ({key or 'total'})")
    return title, out


def division_rows():
    S = "asylum_division_monthly"
    print("\nCHECK 3  Asylum Division monthly workbooks: offices and months add up; outcomes add up to completions")
    rows = []
    for rel, fy, n in DIVISION_BOOKS:
        path = RAW / "uscis" / rel
        if not path.exists():
            die(f"missing file {path}")
        t1, filing = division_sheet(path, r"I-589_Filing", fy, n)
        t2, compl = division_sheet(path, r"I-589_Completion", fy, n)
        t3, pend = division_sheet(path, r"I-589_Pending", fy, n)
        t4, outc = division_sheet(path, r"I-589_CaseOutcome", fy, n, outcome=True)
        unknown = set(outc) - set(OUTCOMES) - {""}
        if unknown:
            die(f"{rel}: unknown case outcomes {unknown}")
        if outc[""]["months"] != compl[""]["months"]:
            fail(f"{rel}: completions differ between the completion and case-outcome sheets")
        detail = f"sheets {t1}, {t2}, {t3}, {t4} (Total lines)"

        def parts(k):
            kw, known, starred = {}, 0, 0
            for label, col in OUTCOMES.items():
                if label in outc:
                    v = outc[label]["months"][k] if k is not None else outc[label]["ytd"]
                    kw[col] = v
                    if v == "*":
                        starred += 1
                    else:
                        known += v
            return kw, known, starred

        for k in range(n):
            mname = FY_MONTHS[k]
            m = MONTHS.index(mname) + 1
            y = fy - 1 if m >= 10 else fy
            kw, known, starred = parts(k)
            c = compl[""]["months"][k]
            gap = c - known
            if not (starred <= gap <= 9 * starred):
                fail(f"{rel} {y}-{m:02d}: outcomes sum to {known} with {starred} withheld, completions {c}")
            rows.append(row(S, "month", fy, month_end(y, m), "uscis/" + rel, fiscal_quarter=k // 3 + 1,
                            month=f"{y}-{m:02d}", received=filing[""]["months"][k], completed=c,
                            pending_end=pend[""]["months"][k], source_detail=detail, **kw))
        print(f"  FY{fy} ({n} months): received {filing['']['ytd']:,}, completed {compl['']['ytd']:,}, "
              f"pending at the end of the last month {pend['']['months'][-1]:,}")
        if n == 12:
            kw, known, starred = parts(None)
            c = compl[""]["ytd"]
            if not (starred <= c - known <= 9 * starred):
                fail(f"{rel}: yearly outcomes do not add up to completions")
            rows.append(row(S, "fiscal_year", fy, quarter_end(fy, 4), "uscis/" + rel, received=filing[""]["ytd"],
                            completed=c, pending_end=pend[""]["months"][-1], source_detail=detail,
                            note="YTD Total column; pending is the September month-end figure", **kw))
    # an older edition of the same months
    old = csv_rows(RAW / "uscis" / FY22_Q4_CSV)
    tot = next(r for r in old if r and r[0].strip() == "Total")
    o = [to_int(c) for c in tot[1:10]]
    new = {r["month"]: r for r in rows if r["fiscal_year"] == 2022 and r["period_type"] == "month"}
    print("  July-September 2022 in the edition posted January 2023 against the workbook queried July 2023 (kept):")
    for i, mm in enumerate(("2022-07", "2022-08", "2022-09")):
        r = new[mm]
        print(f"    {mm}: received {o[i]:,} -> {r['received']:,}; completed {o[3 + i]:,} -> {r['completed']:,}; "
              f"pending {o[6 + i]:,} -> {r['pending_end']:,}")
        r["note"] = (f"the edition posted January 2023 printed received {o[i]:,}, completed {o[3 + i]:,}, "
                     f"pending {o[6 + i]:,}")
    return rows


# --------------------------------------------------------------------------
# Part 4. OHSS "USCIS Asylum Workload" (rounded), with nationalities
# --------------------------------------------------------------------------

OHSS_BOOKS = [   # newest first; the older two are read only to compare
    "ohss/2026-08/2026_0805_ohss_asylum_workload_fy2014-fy2024.xlsx",
    "ohss/2026-07/2024_1002_ohss_asylum-workload_fy_2014-fy2023.xlsx",
    "ohss/2023-12/2023_0818_plcy_asylum-workload_fy_2014-fy2022.xlsx",
]
OHSS_FIELDS = [("filed", r"filed"), ("granted", r"granted"), ("denied", r"denied"), ("referred", r"referred"),
               ("closed", r"closed"), ("pending", r"pending as of")]
MONTH_DATE = re.compile(r"(January|February|March|April|May|June|July|August|September|October|November|December) (\d{1,2}), (\d{4})")


def ohss_cell(v):
    """int; 'D' where OHSS withheld the cell; None where it is empty."""
    return "D" if squash(v) == "D" else to_int(v)


def read_ohss(rel):
    path = RAW / rel
    if not path.exists():
        die(f"missing file {path}")
    title, rows = xlsx_rows(path, sheet=r"USCIS Asylum Workload", max_row=80)
    if "USCIS Asylum Workload" not in squash(rows[0][0]):
        die(f"{rel}: unexpected title {rows[0][0]!r}")

    def as_year(c):
        s = squash(c)
        s = s[:-2] if s.endswith(".0") else s
        return int(s) if re.fullmatch(r"(19|20)\d\d", s) else None

    yi = next(i for i, r in enumerate(rows) if sum(as_year(c) is not None for c in r) >= 5)
    ti = next(i for i, r in enumerate(rows) if squash(r[0]) == "Total")
    years = {as_year(c): k for k, c in enumerate(rows[yi]) if as_year(c) is not None}
    labels = [" ".join(squash(rows[i][k]) for i in range(yi + 1, ti) if k < len(rows[i])).lower()
              for k in range(len(rows[ti]))]
    as_of = None
    for fy, k in years.items():
        for j, (_, pat) in enumerate(OHSS_FIELDS):
            if not re.search(pat, labels[k + j]):
                die(f"{rel}: column {k + j} for {fy} is headed {labels[k + j]!r}, expected {pat!r}")
        m = MONTH_DATE.search(" ".join(squash(rows[i][k + 5]) for i in range(yi + 1, ti)))
        d = f"{int(m.group(3)):04d}-{MONTHS.index(m.group(1).lower()) + 1:02d}-{int(m.group(2)):02d}"
        if as_of not in (None, d):
            die(f"{rel}: two pending dates")
        as_of = d
    table = []
    for r in rows[ti:]:
        name = squash(r[0])
        if not name or re.match(r"(\d\s|notes?:|source)", name, re.I):
            break
        name = re.sub(r"(?<=[a-z])\d$", "", name)
        table.append((name, {fy: {f: ohss_cell(r[k + j]) for j, (f, _) in enumerate(OHSS_FIELDS)} for fy, k in years.items()}))
    notes = " ".join(squash(r[0]) for r in rows[ti + len(table):] if r and r[0])
    return {"file": rel, "years": sorted(years), "as_of": as_of, "table": table, "rounded": "nearest 10" in notes}


def ohss_rows():
    S = "ohss_asylum_workload"
    print("\nCHECK 4  OHSS asylum workload: nationalities against the total, and the three editions against each other")
    books = [read_ohss(rel) for rel in OHSS_BOOKS]
    new = books[0]
    if not new["rounded"] or any(v % 10 for _, yrs in new["table"] for x in yrs.values() for v in x.values()
                                 if isinstance(v, int)):
        die("newest OHSS workbook is not rounded to the nearest 10 throughout")
    total = dict(new["table"])["Total"]
    rows, nat, withheld = [], [], 0
    for fy in new["years"]:
        t = total[fy]
        if any(not isinstance(v, int) or v < 0 for v in t.values()):
            die(f"OHSS FY{fy}: empty, withheld or negative total")
        rows.append(row(S, "fiscal_year", fy, quarter_end(fy, 4), new["file"], received=t["filed"], approved=t["granted"],
                        denied=t["denied"], referred=t["referred"], closed=t["closed"], rounding="nearest 10",
                        source_detail="sheet USCIS Asylum Workload, Total line",
                        note=f"of the cases filed this year, {t['pending']:,} had no decision on {new['as_of']}; "
                             "completed = approved + denied + referred + closed (decision date)"))
        parts = [(n, v[fy]) for n, v in new["table"] if n != "Total"]
        for f, _ in OHSS_FIELDS:
            s = sum(v[f] for _, v in parts if isinstance(v[f], int))
            held = sum(v[f] == "D" for _, v in parts)
            withheld += held
            if not (-5 * (len(parts) + 1) <= t[f] - s <= 5 * (len(parts) + 1) + 10 * held):
                fail(f"OHSS FY{fy} {f}: nationalities sum to {s:,} with {held} withheld, total {t[f]:,}")
        for n, v in new["table"]:
            level = "total" if n == "Total" else ("other" if n.lower().startswith("all other") else "nationality")
            x = v[fy]
            nat.append({"fiscal_year": fy, "nationality": n, "level": level, "cases_filed": fmt_plain(x["filed"]),
                        "cases_granted": fmt_plain(x["granted"]), "cases_denied": fmt_plain(x["denied"]),
                        "cases_referred": fmt_plain(x["referred"]), "cases_closed": fmt_plain(x["closed"]),
                        "cases_filed_still_pending": fmt_plain(x["pending"]), "pending_as_of": new["as_of"],
                        "rounding": "nearest 10", "source_file": new["file"]})
    print(f"  newest edition: FY{new['years'][0]}-FY{new['years'][-1]}, {len(new['table']) - 1} nationality lines, "
          f"pending as of {new['as_of']}; nationalities add up to the total within rounding in every column; "
          f"cells withheld (D): {withheld}")
    print(f"  cases filed in FY{new['years'][0]}-FY{new['years'][-1]} with no decision on {new['as_of']}: "
          f"{sum(total[fy]['pending'] for fy in new['years']):,}")
    for old in books[1:]:
        ot = dict(old["table"])["Total"]
        worst = max(((abs(ot[fy][f] - total[fy][f]) / max(total[fy][f], 1), fy, f) for fy in old["years"]
                     for f in ("filed", "granted", "denied", "referred", "closed") if isinstance(ot[fy][f], int)),
                    default=None)
        fd = [f"FY{fy} {ot[fy]['filed']:,} -> {total[fy]['filed']:,}" for fy in old["years"][-3:]]
        print(f"  {old['file'].rsplit('/', 1)[-1]} (pending as of "
              f"{old['as_of']}): cases filed {'; '.join(fd)}; largest relative difference from the newest edition "
              f"{worst[0]:.1%} (FY{worst[1]} {worst[2]})")
    return rows, nat


def fmt_plain(v):
    return "" if v is None else v


# --------------------------------------------------------------------------
# Part 5. Yearbook of Immigration Statistics: fiscal years 1973-2004, and pending 1995-1999
# --------------------------------------------------------------------------

YB_FLOWS = ("2004/RFA_2004.zip", "Table16.xls", "1973-2004")
YB_FLOWS_OLD = ("2003/RFA2003.zip", "Table16.xls", "1973-2003")
YB_PENDING = [(1996, "1996-1999/statyearbk96_0.zip", "table29.xls"),
              (1998, "1996-1999/ois_1998yb_0.zip", "Table_29.xls"),
              (1999, "1996-1999/ois_1999yb_4_0.zip", "Table_27.xls")]


def yb_sheet(zip_rel, member, title_words):
    path = RAW / "ohss_yearbook" / zip_rel
    if not path.exists():
        die(f"missing file {path}")
    with zipfile.ZipFile(path) as zf:
        hits = [n for n in zf.namelist() if n.rsplit("/", 1)[-1].lower() == member.lower()]
        if len(hits) != 1:
            die(f"{zip_rel}: {len(hits)} members named {member}")
        sheets = xls_sheets(zf.read(hits[0]))
    good = [rows for _, rows in sheets
            if all(w.lower() in " ".join(squash(c) for r in rows[:6] for c in r if c is not None).lower()
                   for w in title_words)]
    if len(good) != 1:
        die(f"{zip_rel}/{member}: {len(good)} sheets titled with {title_words}")
    return good[0]


def yb_flow_table(zip_rel, member, span):
    rows = yb_sheet(zip_rel, member, ["asylum cases filed", "fiscal years", span])
    hdr = " ".join(squash(c) for r in rows[1:9] for c in r if c is not None).lower()
    for w in ("received", "completed", "approved", "denied", "adjudi"):
        if w not in hdr:
            die(f"{zip_rel}/{member}: no {w!r} column heading")
    years, blocks, tq, grand = {}, {}, None, None
    for r in rows:
        label = squash(r[0])
        if not re.match(r"\d{4}", label) or len(r) < 6:
            continue
        vals = [to_int(v) for v in r[1:6]]
        if any(v is None for v in vals):
            die(f"{zip_rel}/{member}: empty figure on the line {label!r}")
        if label == span:
            grand = vals
        elif re.fullmatch(r"\d{4}( \d)?", label):
            years[int(label[:4])] = vals
        elif re.match(r"1976,\s*TQ", label):
            tq = vals
        elif re.fullmatch(r"\d{4}-\d{2,4}", label):
            a = int(label[:4])
            b = label.split("-")[1]
            blocks[a, int(b) if len(b) == 4 else a // 100 * 100 + int(b)] = vals
    return years, blocks, tq, grand


def yearbook_rows():
    print("\nCHECK 5  yearbook Table 16 (fiscal years 1973-2004): blocks and the grand total; the 2003 edition; pending 1995-1999")
    years, blocks, tq, grand = yb_flow_table(*YB_FLOWS)
    src = f"ohss_yearbook/{YB_FLOWS[0]}/{YB_FLOWS[1]}"
    if sorted(years) != list(range(1973, 2005)) or tq is None or grand is None:
        die(f"{src}: years read {sorted(years)[:3]}...{sorted(years)[-3:]}, transition quarter {tq}, total {grand}")
    names = ("received", "completed", "approved", "denied", "adjudicated")
    bad = []
    for (a, b), vals in sorted(blocks.items()):
        s = [sum(years[y][k] for y in range(a, b + 1)) + (tq[k] if a <= 1976 <= b else 0) for k in range(5)]
        bad += [f"{a}-{b} {names[k]}: years sum to {s[k]:,}, printed {vals[k]:,}" for k in range(5) if s[k] != vals[k]]
    s = [sum(v[k] for v in years.values()) + tq[k] for k in range(5)]
    bad += [f"1973-2004 {names[k]}: years sum to {s[k]:,}, printed {grand[k]:,}" for k in range(5) if s[k] != grand[k]]
    print(f"  {len(years)} fiscal years and the 1976 transition quarter; {len(blocks)} five-year blocks and the grand total: "
          + ("all add up" if not bad else f"{len(bad)} do not add up as printed (kept as printed):"))
    for b in bad:
        print("    " + b)
    if len(bad) > 6:
        fail("yearbook Table 16: too many block totals do not add up")
    rows = []
    S = "yearbook_cases"

    def flow_row(fy, vals, period_type, end, note):
        rec, comp, app, den, adj = vals
        if min(vals) < 0:
            fail(f"yearbook FY{fy}: negative figure")
        return row(S, period_type, fy, end, src, received=rec, completed=comp, approved=app, denied=den,
                   adjudicated=adj, source_detail="Table 16", note=note)

    for fy in sorted(years):
        end = month_end(fy, 6) if fy <= 1976 else month_end(fy, 9)
        note = []
        if fy >= 1992:
            note.append("received includes reopened cases")
        if fy in (1982, 1983):
            note.append("estimated by INS (reporting procedures changed)")
        if fy >= 1995:
            note.append("denied leaves out cases referred to an immigration judge, which are in adjudicated and completed")
        rows.append(flow_row(fy, years[fy], "fiscal_year", end, "; ".join(note)))
        if fy == 1976:
            rows.append(flow_row(1976, tq, "transition_quarter", "1976-09-30", "July 1 to September 30, 1976"))
    oy, _, _, _ = yb_flow_table(*YB_FLOWS_OLD)
    changed = [f"FY{fy} {names[k]} {oy[fy][k]:,} -> {years[fy][k]:,}" for fy in sorted(oy) for k in range(5)
               if oy[fy][k] != years[fy][k]]
    print(f"  2003 edition against the 2004 edition, FY1973-2003: {len(changed)} figures differ"
          + (": " + "; ".join(changed[:8]) + (" ..." if len(changed) > 8 else "") if changed else ""))
    # pending at the end of the year
    S2 = "yearbook_pending"
    pend, quoted = {}, {}
    for ed, zip_rel, member in YB_PENDING:
        t = yb_sheet(zip_rel, member, ["asylum cases filed", "nationality", str(ed)])
        hdr = " ".join(squash(c) for r in t[1:6] for c in r if c is not None).lower()
        if hdr.count("pending") < 2:
            die(f"{zip_rel}/{member}: no pending columns")
        line = next(r for r in t if squash(r[0]).lower() == "all nationalities")
        filled = [v for v in line[1:] if v is not None and squash(v) != ""]
        nums = [to_int(filled[0]), to_int(filled[-1])]
        text = " ".join(squash(r[0]) for r in t[-12:] if r and r[0] is not None)
        m = re.search(r"lower than the ([\d,]+) reported at the end of fiscal year (\d{4})", text)
        if not m or int(m.group(2)) != ed - 1:
            die(f"{zip_rel}/{member}: footnote on the opening count not found")
        f = f"ohss_yearbook/{zip_rel}/{member}"
        pend[ed] = (nums[0], nums[-1], f)
        quoted[ed - 1] = (to_int(m.group(1)), f, ed)
    for fy in sorted(set(pend) | set(quoted)):
        if fy in pend:
            begin, end, f = pend[fy]
            note = f"pending at the start of the year, after corrections to the data base: {begin:,}"
            if fy in quoted and quoted[fy][0] != end:
                fail(f"yearbook pending FY{fy}: table says {end:,}, next edition's footnote {quoted[fy][0]:,}")
            rows.append(row(S2, "fiscal_year", fy, month_end(fy, 9), f, pending_end=end,
                            source_detail="All nationalities line, cases pending end of year", note=note))
        else:
            v, f, ed = quoted[fy]
            rows.append(row(S2, "fiscal_year", fy, month_end(fy, 9), f, pending_end=v,
                            source_detail=f"footnote 1 of the fiscal {ed} table",
                            note=f"quoted in the fiscal {ed} table; that year opened at {pend[ed][0]:,} after corrections"))
    print("  cases pending at the end of the fiscal year: "
          + "; ".join(f"FY{r['fiscal_year']} {r['pending_end']:,}" for r in rows if r["series"] == S2))
    if 1998 in quoted and 1998 in pend:
        print(f"  FY1998 year-end pending is printed twice (1998 table, 1999 footnote): {pend[1998][1]:,} and {quoted[1998][0]:,}")
    return rows


# --------------------------------------------------------------------------
# Checks across the whole file
# --------------------------------------------------------------------------

def num(r, k):
    v = r[k]
    return v if isinstance(v, int) else None


def check_pending_identity(rows):
    print("\nCHECK 6  pending against last period's pending + received (+ reopened) - completed")
    for series, ptype in (("asylum_office_workload", "month"), ("asylum_division_monthly", "month"),
                          ("all_forms_quarterly", "quarter")):
        rs = sorted((r for r in rows if r["series"] == series and r["period_type"] == ptype), key=lambda r: r["period_end"])
        gaps, jumps = [], []
        for a, b in zip(rs, rs[1:]):
            ya, ma = int(a["period_end"][:4]), int(a["period_end"][5:7])
            yb, mb = int(b["period_end"][:4]), int(b["period_end"][5:7])
            step = (yb - ya) * 12 + (mb - ma)
            if step != (1 if ptype == "month" else 3):
                continue
            pa, pb = num(a, "pending_end"), num(b, "pending_end")
            if pa is None or pb is None:
                continue
            ratio = pb / pa if pa else 0
            if not (0.5 <= ratio <= 2.0):
                jumps.append(f"{a['period_end']} {pa:,} -> {b['period_end']} {pb:,}")
            if num(b, "completed") is not None:
                expect = pa + num(b, "received") + (num(b, "reopened") or 0) - num(b, "completed")
                gaps.append((pb - expect, b["period_end"], pb))
        if gaps:
            rel = sorted(abs(g) / max(p, 1) for g, _, p in gaps)
            worst = max(gaps, key=lambda g: abs(g[0]))
            print(f"  {series}: {len(gaps)} consecutive periods with completions; gap median {rel[len(rel) // 2]:.2%} "
                  f"of pending, largest {worst[0]:+,} at {worst[1]} (pending {worst[2]:,}); "
                  f"within 2% in {sum(x <= 0.02 for x in rel)}, within 10% in {sum(x <= 0.10 for x in rel)}")
        else:
            print(f"  {series}: no consecutive periods with completions")
        known = {"all_forms_quarterly": 2}.get(series, 0)       # fiscal 2013: see the docstring
        print(f"    period-to-period changes of more than a factor of two: {len(jumps)}"
              + (" (" + "; ".join(jumps) + ")" if jumps else ""))
        if len(jumps) > known:
            fail(f"{series}: {len(jumps)} period-to-period pending changes beyond a factor of two (expected {known})")


def check_overlaps(rows):
    print("\nCHECK 7  where two series cover the same period (kept apart in the file; nothing is reconciled)")
    by = {}
    for r in rows:
        by.setdefault((r["series"], r["period_type"]), []).append(r)
    monthly = {r["month"]: r for r in by.get(("asylum_office_workload", "month"), [])}
    division = {r["month"]: r for r in by.get(("asylum_division_monthly", "month"), [])}
    quarters = {(r["fiscal_year"], r["fiscal_quarter"]): r for r in by.get(("all_forms_quarterly", "quarter"), [])}

    def quarter_from(months, fy, q):
        end = quarter_end(fy, q)
        y, m = int(end[:4]), int(end[5:7])
        keys = [f"{y}-{mm:02d}" for mm in (m - 2, m - 1, m)]
        if any(k not in months for k in keys):
            return None
        return (sum(months[k]["received"] for k in keys), sum(months[k]["reopened"] or 0 for k in keys),
                sum(months[k]["approved"] for k in keys), sum(months[k]["completed"] for k in keys),
                months[keys[-1]]["pending_end"])

    # the quarterly report's rows carry a note where another series is far from them
    for label, months in (("the monthly statistics", monthly), ("the monthly workbook, queried later,", division)):
        for (fy, q), r in sorted(quarters.items()):
            agg = quarter_from(months, fy, q)
            if agg is None:
                continue
            said = []
            if abs(r["received"] - agg[0]) > 0.05 * agg[0]:
                said.append(f"{label} sum to received {agg[0]:,} for this quarter".replace("workbook, queried later, sum", "workbook, queried later, sums"))
            if abs(r["pending_end"] - agg[4]) > 0.01 * agg[4]:
                said.append(f"{label} print{'' if 'statistics' in label else 's'} pending {agg[4]:,} for this date")
            if said:
                r["note"] = "; ".join(x for x in [r["note"]] + said if x)

    for name, months in (("monthly PDFs", monthly), ("monthly workbooks", division)):
        n = same_rec = same_pend = 0
        worst_rec = worst_pend = (0.0, "")
        lines = []
        for (fy, q), r in sorted(quarters.items()):
            agg = quarter_from(months, fy, q)
            if agg is None:
                continue
            n += 1
            rec, reop, app, comp, pend = agg
            dr, dp = r["received"] - rec, r["pending_end"] - pend
            same_rec += dr == 0
            same_pend += dp == 0
            worst_rec = max(worst_rec, (abs(dr) / max(rec, 1), f"FY{fy} Q{q}: quarterly report {r['received']:,}, {name} {rec:,}"))
            worst_pend = max(worst_pend, (abs(dp) / max(pend, 1), f"FY{fy} Q{q}: quarterly report {r['pending_end']:,}, {name} {pend:,}"))
            lines.append((fy, q, r["received"], rec, reop, r["pending_end"], pend))
        print(f"  quarterly report against the {name} summed to quarters: {n} quarters; received equal in {same_rec}, "
              f"pending equal in {same_pend}")
        if n:
            print(f"    largest difference in received {worst_rec[0]:.1%} ({worst_rec[1]}); in pending {worst_pend[0]:.1%} ({worst_pend[1]})")
            for fy, q, a, b, reop, c, d in lines:
                if abs(a - b) > 0.05 * b or abs(c - d) > 0.05 * d:
                    print(f"      FY{fy} Q{q}: received {a:,} vs {b:,} (+{reop:,} reopened); pending {c:,} vs {d:,}")
    fyrows = {(r["series"], r["fiscal_year"]): r for r in rows if r["period_type"] == "fiscal_year"}
    print("  fiscal-year received: quarterly report (year to date) / monthly workbook / OHSS (rounded)")
    for fy in range(2014, 2026):
        a, b, c = (fyrows.get((s, fy)) for s in ("all_forms_quarterly", "asylum_division_monthly", "ohss_asylum_workload"))
        if a or c:
            print(f"    FY{fy}: {fmt(a['received']) if a else '-':>9} / {fmt(b['received']) if b else '-':>9} / "
                  f"{fmt(c['received']) if c else '-':>9}")
    y04 = fyrows.get(("yearbook_cases", 2004))
    print(f"  no overlap between the yearbook series (ends FY2004: received {y04['received']:,}) and any later series")


def check_all(rows):
    print("\nCHECK 8  the whole file")
    keys = [(r["series"], r["period_type"], r["period_end"]) for r in rows]
    if len(set(keys)) != len(keys):
        fail("two rows for the same series, period type and period end")
    neg = [k for r, k in zip(rows, keys) for c in COUNTS if isinstance(r[c], int) and r[c] < 0]
    if neg:
        fail(f"negative counts in {neg[:3]}")
    empty = [k for r, k in zip(rows, keys) if all(r[c] == "" for c in COUNTS)]
    if empty or any(not r["source_file"] for r in rows):
        fail(f"rows with no figure or no source file: {empty[:3]}")
    missing = [r["source_file"] for r in rows
               if not (RAW / (r["source_file"].split(".zip/")[0] + ".zip" if ".zip/" in r["source_file"]
                              else r["source_file"])).exists()]
    if missing:
        fail(f"source files not under data/raw: {sorted(set(missing))[:3]}")
    print(f"  {len(rows)} rows; one row per series, period type and period end; no negative figure; every row has a "
          f"figure and a source file that exists; cells marked '*': {sum(r[c] == '*' for r in rows for c in COUNTS)}")
    print("  coverage by series:")
    for s in dict.fromkeys(r["series"] for r in rows):
        for pt in dict.fromkeys(r["period_type"] for r in rows if r["series"] == s):
            rs = [r for r in rows if r["series"] == s and r["period_type"] == pt]
            ends = sorted(r["period_end"] for r in rs)
            filled = [c for c in COUNTS if any(r[c] != "" for r in rs)]
            print(f"    {s:24s} {pt:18s} {len(rs):4d} rows  {ends[0]} to {ends[-1]}  [{', '.join(filled)}]")
    print("  gaps: fiscal 2005-2009 and October 2009-January 2010 (no series); April-June 2011 (monthly PDFs); "
          "fiscal 2020-2021 and fiscal 2024 have the quarterly report and OHSS only; after December 2024 the quarterly report only")


def headline(rows):
    print("\nHEADLINE FIGURES")
    q = sorted((r for r in rows if r["series"] == "all_forms_quarterly" and r["period_type"] == "quarter"),
               key=lambda r: r["period_end"])
    last = q[-1]
    peak = max(q, key=lambda r: r["pending_end"])
    print(f"  pending on {last['period_end']}: {last['pending_end']:,} (quarterly report, {last['source_file']})")
    print(f"  highest quarter-end pending in the quarterly report: {peak['pending_end']:,} on {peak['period_end']}")
    fy = [r for r in rows if r["series"] == "all_forms_quarterly" and r["period_type"] == "fiscal_year"][-1]
    print(f"  fiscal {fy['fiscal_year']} (latest full year): received {fy['received']:,}, completed {fy['completed']:,}, "
          f"approved {fy['approved']:,}, denied or referred {fy['denied_or_referred']:,}, pending at year end {fy['pending_end']:,}")
    m = sorted((r for r in rows if r["series"] == "asylum_office_workload"), key=lambda r: r["period_end"])
    low = min(m, key=lambda r: r["pending_end"])
    print(f"  lowest month-end pending in the monthly PDFs: {low['pending_end']:,} on {low['period_end']}; "
          f"first month held {m[0]['period_end']} {m[0]['pending_end']:,}; last {m[-1]['period_end']} {m[-1]['pending_end']:,}")
    rec = max((r for r in rows if r["period_type"] == "fiscal_year" and isinstance(r["received"], int)),
              key=lambda r: r["received"])
    print(f"  most applications received in a fiscal year: {rec['received']:,} in fiscal {rec['fiscal_year']} ({rec['series']})")


def write_csv(path, columns, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=columns, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def run():
    print("Affirmative asylum at USCIS (Form I-589): reading the archived reports")
    editions = read_all_forms()
    rows = all_forms_rows(editions)
    rows += monthly_rows(read_monthly())
    rows += division_rows()
    ohss, nat = ohss_rows()
    rows += ohss
    rows += yearbook_rows()
    order = ["yearbook_cases", "yearbook_pending", "asylum_office_workload", "all_forms_quarterly",
             "asylum_division_monthly", "ohss_asylum_workload"]
    ptypes = ["fiscal_year", "transition_quarter", "quarter", "month"]
    rows.sort(key=lambda r: (order.index(r["series"]), ptypes.index(r["period_type"]), r["period_end"]))
    check_pending_identity(rows)
    check_overlaps(rows)
    check_all(rows)
    headline(rows)
    if failures:
        print(f"\n{len(failures)} check(s) failed; nothing written.")
        for f in failures:
            print("  -", f)
        return 1
    write_csv(OUT / "uscis_affirmative_asylum.csv", COLUMNS, rows)
    write_csv(OUT / "uscis_affirmative_asylum_by_nationality.csv", NAT_COLUMNS, nat)
    print(f"\nwrote {OUT / 'uscis_affirmative_asylum.csv'} ({len(rows)} rows)")
    print(f"wrote {OUT / 'uscis_affirmative_asylum_by_nationality.csv'} ({len(nat)} rows)")
    return 0


if __name__ == "__main__":
    sys.exit(run())
