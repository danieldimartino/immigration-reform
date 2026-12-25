"""Refugees: the yearly ceiling, the number admitted, and admissions by region,
nationality and month.

One-time reader (rerun when the archive gains a newer Refugee Admissions Report).
It reads files already held verbatim under data/raw and writes four files to
data/history. Nothing is downloaded. The spreadsheet readers (zip members, the old
binary .xls format) are the ones in tools/extract_lpr_classes_history.py.

Run:  python tools/extract_refugees.py        (a few seconds)
The files are written only if every check passes; otherwise the exit code is 1.


What is read

  A. The State Department's Refugee Admissions Report (Refugee Processing Center,
     rpc.state.gov), workbook "as of 31-October-2026":
       - sheet "Cumulative Summary": refugees admitted each fiscal year since 1975
         by region of the principal applicant's nationality;
       - one sheet per fiscal year, 2001 to 2027: admissions by country of
         chargeability and month, with the ceiling for each region and, on the
         "Grand Totals" line, the ceiling for the year.
  B. The Yearbook of Immigration Statistics table "Refugee approvals and arrivals
     (admissions) by geographic area of chargeability", whose first block is the
     "Authorized admissions": the final ceiling for the year and for each area.
       - 2004 edition, Table 14 (FY1999-2004)   spreadsheet
       - 2000 edition, Table 23 (FY1990-2000)   spreadsheet
       - 1994 edition, Table 25 (FY1987-1994)   page 81 of a scanned PDF
     Each year's ceiling comes from the newest of these that prints it; from
     FY2001 the ceiling is the one on the State Department sheet.
  C. The 2004 yearbook's Table 15, refugee arrivals by country of chargeability
     FY1990-2004, used for FY1990-2000 (State's sheets start in FY2001).
  For checks only: yearbook Table 13 (refugee arrivals by year; 2022 edition,
  the last unrounded one, and 2024 edition) and Table 14 of the 2024 edition.


What is written

  refugee_ceilings_admissions.csv      one row per fiscal year, 1975 on
    fiscal_year, ceiling, ceiling_table_row, admitted, partial_year, admitted_as_of,
    ceiling_source_file, admitted_source_file, note
      ceiling            the number of refugees the President authorized for the year
                         (final ceiling). Empty before FY1987: not in the archive.
      ceiling_table_row  FY1989-1995 only: the "Authorized admissions" line as the
                         yearbook table prints it, which leaves out the places set
                         aside for Amerasians (see below).
      admitted           State Department count of refugees admitted.
      partial_year       1 when the report was made before the fiscal year ended.

  refugee_admissions_by_region.csv     one row per series, fiscal year and region
    series, fiscal_year, region, region_printed, admitted, ceiling, ceiling_low,
    ceiling_high, ceiling_printed, partial_year, source_file, note
      series  state_cumulative   admissions, FY1975 on, the regions of the Cumulative
                                 Summary (former Soviet Union and Kosovo apart)
              state_year_sheet   ceiling and admissions, FY2001 on, the regions the
                                 ceiling is divided into
              yearbook_ceiling   final ceilings by area, FY1987-2004 (no admissions)
      ceiling_printed keeps the cell as printed; FY2024 and FY2025 give a range
      for each region ("30,000 - 50,000"), so ceiling is empty and ceiling_low /
      ceiling_high hold the two ends.

  refugee_admissions_by_nationality.csv
    series, fiscal_year, level, region, nationality, nationality_printed, admitted,
    mark, partial_year, source_file
      series  state_year_sheet   FY2001 on, exact counts
              yearbook_2004      FY1990-2000, with the yearbook's marks
      level   total, region, subregion or country. Do not add rows of different
              levels together.
      mark    D (withheld), NA (not available), X (not applicable): the count is
              then empty. It is never turned into 0. "-" in the yearbook means zero
              and is written 0.

  refugee_admissions_by_month.csv      fiscal_year, month (YYYY-MM), admitted, source_file
      From the "Grand Totals" line of each yearly sheet, October 2000 on. Months
      after the report's date are left out, not written as 0.


Things to know

  - Ceilings before FY1987 are not in the archive: its first yearbook is the 1994
    edition, whose table starts in FY1987. Nothing is estimated.
  - FY1987-1989 are read from a scanned page (1994 edition). The total line is
    checked against the sum of its parts (FY1988, FY1989) and, for FY1990-1994,
    against the 2000 edition's spreadsheet. For FY1987 the areas add to 66,000
    and the printed total is 70,000; the unallocated reserve is printed "X".
  - FY1989-1995: the ceiling included places for Amerasians (12,000 in 1989,
    15,000 in 1990 and 1991, 18,500 in 1992, 16,000 in 1993, 3,500 in 1994, 1,000
    in 1995). The yearbook table subtracts them because Amerasians entered on
    immigrant visas; its note gives the full level, which is what `ceiling`
    holds. State's admissions for FY1989 on (marked "*") include Amerasians.
  - The yearbook prints "final" ceilings, after the President's mid-year changes;
    State's sheets print the ceiling by region as it stood for that report.
    FY2001-2004 are in both and the yearly totals agree; some regional figures
    differ and the run lists them.
  - FY2020: the ceiling (18,000) was divided by category of refugee, not by
    region, so the regional ceilings are empty. FY2026 and FY2027 sheets print a
    yearly ceiling and none by region.
  - "Admitted" is State's count by arrival date. A court settlement (Doe v. Trump)
    makes some arrivals from FY2020 on count against the FY2018 ceiling; the
    report says so and does not say how many.
  - The yearbook's own arrivals series (Table 13) equals State's totals except
    the years the run lists. Before FY1996 the yearbook's by-country table used
    INS records, not State's, so FY1990-1995 by nationality do not add to the
    State totals (FY1990: 109,078 against 122,066).
  - The last fiscal year in the workbook is in progress: partial_year = 1.
"""
from __future__ import annotations

import csv
import datetime as dt
import io
import re
import sys
from pathlib import Path

import openpyxl
import pdfplumber

sys.path.insert(0, str(Path(__file__).resolve().parent))
from extract_lpr_classes_history import file_bytes, squash, xls_sheets, xlsx_sheets  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "history"

RPC = "rpc/documents/Refugee_Admissions_Report_as_of_October_31_2026.xlsx"
YB = "ohss_yearbook/"
YB1994_PDF, YB1994_PAGE = "1994/INS_Yearbook_1994.pdf", 81
YB2000 = ("2000/RFA2000.zip", "Table23.xls")
YB2004 = ("2004/RFA_2004.zip", "Table14.xls")
YB2004_COUNTRY = ("2004/RFA_2004.zip", "Table15.xls")
YB2022 = "2022/2023_0818_plcy_yearbook_refugees_and_asylees_fy2022_0.xlsx"
YB2024 = "2024/2025_0812_ohss_yearbook_refugees_fy2024.xlsx"

MONTHS = ["OCT", "NOV", "DEC", "JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP"]
MONTH_NAMES = {m: i for i, m in enumerate(["January", "February", "March", "April", "May", "June", "July",
                                           "August", "September", "October", "November", "December"], 1)}

failures: list[str] = []


def fail(msg):
    failures.append(msg)
    print("  FAIL: " + msg)


def num(v):
    """A count cell: int, or None for empty."""
    if v is None or (isinstance(v, str) and not v.strip()):
        return None
    if isinstance(v, (int, float)):
        if v != int(v):
            raise SystemExit(f"FAIL: fractional count {v!r}")
        return int(v)
    s = str(v).strip().replace(",", "")
    if re.fullmatch(r"\d+", s):
        return int(s)
    raise SystemExit(f"FAIL: unreadable count {v!r}")


def text(v):
    return "" if v is None else squash(v)


# --------------------------------------------------------------------------
# A. State Department workbook
# --------------------------------------------------------------------------

CUM_COLUMNS = [          # (column, words the heading must hold, region, region as printed)
    (1, ["Africa"], "Africa", "Africa"),
    (2, ["Asia"], "East Asia", "Asia"),
    (4, ["Europe", "Central Asia"], "Europe and Central Asia", "Europe / Central Asia"),
    (5, ["Former", "Soviet", "Union"], "Former Soviet Union", "Former Soviet Union"),
    (6, ["Kosovo"], "Kosovo", "Kosovo"),
    (7, ["Latin America", "Caribbean"], "Latin America/Caribbean", "Latin America / Caribbean"),
    (8, ["Near East", "South Asia"], "Near East/South Asia", "Near East / South Asia"),
    (9, ["PSI"], "Private Sector Initiative", "PSI"),
]
CUM_TOTAL_COL = 10


def report_date(rows, where):
    for r in rows[:6]:
        for v in r:
            m = re.search(r"as of (\d{1,2})-([A-Za-z]+)-(\d{4})", text(v))
            if m:
                return dt.date(int(m.group(3)), MONTH_NAMES[m.group(2)], int(m.group(1)))
    raise SystemExit(f"FAIL: {where}: no 'as of' date")


def read_cumulative(wb):
    rows = [tuple(r) for r in wb["Cumulative Summary"].iter_rows(values_only=True)]
    as_of = report_date(rows, "Cumulative Summary")
    head = next(i for i, r in enumerate(rows) if text(r[0]) == "Year")
    for col, words, _, _ in CUM_COLUMNS + [(CUM_TOTAL_COL, ["Total"], None, None)]:
        heading = " ".join(text(rows[i][col]) for i in range(head - 2, head + 1))
        if not all(w in heading for w in words):
            fail(f"Cumulative Summary column {col} heading is {heading!r}, expected {words}")
    out, printed_total = {}, None
    for r in rows[head + 1:]:
        label = text(r[0])
        if re.fullmatch(r"\d{4}", label):
            fy = int(label)
            out[fy] = {"regions": {c[2]: num(r[c[0]]) for c in CUM_COLUMNS}, "total": num(r[CUM_TOTAL_COL]),
                       "amerasians": text(r[3]) == "*"}
        elif label == "Total":
            printed_total = {**{c[2]: num(r[c[0]]) for c in CUM_COLUMNS}, "total": num(r[CUM_TOTAL_COL])}
    notes = [text(r[0]) for r in rows[head + 1:] if text(r[0]) and not re.fullmatch(r"\d{4}|Total", text(r[0]))]
    return out, printed_total, as_of, notes


def parse_ceiling(v):
    """(printed, single, low, high) for a regional ceiling cell."""
    printed = text(v)
    if printed == "":
        return "", None, None, None
    m = re.fullmatch(r"([\d,]+)\s*-\s*([\d,]+)", printed)
    if m:
        return printed, None, int(m.group(1).replace(",", "")), int(m.group(2).replace(",", ""))
    n = num(printed)
    return printed, n, n, n


def read_year_sheet(ws):
    """One fiscal-year sheet -> dict(fy, as_of, ceiling, total, months, regions[], notes[])."""
    rows = [tuple(r) for r in ws.iter_rows(values_only=True)]
    where = f"sheet {ws.title}"
    fy = int(ws.title)
    as_of = report_date(rows, where)
    head = next(i for i, r in enumerate(rows) if text(r[0]) == "Country of Chargeability")
    if [text(v).upper() for v in rows[head][4:16]] != MONTHS:
        fail(f"{where}: month headings are {rows[head][4:16]}")
    if "Ceiling" not in text(rows[head][2]) or "Admitted" not in " ".join(text(rows[i][3]) for i in (head - 2, head - 1, head)):
        fail(f"{where}: ceiling / admitted columns not where expected")
    if text(rows[head + 1][0]) != f"Fiscal Year {fy}":
        fail(f"{where}: first line under the heading is {rows[head + 1][0]!r}")
    sheet = {"fy": fy, "as_of": as_of, "regions": [], "notes": [], "ceiling": None, "total": None, "months": None}
    region = None
    for r in rows[head + 2:]:
        c0, c1 = text(r[0]), text(r[1])
        if c0.startswith("Note"):
            sheet["notes"].append(c0)
        elif c0:
            printed, single, low, high = parse_ceiling(r[2])
            region = {"name": c0, "ceiling_printed": printed, "ceiling": single, "low": low, "high": high,
                      "countries": [], "total": None, "months": None}
            sheet["regions"].append(region)
        elif c1.startswith("Grand Totals"):
            sheet["ceiling"], sheet["total"] = num(r[2]), num(r[3])
            sheet["months"] = [num(v) for v in r[4:16]]
        elif c1.startswith("Total "):
            if region is None or c1 != f"Total {region['name']}":
                fail(f"{where}: {c1!r} does not close region {region and region['name']!r}")
                continue
            region["total"], region["months"] = num(r[3]), [num(v) for v in r[4:16]]
            total_ceiling = num(r[2])
            if total_ceiling is not None and total_ceiling != region["ceiling"]:
                fail(f"{where}: {c1} ceiling {total_ceiling} differs from the heading's {region['ceiling_printed']!r}")
        elif c1:
            months = [num(v) for v in r[4:16]]
            region["countries"].append((c1, num(r[3]), months))
        # anything else is an empty line
    return sheet


# --------------------------------------------------------------------------
# B. Yearbook "authorized admissions" tables
# --------------------------------------------------------------------------

AREAS = {                       # label as printed (lower case) -> region
    "africa": "Africa",
    "east asia": "East Asia",
    "europe": "Europe and Central Asia",
    "eastern europe & soviet union": "Europe and Central Asia",
    "latin america/caribbean": "Latin America/Caribbean",
    "latin america & caribbean": "Latin America/Caribbean",
    "near east/south asia": "Near East/South Asia",
    "near east": "Near East/South Asia",
    "unallocated reserve": "Unallocated reserve",
}


def year_columns(header):
    """{fiscal year: column} for a heading row whose years are numbers or text."""
    out = {}
    for c, v in enumerate(header):
        s = text(int(v) if isinstance(v, float) and v == int(v) else v)
        if re.fullmatch(r"(19|20)\d\d", s):
            out[int(s)] = c
    return out


def yearbook_cell(v):
    """int, or None for '-' printed in a ceiling line ("Represents zero" = no reserve), or 'X'."""
    if isinstance(v, (int, float)):
        return int(v)
    s = text(v)
    if s in ("-", "–", "—"):
        return 0
    if s == "X":
        return "X"
    return num(s)


def read_authorized_xls(local_path, member, must_say):
    """{fy: {"total": n, "areas": [(printed label, region, n)]}} and the table's notes."""
    (_, rows), = [s for s in xls_sheets(file_bytes(local_path, member)) if s[1]]
    title = " ".join(text(v) for r in rows[:3] for v in r if v is not None).upper()
    if "REFUGEE APPROVALS AND ARRIVALS BY GEOGRAPHIC AREA" not in title or must_say not in title:
        fail(f"{local_path}/{member}: unexpected title {title[:120]!r}")
    head = next(i for i, r in enumerate(rows) if text(r[0]).lower().startswith("geographic area of chargeability"))
    cols = year_columns(rows[head])
    out = {fy: {"total": None, "areas": []} for fy in cols}
    in_block = False
    for r in rows[head + 1:]:
        label = re.sub(r"\s+\d$", "", text(r[0]))
        if label.lower().startswith("authorized admissions"):
            in_block = True
            for fy, c in cols.items():
                out[fy]["total"] = yearbook_cell(r[c])
        elif label.lower().startswith("approvals"):
            break
        elif in_block and label:
            if label.lower() not in AREAS:
                fail(f"{local_path}/{member}: unknown area {label!r}")
                continue
            for fy, c in cols.items():
                out[fy]["areas"].append((label, AREAS[label.lower()], yearbook_cell(r[c])))
    notes = " ".join(text(r[0]) for r in rows[head + 1:] if r and isinstance(r[0], str) and len(text(r[0])) > 40)
    return out, notes


def read_authorized_1994():
    """The 1994 edition's Table 25 from the scanned page: FY1987-1994."""
    with pdfplumber.open(RAW / YB / YB1994_PDF) as pdf:
        page_text = pdf.pages[YB1994_PAGE - 1].extract_text() or ""
    lines = [re.sub(r"\(cid:\d+\)", " ", ln) for ln in page_text.split("\n")]
    where = f"{YB1994_PDF} page {YB1994_PAGE}"
    if "REFUGEE APPROVALS AND ADMISSIONS BY GEOGRAPHIC AREA" not in lines[0] or "1987-94" not in lines[1]:
        fail(f"{where}: unexpected title {lines[:2]}")
    if not re.match(r"Geographic area of chargeability 1987 1988 1989 1990", lines[2]):
        fail(f"{where}: unexpected year heading {lines[2]!r}")
    years = list(range(1987, 1995))
    out = {fy: {"total": None, "areas": []} for fy in years}
    start = next(i for i, ln in enumerate(lines) if ln.startswith("Authorized admissions"))
    for ln in lines[start:]:
        if ln.startswith("Approvals"):
            break
        m = re.match(r"([A-Za-z&/ ]+?)[ .]*((?:(?:\d{1,3}(?:,\d{3})+|X)\s*){8})$", ln.strip())
        if not m:
            fail(f"{where}: unreadable line {ln!r}")
            continue
        label = m.group(1).strip()
        values = [("X" if v == "X" else int(v.replace(",", ""))) for v in m.group(2).split()]
        if label.lower().startswith("authorized admissions"):
            for fy, v in zip(years, values):
                out[fy]["total"] = v
        elif label.lower() in AREAS:
            for fy, v in zip(years, values):
                out[fy]["areas"].append((label, AREAS[label.lower()], v))
        else:
            fail(f"{where}: unknown area {label!r}")
    return out, " ".join(lines)


def amerasian_levels(notes_2000, notes_1994):
    """{fy: (full authorized level, Amerasian places)} from the two tables' notes."""
    out = {}
    m = re.search(r"authorized admission levels for 1990, 1991, 1992, 1993, 1994, and 1995 were "
                  r"([\d,]+), ([\d,]+), ([\d,]+), ([\d,]+), ([\d,]+),\s+and ([\d,]+), respectively", notes_2000)
    a = re.search(r"([\d,]+) in both 1990 and 1991, ([\d,]+) in 1992, ([\d,]+) in 1993, ([\d,]+) in 1994,\s+and "
                  r"([\d,]+) in 1995", notes_2000)
    if not m or not a:
        fail("2000 edition Table 23: the note on Amerasians does not read as expected")
        return out
    levels = [int(x.replace(",", "")) for x in m.groups()]
    am = [int(x.replace(",", "")) for x in a.groups()]
    for fy, level, places in zip(range(1990, 1996), levels, [am[0], am[0], am[1], am[2], am[3], am[4]]):
        out[fy] = (level, places)
    m89 = re.search(r"authorized admission levels for 1989, .{0,60}? were ([\d,]+),", notes_1994)
    a89 = re.search(r"including ([\d,]+) Amerasians in 1989", notes_1994)
    if not m89 or not a89:
        fail("1994 edition Table 25: the note on Amerasians does not read as expected")
        return out
    out[1989] = (int(m89.group(1).replace(",", "")), int(a89.group(1).replace(",", "")))
    return out


# --------------------------------------------------------------------------
# C. Yearbook 2004, Table 15: arrivals by country, FY1990-2004
# --------------------------------------------------------------------------

YB_REGIONS = {"Europe", "Asia", "Africa", "North America", "South America"}     # the last line, "Other", is under South America
YB_SUBREGIONS = {"Caribbean", "Central America"}


def read_yearbook_countries():
    local_path, member = YB2004_COUNTRY
    (_, rows), = [s for s in xls_sheets(file_bytes(local_path, member)) if s[1]]
    title = " ".join(text(v) for r in rows[:3] for v in r if v is not None).upper()
    if "REFUGEE ARRIVALS INTO THE UNITED STATES BY REGION AND COUNTRY OF CHARGEABILITY" not in title \
            or "1990-2004" not in title:
        fail(f"{local_path}/{member}: unexpected title {title[:120]!r}")
    head = next(i for i, r in enumerate(rows) if text(r[0]).lower().startswith("country of chargeability"))
    cols = year_columns(rows[head])
    if sorted(cols) != list(range(1990, 2005)):
        fail(f"{local_path}/{member}: years are {sorted(cols)}")
    out, region, sub = [], "", ""
    for r in rows[head + 1:]:
        printed = text(r[0])
        if not printed:
            continue
        if printed.startswith("NOTE"):
            break
        name = re.sub(r"\s+\d$", "", printed)
        if name == "All countries":
            level, region, sub = "total", "", ""
        elif name in YB_REGIONS:
            level, region, sub = "region", name, ""
        elif name in YB_SUBREGIONS:
            level, sub = "subregion", name
        else:
            level = "country"
            if name == "Other":
                if region != "South America":
                    fail(f"{local_path}/{member}: an 'Other' line under {region!r}")
                name = "Other South America"
        for fy, c in cols.items():
            v = r[c]
            s = text(v)
            if isinstance(v, (int, float)):
                value, mark = int(v), ""
            elif s in ("-", "–", "—"):
                value, mark = 0, ""
            elif s in ("D", "NA", "X"):
                value, mark = None, s
            else:
                fail(f"{local_path}/{member}: unreadable cell {v!r} at {printed} {fy}")
                continue
            out.append({"fy": fy, "level": level, "region": region if level != "total" else "",
                        "subregion": sub if level in ("subregion", "country") else "",
                        "name": name if level != "total" else "All countries", "printed": printed,
                        "value": value, "mark": mark})
    return out


def table13(local_path):
    """{fy: arrivals} from a yearbook Table 13 (refugee arrivals by year)."""
    sheets = dict(xlsx_sheets(file_bytes(local_path)))
    rows = sheets["Table 13"]
    out = {}
    for r in rows:
        if r and isinstance(r[0], (int, float)) and 1975 <= r[0] <= 2030 and isinstance(r[1], (int, float)):
            out[int(r[0])] = int(r[1])
    return out


def table14_totals(local_path):
    """{fy: total} and {(fy, country): n} from the 2024 edition's Table 14."""
    rows = dict(xlsx_sheets(file_bytes(local_path)))["Table 14"]
    head = next(i for i, r in enumerate(rows) if text(r[0]).lower().startswith("region and country"))
    cols = year_columns(rows[head])
    totals, countries, section = {}, {}, None
    for r in rows[head + 1:]:
        label = text(r[0])
        if label in ("REGION", "COUNTRY"):
            section = label
        elif section == "COUNTRY" and label:
            for fy, c in cols.items():
                if isinstance(r[c], (int, float)):
                    if label == "Total":
                        totals[fy] = int(r[c])
                    else:
                        countries[fy, re.sub(r"\d$", "", label)] = int(r[c])
    return totals, countries


# --------------------------------------------------------------------------

def main():
    print("READING")
    wb = openpyxl.load_workbook(io.BytesIO((RAW / RPC).read_bytes()), read_only=True, data_only=True)
    cumulative, cum_printed_total, as_of, cum_notes = read_cumulative(wb)
    sheets = {int(ws.title): read_year_sheet(ws) for ws in wb.worksheets if re.fullmatch(r"\d{4}", ws.title)}
    print(f"  {RPC}: as of {as_of}; cumulative summary FY{min(cumulative)}-FY{max(cumulative)}; "
          f"yearly sheets FY{min(sheets)}-FY{max(sheets)}")
    yb1994, notes_1994 = read_authorized_1994()
    yb2000, notes_2000 = read_authorized_xls(*YB2000, "1990-2000")
    yb2004, _ = read_authorized_xls(*YB2004, "1999-2004")
    amerasians = amerasian_levels(notes_2000, notes_1994)
    yb_countries = read_yearbook_countries()
    print(f"  yearbook ceilings: 1994 edition FY{min(yb1994)}-{max(yb1994)}, 2000 edition FY{min(yb2000)}-{max(yb2000)}, "
          f"2004 edition FY{min(yb2004)}-{max(yb2004)}")

    def partial(fy):
        return 1 if as_of < dt.date(fy, 9, 30) else 0

    # ---------------------------------------------------------------- checks
    print("\nCHECK 1  State workbook adds up")
    if sorted(cumulative) != list(range(min(cumulative), max(cumulative) + 1)) or min(cumulative) != 1975:
        fail(f"cumulative summary years are not continuous from 1975: {sorted(cumulative)[:3]}..")
    bad = [fy for fy, d in cumulative.items() if sum(d["regions"].values()) != d["total"]]
    if bad:
        fail(f"cumulative summary: regions do not add to the total in {bad}")
    for key in [c[2] for c in CUM_COLUMNS] + ["total"]:
        got = sum(d["total"] if key == "total" else d["regions"][key] for d in cumulative.values())
        if got != cum_printed_total[key]:
            fail(f"cumulative summary: {key} years add to {got:,}, printed total {cum_printed_total[key]:,}")
    print(f"  cumulative summary: regions add to the total in all {len(cumulative)} years; "
          f"years add to the printed total line ({cum_printed_total['total']:,})")
    n_rows = 0
    for fy, sh in sorted(sheets.items()):
        if sh["as_of"] != as_of:
            fail(f"sheet {fy}: dated {sh['as_of']}, cumulative summary {as_of}")
        if sh["total"] is None:
            fail(f"sheet {fy}: no Grand Totals line")
            continue
        for reg in sh["regions"]:
            if reg["name"] == "Unallocated Reserve":
                continue
            if reg["total"] is None:
                fail(f"sheet {fy}: region {reg['name']} has no total line")
                continue
            if sum(c[1] for c in reg["countries"]) != reg["total"]:
                fail(f"sheet {fy}: countries of {reg['name']} do not add to its total")
            for name, total, months in reg["countries"] + [("Total " + reg["name"], reg["total"], reg["months"])]:
                n_rows += 1
                if sum(months) != total:
                    fail(f"sheet {fy}: months of {name} add to {sum(months)}, FY total {total}")
            for k in range(12):
                if sum(c[2][k] for c in reg["countries"]) != reg["months"][k]:
                    fail(f"sheet {fy}: {MONTHS[k]} of {reg['name']} does not add up")
        real = [r for r in sh["regions"] if r["name"] != "Unallocated Reserve"]
        if sum(r["total"] for r in real) != sh["total"] or sum(sh["months"]) != sh["total"]:
            fail(f"sheet {fy}: regions or months do not add to the Grand Totals line")
        if sh["total"] != cumulative[fy]["total"]:
            fail(f"sheet {fy}: Grand Totals {sh['total']:,} differs from the cumulative summary {cumulative[fy]['total']:,}")
    print(f"  yearly sheets: countries add to regions, regions to the grand total, months to the year, in all "
          f"{len(sheets)} sheets ({n_rows:,} lines); every grand total equals the cumulative summary")
    # regions of the yearly sheets against the cumulative summary
    diffs = []
    for fy, sh in sorted(sheets.items()):
        got = {r["name"]: r["total"] for r in sh["regions"] if r["name"] != "Unallocated Reserve"}
        cum = cumulative[fy]["regions"]
        want = {"Africa": cum["Africa"], "East Asia": cum["East Asia"],
                "Latin America/Caribbean": cum["Latin America/Caribbean"],
                "Near East/South Asia": cum["Near East/South Asia"]}
        if "Former Soviet Union" in got:
            want["Europe and Central Asia"] = cum["Europe and Central Asia"]
            want["Former Soviet Union"] = cum["Former Soviet Union"]
        else:
            want["Europe and Central Asia"] = cum["Europe and Central Asia"] + cum["Former Soviet Union"] + cum["Kosovo"]
        for name, n in want.items():
            if got.get(name, 0) != n:
                diffs.append(f"FY{fy} {name}: sheet {got.get(name, 0):,}, summary {n:,}")
    if diffs:
        fail("yearly sheets and cumulative summary disagree by region: " + "; ".join(diffs[:8]))
    else:
        print("  regions of the yearly sheets equal the cumulative summary in every year")

    print("\nCHECK 2  ceilings")
    for label, table in (("1994 edition", yb1994), ("2000 edition", yb2000), ("2004 edition", yb2004)):
        off = []
        for fy, d in sorted(table.items()):
            parts = sum(v for _, _, v in d["areas"] if isinstance(v, int))
            if parts != d["total"]:
                off.append(f"FY{fy}: areas {parts:,}, printed {d['total']:,}")
        print(f"  {label}: areas add to the printed total in {len(table) - len(off)} of {len(table)} years"
              + (f"; not in {'; '.join(off)}" if off else ""))
        kept = ("FY1988", "FY1989") if label == "1994 edition" else tuple(f"FY{fy}" for fy in table)
        if [o for o in off if o.startswith(kept)]:
            fail(f"{label}: authorized admissions do not add up: {off}")
    same = [fy for fy in range(1990, 1995) if yb1994[fy]["total"] == yb2000[fy]["total"]]
    print(f"  1994 edition (scanned page) against 2000 edition (spreadsheet), yearly total FY1990-1994: "
          f"{len(same)} of 5 equal")
    if len(same) != 5:
        fail("1994 edition totals for FY1990-1994 differ from the 2000 edition")
    moved = []
    for fy in range(1990, 1995):
        a = {reg: v for _, reg, v in yb1994[fy]["areas"]}
        b = {reg: v for _, reg, v in yb2000[fy]["areas"]}
        moved += [f"FY{fy} {reg}: {a[reg]:,} then {b[reg]:,}" for reg in a if a[reg] != b.get(reg)]
    print(f"    areas the later edition prints differently (final reallocations; later edition kept): "
          f"{len(moved)}" + ("" if not moved else " - " + "; ".join(moved)))
    for fy in (1999, 2000):
        if yb2000[fy]["total"] != yb2004[fy]["total"]:
            fail(f"FY{fy} ceiling: 2000 edition {yb2000[fy]['total']:,}, 2004 edition {yb2004[fy]['total']:,}")
    print("  2000 and 2004 editions agree on the FY1999 and FY2000 totals")
    for fy in range(2001, 2005):
        if yb2004[fy]["total"] != sheets[fy]["ceiling"]:
            fail(f"FY{fy} ceiling: yearbook {yb2004[fy]['total']:,}, State sheet {sheets[fy]['ceiling']}")
    print("  yearbook (2004 edition) and State sheets agree on the yearly ceiling for FY2001-2004")
    reg_diff = []
    for fy in range(2001, 2005):
        yb = {reg: v for _, reg, v in yb2004[fy]["areas"]}
        st = {}
        for r in sheets[fy]["regions"]:
            key = {"Unallocated Reserve": "Unallocated reserve", "Former Soviet Union": "Europe and Central Asia"}.get(r["name"], r["name"])
            if r["ceiling"] is not None:
                st[key] = st.get(key, 0) + r["ceiling"]
        for reg in sorted(set(yb) | set(st)):
            if yb.get(reg, 0) != st.get(reg, 0):
                reg_diff.append(f"FY{fy} {reg}: yearbook {yb.get(reg, 0):,}, State {st.get(reg, 0):,}")
    print(f"    regional ceilings that differ between the two for FY2001-2004 ({len(reg_diff)}; both kept, in their own series):")
    for d in reg_diff:
        print("      " + d)
    for fy, (level, places) in sorted(amerasians.items()):
        row = (yb1994 if fy == 1989 else yb2000)[fy]["total"]
        if row + places != level:
            fail(f"FY{fy}: table line {row:,} + Amerasians {places:,} is not the stated level {level:,}")
    print(f"  FY1989-1995: table line + places for Amerasians = the level stated in the note, in all {len(amerasians)} years")
    no_regional = [fy for fy, sh in sheets.items() if not any(r["ceiling_printed"] for r in sh["regions"])]
    print(f"  State sheets with a yearly ceiling and no regional ceilings: {sorted(no_regional)}")
    for fy, sh in sorted(sheets.items()):
        if sh["ceiling"] is None:
            fail(f"sheet {fy}: no yearly ceiling")
        singles = [r["ceiling"] for r in sh["regions"] if r["ceiling"] is not None]
        if singles and all(r["ceiling"] is not None or not r["ceiling_printed"] for r in sh["regions"]):
            if sum(singles) != sh["ceiling"]:
                print(f"    FY{fy}: regional ceilings add to {sum(singles):,}, yearly ceiling {sh['ceiling']:,} (kept as printed)")
    over = [f"FY{fy} ({sh['total']:,} of {sh['ceiling']:,})" for fy, sh in sorted(sheets.items())
            if sh["ceiling"] and sh["total"] > sh["ceiling"]]
    print(f"  years with more admitted than the ceiling: {', '.join(over) or 'none'}")

    print("\nCHECK 3  State's yearly totals against the yearbook's Table 13 (reported, not a failure)")
    t13_exact, t13_new = table13(YB2022), table13(YB2024)
    diff = [f"FY{fy}: State {cumulative[fy]['total']:,}, yearbook {n:,}" for fy, n in sorted(t13_exact.items())
            if cumulative[fy]["total"] != n]
    print(f"  2022 edition (unrounded), FY{min(t13_exact)}-{max(t13_exact)}: {len(t13_exact) - len(diff)} of {len(t13_exact)} equal")
    for d in diff:
        print("    " + d)
    diff = [f"FY{fy}: State {cumulative[fy]['total']:,}, yearbook {n:,}" for fy, n in sorted(t13_new.items())
            if abs(cumulative[fy]["total"] - n) > 5]
    print(f"  2024 edition (rounded to 10), FY{min(t13_new)}-{max(t13_new)}: {len(t13_new) - len(diff)} of {len(t13_new)} within rounding")
    for d in diff:
        print("    " + d)
    t14_totals, t14_countries = table14_totals(YB2024)
    alias = {"Burma": "Burma", "Congo, Democratic Republic": "Dem. Rep. Congo", "Syria": "Syria", "Afghanistan": "Afghanistan",
             "Iraq": "Iraq", "Somalia": "Somalia", "Ukraine": "Ukraine", "Bhutan": "Bhutan", "Venezuela": "Venezuela",
             "Guatemala": "Guatemala", "Eritrea": "Eritrea", "Sudan": "Sudan", "Iran": "Iran", "El Salvador": "El Salvador"}
    state_country = {(fy, c[0]): c[1] for fy, sh in sheets.items() for r in sh["regions"] for c in r["countries"]}
    worst, n_cmp = (0, ""), 0
    for (fy, name), n in t14_countries.items():
        if name in alias and (fy, alias[name]) in state_country:
            n_cmp += 1
            d = abs(state_country[fy, alias[name]] - n)
            if d > worst[0]:
                worst = (d, f"FY{fy} {name}: State {state_country[fy, alias[name]]:,}, yearbook {n:,}")
    print(f"  2024 edition Table 14, {len(alias)} large nationalities, FY{min(t14_totals)}-{max(t14_totals)}: {n_cmp} figures compared, "
          f"largest difference {worst[0]:,}" + (f" ({worst[1]})" if worst[0] else ""))

    print("\nCHECK 4  yearbook by country, FY1990-2000 (2004 edition Table 15)")
    by = {}
    for r in yb_countries:
        by.setdefault((r["fy"], r["level"]), []).append(r)
    marks = sum(1 for r in yb_countries if r["mark"] and r["fy"] <= 2000)
    worst_gap = 0
    for fy in range(1990, 2005):
        total = by[fy, "total"][0]["value"]
        regions = sum(r["value"] for r in by[fy, "region"] if r["value"] is not None)
        withheld_regions = sum(1 for r in by[fy, "region"] if r["value"] is None)
        if regions > total or (not withheld_regions and regions != total):
            fail(f"yearbook Table 15 FY{fy}: regions add to {regions:,}, total {total:,}")
        for reg in by[fy, "region"]:
            if reg["value"] is None:
                continue
            kids = [r for r in yb_countries if r["fy"] == fy and r["level"] == "country" and r["region"] == reg["name"]]
            s = sum(r["value"] for r in kids if r["value"] is not None)
            if s > reg["value"]:
                fail(f"yearbook Table 15 FY{fy} {reg['name']}: countries add to {s:,}, more than the region's {reg['value']:,}")
            if fy <= 2000:
                worst_gap = max(worst_gap, reg["value"] - s)
    print(f"  regions add to the total each year; countries never exceed their region; {marks} cells for FY1990-2000 carry a "
          f"mark (D, NA or X) and are left empty; the most a region's countries leave unexplained is {worst_gap:,}")
    gaps = [f"FY{fy}: yearbook {by[fy, 'total'][0]['value']:,}, State {cumulative[fy]['total']:,}" for fy in range(1990, 2005)
            if by[fy, "total"][0]["value"] != cumulative[fy]["total"]]
    print(f"  yearbook total against State's cumulative summary, FY1990-2004: {15 - len(gaps)} of 15 equal")
    for g in gaps:
        print("    " + g)

    if failures:
        print(f"\nFAILED: {len(failures)} problem(s); nothing written")
        return 1

    # ---------------------------------------------------------------- rows
    yb_src = {1994: f"{YB}{YB1994_PDF} (page {YB1994_PAGE}, Table 25)",
              2000: f"{YB}{YB2000[0]}/{YB2000[1]}", 2004: f"{YB}{YB2004[0]}/{YB2004[1]}"}

    def yearbook_for(fy):
        if fy in yb2004:
            return 2004, yb2004[fy]
        if fy in yb2000:
            return 2000, yb2000[fy]
        if 1987 <= fy <= 1989:
            return 1994, yb1994[fy]
        return None, None

    yearly = []
    for fy in sorted(cumulative):
        row = {"fiscal_year": fy, "ceiling": "", "ceiling_table_row": "", "admitted": cumulative[fy]["total"],
               "partial_year": partial(fy), "admitted_as_of": as_of.isoformat(), "ceiling_source_file": "",
               "admitted_source_file": RPC}
        notes = []
        if fy in sheets:
            row["ceiling"], row["ceiling_source_file"] = sheets[fy]["ceiling"], RPC
            notes += sheets[fy]["notes"]
        else:
            edition, d = yearbook_for(fy)
            if d:
                row["ceiling"], row["ceiling_source_file"] = d["total"], yb_src[edition]
                if fy in amerasians:
                    level, places = amerasians[fy]
                    row["ceiling"], row["ceiling_table_row"] = level, d["total"]
                    notes.append(f"Ceiling includes {places:,} places for Amerasians, as the table's note states; the table "
                                 f"line prints {d['total']:,} without them.")
                if fy == 1987:
                    notes.append("Read from a scanned page; the areas printed add to 66,000.")
                elif edition == 1994:
                    notes.append("Read from a scanned page.")
            elif fy < 1980:
                notes.append("Before the Refugee Act of 1980 set yearly ceilings.")
            else:
                notes.append("Ceiling not in the archive.")
        if cumulative[fy]["amerasians"]:
            notes.append("Admitted includes Amerasian immigrants (State's mark).")
        if row["partial_year"]:
            notes.append(f"Fiscal year in progress: admissions through {as_of.isoformat()}.")
        row["note"] = " ".join(notes)
        yearly.append(row)

    regional = []
    for fy in sorted(cumulative):
        for _, _, region, printed in CUM_COLUMNS:
            regional.append({"series": "state_cumulative", "fiscal_year": fy, "region": region, "region_printed": printed,
                             "admitted": cumulative[fy]["regions"][region], "partial_year": partial(fy), "source_file": RPC,
                             "note": "Includes Amerasian immigrants." if region == "East Asia" and cumulative[fy]["amerasians"] else ""})
        regional.append({"series": "state_cumulative", "fiscal_year": fy, "region": "Total", "region_printed": "Total",
                         "admitted": cumulative[fy]["total"], "partial_year": partial(fy), "source_file": RPC, "note": ""})
    for fy, sh in sorted(sheets.items()):
        for r in sh["regions"]:
            unalloc = r["name"] == "Unallocated Reserve"
            regional.append({"series": "state_year_sheet", "fiscal_year": fy,
                             "region": "Unallocated reserve" if unalloc else r["name"], "region_printed": r["name"],
                             "admitted": "" if unalloc else r["total"], "ceiling": r["ceiling"], "ceiling_low": r["low"],
                             "ceiling_high": r["high"], "ceiling_printed": r["ceiling_printed"],
                             "partial_year": partial(fy), "source_file": RPC, "note": ""})
        regional.append({"series": "state_year_sheet", "fiscal_year": fy, "region": "Total", "region_printed": "Grand Totals",
                         "admitted": sh["total"], "ceiling": sh["ceiling"], "ceiling_low": sh["ceiling"],
                         "ceiling_high": sh["ceiling"], "ceiling_printed": sh["ceiling"], "partial_year": partial(fy),
                         "source_file": RPC, "note": " ".join(sh["notes"])})
    for fy in range(1987, 2005):
        edition, d = yearbook_for(fy)
        for printed, region, v in d["areas"]:
            regional.append({"series": "yearbook_ceiling", "fiscal_year": fy, "region": region, "region_printed": printed,
                             "admitted": "", "ceiling": "" if v == "X" else v, "ceiling_low": "" if v == "X" else v,
                             "ceiling_high": "" if v == "X" else v, "ceiling_printed": v, "partial_year": 0,
                             "source_file": yb_src[edition],
                             "note": "Without the places set aside for Amerasians." if fy in amerasians and region == "East Asia" else ""})
        regional.append({"series": "yearbook_ceiling", "fiscal_year": fy, "region": "Total",
                         "region_printed": "Authorized admissions", "admitted": "", "ceiling": d["total"],
                         "ceiling_low": d["total"], "ceiling_high": d["total"], "ceiling_printed": d["total"],
                         "partial_year": 0, "source_file": yb_src[edition],
                         "note": f"Without {amerasians[fy][1]:,} places for Amerasians; the full level was {amerasians[fy][0]:,}."
                         if fy in amerasians else ""})

    nationality = []
    yb_country_src = f"{YB}{YB2004_COUNTRY[0]}/{YB2004_COUNTRY[1]}"
    for r in yb_countries:
        if r["fy"] > 2000:
            continue
        nationality.append({"series": "yearbook_2004", "fiscal_year": r["fy"], "level": r["level"],
                            "region": r["region"] if r["level"] != "region" else r["name"],
                            "nationality": "" if r["level"] in ("total", "region") else r["name"],
                            "nationality_printed": r["printed"], "admitted": "" if r["value"] is None else r["value"],
                            "mark": r["mark"], "partial_year": 0, "source_file": yb_country_src})
    for fy, sh in sorted(sheets.items()):
        nationality.append({"series": "state_year_sheet", "fiscal_year": fy, "level": "total", "region": "", "nationality": "",
                            "nationality_printed": "Grand Totals", "admitted": sh["total"], "mark": "",
                            "partial_year": partial(fy), "source_file": RPC})
        for reg in sh["regions"]:
            if reg["name"] == "Unallocated Reserve":
                continue
            nationality.append({"series": "state_year_sheet", "fiscal_year": fy, "level": "region", "region": reg["name"],
                                "nationality": "", "nationality_printed": "Total " + reg["name"], "admitted": reg["total"],
                                "mark": "", "partial_year": partial(fy), "source_file": RPC})
            for name, total, _ in sorted(reg["countries"], key=lambda c: (-c[1], c[0])):
                nationality.append({"series": "state_year_sheet", "fiscal_year": fy, "level": "country", "region": reg["name"],
                                    "nationality": name, "nationality_printed": name, "admitted": total, "mark": "",
                                    "partial_year": partial(fy), "source_file": RPC})

    monthly = []
    for fy, sh in sorted(sheets.items()):
        for k, n in enumerate(sh["months"]):
            year, month = (fy - 1, 10 + k) if k < 3 else (fy, k - 2)
            if dt.date(year, month, 1) > as_of:
                continue                         # a month that had not begun when the report was made
            monthly.append({"fiscal_year": fy, "month": f"{year}-{month:02d}", "admitted": n, "source_file": RPC})

    print("\nCHECK 5  what is about to be written")
    keys = [(r["series"], r["fiscal_year"], r["level"], r["region"], r["nationality_printed"]) for r in nationality]
    if len(keys) != len(set(keys)):
        fail("nationality rows are not unique")
    keys = [(r["series"], r["fiscal_year"], r["region_printed"]) for r in regional]
    if len(keys) != len(set(keys)):
        fail("regional rows are not unique")
    if any(isinstance(r["admitted"], int) and r["admitted"] < 0 for r in yearly + regional + nationality + monthly):
        fail("a negative count")
    with_ceiling = [r["fiscal_year"] for r in yearly if r["ceiling"] != ""]
    if with_ceiling != list(range(1987, max(cumulative) + 1)):
        fail(f"ceilings are not continuous from FY1987: {with_ceiling}")
    by_fy = {}
    for r in monthly:
        by_fy[r["fiscal_year"]] = by_fy.get(r["fiscal_year"], 0) + r["admitted"]
    if any(by_fy[fy] != cumulative[fy]["total"] for fy in by_fy):
        fail("monthly rows do not add to the yearly totals")
    print(f"  keys unique; no negative count; ceilings continuous FY1987-FY{max(cumulative)}; months add to each year "
          f"({len(monthly)} months, {monthly[0]['month']} to {monthly[-1]['month']})")
    if failures:
        print(f"\nFAILED: {len(failures)} problem(s); nothing written")
        return 1

    print("\nall checks passed")
    files = [
        ("refugee_ceilings_admissions.csv", yearly,
         ["fiscal_year", "ceiling", "ceiling_table_row", "admitted", "partial_year", "admitted_as_of",
          "ceiling_source_file", "admitted_source_file", "note"]),
        ("refugee_admissions_by_region.csv", regional,
         ["series", "fiscal_year", "region", "region_printed", "admitted", "ceiling", "ceiling_low", "ceiling_high",
          "ceiling_printed", "partial_year", "source_file", "note"]),
        ("refugee_admissions_by_nationality.csv", nationality,
         ["series", "fiscal_year", "level", "region", "nationality", "nationality_printed", "admitted", "mark",
          "partial_year", "source_file"]),
        ("refugee_admissions_by_month.csv", monthly, ["fiscal_year", "month", "admitted", "source_file"]),
    ]
    for name, rows, columns in files:
        with open(OUT / name, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=columns, lineterminator="\n", extrasaction="ignore", restval="")
            w.writeheader()
            for r in rows:
                w.writerow({k: ("" if v is None else v) for k, v in r.items()})
        print(f"wrote data/history/{name}: {len(rows)} rows")

    print("\nHEADLINES")
    for r in yearly[-4:]:
        print(f"  FY{r['fiscal_year']}: ceiling {r['ceiling']:,}, admitted {r['admitted']:,}"
              + (f" (through {as_of})" if r["partial_year"] else ""))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
