"""Read the Labor Department's PERM disclosure workbooks into small aggregate CSVs.

One-time tool (rerun when another fiscal year's workbook is added to the
archive). PERM, the permanent labor certification (Form ETA-9089), is the first
step for most employment-based green cards: the employer shows that no
qualified U.S. worker was available. The Office of Foreign Labor Certification
(OFLC) publishes one "PERM Disclosure Data" workbook per fiscal year, one row
per application it decided in that year. The workbooks are public and are kept
verbatim under data/raw/dol_oflc/, listed in data/catalog/dol_oflc_manifest_*.csv.

Usage:  python tools/extract_perm.py [--manifest FILE] [--large DIR]

Workbooks over 50 MB are not in the repository (GitHub's size limit); the
manifest lists them as too_large. They are kept in the author's OneDrive, in
"Immigration Data Project/dol_oflc", fetched there by
tools/download_pages.py dol_oflc --max-mb 2000 --raw DIR. A workbook that is
not under data/raw/dol_oflc/ is looked for there (or under --large DIR), and is
used only if its size is the size the manifest lists.

Only aggregates are written. No case-level row, case number, employer name or
anything else that identifies an employer or a person leaves this script, on
disk or on screen.

Which file stands for a fiscal year
    Every PERM .xlsx in the manifest is given a fiscal year from "FYnn" /
    "FYnnnn" in its file name (the manifest title must agree). Some years have
    quarterly cumulative files; the latest is used (a name without a quarter,
    or with EOY, is the full year; otherwise the highest Qn). A year can have
    two files: FY2024 has the ordinary file (old Form ETA-9089) and a "New
    Form" file (the form in force from June 1, 2023). Those are different
    cases, so they are added together.
    A fiscal year is written to the CSVs only when EVERY file the manifest
    lists for it is on disk. A year with a file missing is read, printed and
    marked PARTIAL, and left out of the CSVs, because a partial year in a file
    with no room for a warning would be read as the whole year.

Columns are found by header name, never by position, and the mapping used is
printed for every file. Header names are compared after upper-casing and
turning every run of non-alphanumerics into "_":
    status      CASE_STATUS
    decision    DECISION_DATE
    received    CASE_RECEIVED_DATE (FY2015-FY2019) or RECEIVED_DATE (FY2020 on)
    country     COUNTRY_OF_CITIZENSHIP or COUNTRY_OF_CITZENSHIP (DOL's spelling
                through FY2012)
    education   JOB_INFO_EDUCATION (FY2015-FY2019) or MINIMUM_EDUCATION
                (FY2020-FY2024): the minimum education the JOB requires. The
                worker's own education (FOREIGN_WORKER_INFO_EDUCATION,
                FOREIGN_WORKER_EDUCATION) is a different column and is not used.
The names for FY2015 on come from DOL's record layouts (kept beside the
workbooks); the "mapping" line printed for each file shows what was found.
A file with no status or decision-date column, or with two columns for one
role, stops the run. A file without a received, country or education column is
read without it, and the gap is printed:
    FY2008-FY2014 workbooks have no received date and no education column, so
    the duration fields are blank for those years and they have no rows in
    perm_by_education.csv. (The case number of those years starts with the
    year and day-of-year of filing, e.g. A-08271-..., but that is an inference
    about DOL's numbering, not a published field, so it is not used.)
    The new-form files (FY2024 "New Form", and FY2025 on according to the
    record layouts) have no country of citizenship and no education column.

Writes to data/history/ (UTF-8):

perm_by_year.csv
    fiscal_year, cases_decided, certified, denied, withdrawn, median_days,
    p25_days, p75_days, median_days_certified, source_files
    fiscal_year      the file's fiscal year (October 1 to September 30). The
                     file lists cases by the date of the decision; the range of
                     decision dates is checked against the year and printed. A
                     row dated outside the year stays in its file's year and is
                     reported (the FY2013 file has three dated 2013-10-01).
    cases_decided    every data row in the year's file(s), as printed. These
                     are determinations, not distinct applications: a case
                     denied in one year and certified on reconsideration in the
                     next is in both years' files, and a file can list a case
                     twice (the run reports how many rows repeat a case number;
                     they are counted, not removed).
    certified        status "Certified" plus "Certified-Expired" (a
                     certification that was not used within its 180 days; it was
                     still a certification when decided).
    denied, withdrawn  as printed. A status that is none of these four stops
                     the run rather than being dropped.
    median_days, p25_days, p75_days
                     calendar days from received date to decision date, over
                     all decided cases that have both dates and a decision on
                     or after receipt. Quartiles by linear interpolation
                     between the two nearest cases (the usual spreadsheet
                     PERCENTILE). Blank when the year's files carry no
                     received date. A date typed as text is read month first
                     (U.S. order); a cell that is neither a date nor such text
                     is counted as unreadable, never guessed.
    median_days_certified  the same median over certified cases only.
    source_files     the workbook(s), "; " between two.

perm_by_country.csv
    fiscal_year, country_of_citizenship, certified
    Every country, upper-cased and trimmed, otherwise exactly as printed:
    spellings are not merged. A certified case whose cell is empty is counted
    under "(BLANK)". If one of a year's files has the column and another does
    not, the cases of the file without it are counted under
    "(NOT IN SOURCE FILE)", so the rows of a year always add up to that year's
    certified in perm_by_year.csv. A year none of whose files has the column
    has no rows.

perm_by_education.csv
    fiscal_year, minimum_education, certified
    The job's minimum education requirement as printed (None, High School,
    Associate's, Bachelor's, Master's, Doctorate, Other), trimmed only. The
    text "None" is the form's answer "no education required"; an empty cell is
    "(BLANK)". Same rules as the country file for missing columns.

Checks (any failure exits non-zero and nothing is written):
    per file   status and decision-date columns present and unambiguous; one
               sheet with a CASE_STATUS header; status counts sum to rows read; every status is
               one of the four known values; at most 0.1% of dates unreadable;
               at most 1% of decision dates outside the file's fiscal year.
    per year   certified + denied + withdrawn = cases_decided; no negative
               duration is counted; country and education rows add up to
               certified.
The year table printed at the end is for a person to look over.
"""
from __future__ import annotations

import collections
import csv
import datetime
import glob
import itertools
import re
import statistics
import sys
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw" / "dol_oflc"
CATALOG = ROOT / "data" / "catalog"
# where the workbooks too large for git are kept (see the note under Usage)
LARGE = [Path(p) for p in glob.glob(str(Path.home() / "OneDrive*" / "Immigration Data Project" / "dol_oflc"))]
OUT = ROOT / "data" / "history"

# role -> (accepted header names after normalising, required?)
ROLES = {
    "status": (("CASE_STATUS",), True),
    "decision": (("DECISION_DATE",), True),
    "received": (("CASE_RECEIVED_DATE", "RECEIVED_DATE"), False),
    "country": (("COUNTRY_OF_CITIZENSHIP", "COUNTRY_OF_CITZENSHIP"), False),
    "education": (("MINIMUM_EDUCATION", "JOB_INFO_EDUCATION"), False),
    # the two below are read for checks only and never written or printed
    "case": (("CASE_NUMBER", "CASE_NO"), False),
    "apptype": (("APPLICATION_TYPE",), False),
}
# words that, in a header NOT mapped above, are worth showing to a person
NEAR = {"received": "RECEIV", "country": "CITI|CITZ", "education": "EDUCATION",
        "status": "STATUS", "decision": "DECISION"}
# headers that contain one of those words and are known to be something else
# (new form: "did the employer pay for the worker's education", Y/N)
KNOWN_UNRELATED = {"OTHER_REQ_EMP_PAY_EDUCATION"}

STATUS_GROUP = {"certified": "certified", "certified-expired": "certified",
                "denied": "denied", "withdrawn": "withdrawn"}
BLANK = "(BLANK)"
NO_COLUMN = "(NOT IN SOURCE FILE)"
DATE_FORMATS = ("%Y-%m-%d", "%m/%d/%Y", "%Y-%m-%d %H:%M:%S", "%m/%d/%Y %H:%M:%S",
                "%m/%d/%Y %H:%M", "%d-%b-%Y", "%d-%b-%y", "%m/%d/%y")
MAX_BAD_DATE_SHARE = 0.001
MAX_OUTSIDE_FY_SHARE = 0.01

failures: list[str] = []
warnings: list[str] = []


def fail(msg: str) -> None:
    failures.append(msg)
    print(f"  CHECK FAILED: {msg}")


def warn(msg: str) -> None:
    warnings.append(msg)
    print(f"  WARNING: {msg}")


def norm_header(value) -> str:
    return re.sub(r"[^A-Z0-9]+", "_", str(value).upper()).strip("_") if value is not None else ""


def to_date(value):
    """-> (date or None, 'blank' | 'unreadable' | None)."""
    if value is None:
        return None, "blank"
    if isinstance(value, datetime.datetime):
        return value.date(), None
    if isinstance(value, datetime.date):
        return value, None
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None, "blank"
        for fmt in DATE_FORMATS:
            try:
                return datetime.datetime.strptime(text, fmt).date(), None
            except ValueError:
                pass
    return None, "unreadable"      # a number or a string that is not a date: never guessed


def fy_window(fy: int):
    return datetime.date(fy - 1, 10, 1), datetime.date(fy, 9, 30)


def fiscal_year_of(name: str):
    m = re.search(r"FY[ _]?(\d{4}|\d{2})(?!\d)", name, re.I)
    if not m:
        return None
    n = int(m.group(1))
    return n if n > 100 else 2000 + n


# ---------------------------------------------------------------- the manifest
def pick_files(manifest: Path):
    """-> ({fy: [entry, ...]}, [fiscal years with PERM documents but no workbook])."""
    with manifest.open(encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))
    for col in ("title", "ext", "local_path", "status"):
        if not rows or col not in rows[0]:
            sys.exit(f"{manifest.name}: no '{col}' column")
    candidates, documented = [], set()
    for r in rows:
        name = Path(r["local_path"]).name
        if not re.match(r"PERM[ _]", name, re.I):
            continue
        fy = fiscal_year_of(name)
        if fy:
            documented.add(fy)
        if r["ext"].lower() != "xlsx":
            continue
        fy_title = fiscal_year_of(r["title"])
        if fy is None or (fy_title is not None and fy_title != fy):
            sys.exit(f"{manifest.name}: cannot tell the fiscal year of {name!r} "
                     f"(title {r['title']!r})")
        q = re.search(r"_Q([1-4])(?!\d)", name, re.I)
        path = RAW / r["local_path"]
        if not path.is_file():
            for folder in LARGE:
                other = folder / r["local_path"]
                if other.is_file():
                    size = r.get("size_bytes") or r.get("size_bytes_approx") or ""
                    if not str(size).isdigit() or other.stat().st_size != int(size):
                        sys.exit(f"{other}: {other.stat().st_size} bytes, but the manifest lists {size!r}")
                    path = other
                    break
        candidates.append({
            "fy": fy, "name": name, "title": r["title"], "path": path,
            "variant": "new-form file" if re.search(r"new[ _]?form", name, re.I) else "main file",
            "quarter": int(q.group(1)) if q else 5,       # no quarter / EOY = full year
            "period": f"Q{q.group(1)} cumulative" if q else "full year",
            "manifest_status": r["status"], "size": r.get("size_bytes", ""),
        })
    chosen: dict[int, list] = collections.defaultdict(list)
    groups = collections.defaultdict(list)
    for c in candidates:
        groups[(c["fy"], c["variant"])].append(c)
    for (fy, _variant), group in sorted(groups.items()):
        group.sort(key=lambda c: c["quarter"])
        best = group[-1]
        if sum(1 for c in group if c["quarter"] == best["quarter"]) > 1:
            sys.exit(f"FY{fy}: two files for the same period, cannot choose: "
                     + ", ".join(c["name"] for c in group))
        best["superseded"] = [c["name"] for c in group[:-1]]
        chosen[fy].append(best)
    return dict(chosen), sorted(documented - set(chosen))


# ---------------------------------------------------------------- one workbook
def read_workbook(entry: dict, year: dict) -> None:
    """Stream one workbook and add its rows to the fiscal year's tallies."""
    fy, name = entry["fy"], entry["name"]
    print(f"\nFY{fy}  {name}  ({entry['variant']}, {entry['period']})")
    wb = openpyxl.load_workbook(entry["path"], read_only=True)
    try:
        # the data sheet is the one with a CASE_STATUS header near its top. The
        # FY2020 workbook also carries a leftover three-column working sheet
        # ("Sheet1", a case-number lookup); a sheet like that is named, not read.
        with_data, other = [], []
        for ws in wb.worksheets:
            ws.reset_dimensions()          # never trust the sheet's stored size
            top = list(itertools.islice(ws.iter_rows(values_only=True), 10))
            if not top:
                continue
            if any(norm_header(c) in ROLES["status"][0] for row in top for c in row):
                with_data.append(ws)
            else:
                other.append(f"{ws.title!r} ({max(len(row) for row in top)} columns)")
        if len(with_data) != 1:
            fail(f"{name}: expected one sheet with a CASE_STATUS header, found "
                 f"{[ws.title for ws in with_data]}")
            return
        if other:
            warn(f"{name}: not read, no CASE_STATUS header: sheet {', '.join(other)}")
        ws = with_data[0]
        rows = ws.iter_rows(values_only=True)

        # header: the first of the top rows that has a status column
        header, skipped_top = None, 0
        for row in rows:
            if any(norm_header(c) in ROLES["status"][0] for c in row):
                header = [norm_header(c) for c in row]
                printed = ["" if c is None else str(c) for c in row]
                break
            skipped_top += 1
            if skipped_top >= 10:
                break
        if header is None:
            fail(f"{name}: no CASE_STATUS header in the first 10 rows of sheet {ws.title!r}")
            return
        col: dict[str, int | None] = {}
        mapping = []
        for role, (names, required) in ROLES.items():
            hits = [i for i, h in enumerate(header) if h in names]
            if len(hits) > 1:
                fail(f"{name}: {len(hits)} columns for {role}: {[printed[i] for i in hits]}")
                return
            col[role] = hits[0] if hits else None
            if required and not hits:
                fail(f"{name}: no {role} column ({' / '.join(names)})")
                return
            if role in ("case", "apptype"):
                continue
            mapping.append(f"{role}={printed[hits[0]]!r}" if hits else f"{role}=NONE")
        print(f"  sheet {ws.title!r}, {len(header)} columns, header on row {skipped_top + 1}")
        print("  mapping: " + ", ".join(mapping))
        for role, pattern in NEAR.items():
            used = col.get(role)
            others = [printed[i] for i, h in enumerate(header)
                      if i != used and re.search(pattern, h)]
            if others:
                print(f"  other headers mentioning {role} (not used): {others}")
            unknown = [o for o in others if norm_header(o) not in KNOWN_UNRELATED]
            if used is None and unknown and role in ("received", "country", "education"):
                warn(f"{name}: no {role} column was mapped, but see {unknown}")

        s_i, d_i, r_i = col["status"], col["decision"], col["received"]
        c_i, e_i, k_i, a_i = col["country"], col["education"], col["case"], col["apptype"]
        lo, hi = fy_window(fy)
        n_rows = n_empty = 0
        status_printed = collections.Counter()
        apptypes = collections.Counter()
        groups = collections.Counter()
        dec_blank = dec_bad = rec_blank = rec_bad = negative = both = outside = 0
        dec_min = dec_max = None
        repeats = 0
        seen = year["case_numbers"]
        dur_all, dur_cert = year["dur_all"], year["dur_cert"]

        def cell(row, i):
            return row[i] if i is not None and i < len(row) else None

        for row in rows:
            if not any(v is not None and v != "" for v in row):
                n_empty += 1
                continue
            n_rows += 1
            raw_status = cell(row, s_i)
            status = BLANK if raw_status is None or not str(raw_status).strip() \
                else str(raw_status).strip()
            status_printed[status] += 1
            group = STATUS_GROUP.get(re.sub(r"\s*-\s*", "-", status).casefold(), "other")
            groups[group] += 1
            if a_i is not None:
                v = cell(row, a_i)
                apptypes[BLANK if v is None or not str(v).strip() else str(v).strip()] += 1
            if k_i is not None:
                v = cell(row, k_i)
                if v is not None:
                    if v in seen:
                        repeats += 1
                    seen.add(v)

            dec, why = to_date(cell(row, d_i))
            if why == "blank":
                dec_blank += 1
            elif why:
                dec_bad += 1
            else:
                dec_min = dec if dec_min is None or dec < dec_min else dec_min
                dec_max = dec if dec_max is None or dec > dec_max else dec_max
                if not lo <= dec <= hi:
                    outside += 1
            if r_i is not None:
                rec, why = to_date(cell(row, r_i))
                if why == "blank":
                    rec_blank += 1
                elif why:
                    rec_bad += 1
                if dec is not None and rec is not None:
                    both += 1
                    days = (dec - rec).days
                    if days < 0:
                        negative += 1
                    else:
                        dur_all.append(days)
                        if group == "certified":
                            dur_cert.append(days)

            if group == "certified":
                if c_i is not None:
                    v = cell(row, c_i)
                    year["country"][BLANK if v is None or not str(v).strip()
                                    else str(v).strip().upper()] += 1
                if e_i is not None:
                    v = cell(row, e_i)      # the text "None" is an answer; empty is not
                    year["education"][BLANK if v is None or not str(v).strip()
                                      else str(v).strip()] += 1
    finally:
        wb.close()

    # ---- what was read, and the per-file checks
    print(f"  rows read: {n_rows:,}" + (f"  (empty rows skipped: {n_empty:,})" if n_empty else ""))
    print("  rows per case status: "
          + ", ".join(f"{k} {v:,}" for k, v in sorted(status_printed.items())))
    if sum(status_printed.values()) != n_rows or sum(groups.values()) != n_rows:
        fail(f"{name}: status counts sum to {sum(status_printed.values()):,}, "
             f"rows read {n_rows:,}")
    else:
        print(f"  status counts sum to rows read: yes ({n_rows:,})")
    if n_rows == 0:
        fail(f"{name}: no data rows")
        return
    if groups["other"]:
        fail(f"{name}: {groups['other']:,} rows with a status that is not Certified, "
             f"Certified-Expired, Denied or Withdrawn")
    if apptypes:
        print("  rows per APPLICATION_TYPE (printed only): "
              + ", ".join(f"{k} {v:,}" for k, v in apptypes.most_common()))
    if k_i is not None and repeats:
        warn(f"{name}: {repeats:,} rows repeat a case number already read this fiscal "
             f"year (counted as printed, not removed)")
    print(f"  decision date: min {dec_min}  max {dec_max}  "
          f"(fiscal year is {lo} to {hi}); outside the year {outside:,}, "
          f"blank {dec_blank:,}, unreadable {dec_bad:,}")
    if dec_min is None:
        fail(f"{name}: no readable decision date")
    elif outside / n_rows > MAX_OUTSIDE_FY_SHARE:
        fail(f"{name}: {outside:,} of {n_rows:,} decision dates fall outside FY{fy}")
    elif outside:
        warn(f"{name}: {outside:,} decision dates fall outside FY{fy} "
             f"(kept in FY{fy}, the file's year)")
    if (dec_bad + rec_bad) / n_rows > MAX_BAD_DATE_SHARE:
        fail(f"{name}: {dec_bad:,} decision and {rec_bad:,} received dates unreadable")
    elif dec_bad + rec_bad:
        warn(f"{name}: {dec_bad:,} decision and {rec_bad:,} received dates unreadable (skipped)")
    if r_i is None:
        print("  received date: NO COLUMN in this file -> no durations from it")
        year["rows_no_received_col"] += n_rows
    else:
        print(f"  rows with both dates: {both:,} of {n_rows:,} ({both / n_rows:.1%}); "
              f"received blank {rec_blank:,}, unreadable {rec_bad:,}; "
              f"negative durations skipped {negative:,}; "
              f"durations counted {both - negative:,}")
        year["has_received"] = True
    year["rows"] += n_rows
    for g, n in groups.items():
        year["groups"][g] += n
    year["negative"] += negative
    year["no_both"] += n_rows - both if r_i is not None else 0
    year["outside"] += outside
    year["dec_min"] = min(filter(None, (year["dec_min"], dec_min)), default=None)
    year["dec_max"] = max(filter(None, (year["dec_max"], dec_max)), default=None)
    for role, key in (("country", "country"), ("education", "education")):
        if col[role] is None:
            year[f"{key}_missing_files"].append(name)
            year[f"{key}_missing_certified"] += groups["certified"]
        else:
            year[f"{key}_files"].append(name)
    year["files"].append(name)


def quartiles(values: list[int]):
    if not values:
        return None, None, None
    if len(values) == 1:
        return values[0], values[0], values[0]
    q1, q2, q3 = statistics.quantiles(values, n=4, method="inclusive")
    return q1, q2, q3


def fmt(x) -> str:
    return "" if x is None else f"{x:g}"


# ---------------------------------------------------------------- main
def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args = sys.argv[1:]
    if "--large" in args:
        LARGE[:] = [Path(args[args.index("--large") + 1])]
    if "--manifest" in args:
        manifest = Path(args[args.index("--manifest") + 1])
    else:
        found = sorted(CATALOG.glob("dol_oflc_manifest_*.csv"))
        if not found:
            sys.exit(f"no dol_oflc_manifest_*.csv in {CATALOG}")
        manifest = found[-1]
    print(f"manifest: {manifest.name}")
    chosen, no_workbook = pick_files(manifest)
    if not chosen:
        sys.exit("the manifest lists no PERM workbook")

    print("\nFiles chosen per fiscal year")
    for fy in sorted(chosen):
        for e in chosen[fy]:
            on_disk = e["path"].is_file()
            e["on_disk"] = on_disk
            extra = f"; not used: {e['superseded']}" if e["superseded"] else ""
            print(f"  FY{fy}  {e['name']:<48} {e['variant']:<13} {e['period']:<14} "
                  f"{'on disk' if on_disk else 'NOT ON DISK'} "
                  f"(manifest: {e['manifest_status']}, {e['size']} bytes){extra}")
    if no_workbook:
        print("  PERM documents but no workbook in the manifest for: "
              + ", ".join(f"FY{fy}" for fy in no_workbook))

    years = {}
    for fy in sorted(chosen):
        present = [e for e in chosen[fy] if e["on_disk"]]
        if not present:
            continue
        y = {"rows": 0, "groups": collections.Counter(), "dur_all": [], "dur_cert": [],
             "negative": 0, "no_both": 0, "rows_no_received_col": 0, "has_received": False,
             "outside": 0, "dec_min": None, "dec_max": None, "files": [],
             "country": collections.Counter(), "education": collections.Counter(),
             "country_files": [], "education_files": [],
             "country_missing_files": [], "education_missing_files": [],
             "country_missing_certified": 0, "education_missing_certified": 0,
             "case_numbers": set(),
             "missing": [e["name"] for e in chosen[fy] if not e["on_disk"]]}
        for e in present:
            read_workbook(e, y)
        y["case_numbers"] = None           # never kept, never written
        years[fy] = y

    # ---- per-year checks and rows
    year_rows, country_rows, education_rows = [], [], []
    print("\nPer-year checks")
    for fy, y in sorted(years.items()):
        if not y["files"]:
            continue
        g = y["groups"]
        if g["certified"] + g["denied"] + g["withdrawn"] != y["rows"]:
            fail(f"FY{fy}: certified + denied + withdrawn = "
                 f"{g['certified'] + g['denied'] + g['withdrawn']:,}, rows {y['rows']:,}")
        if any(d < 0 for d in y["dur_all"]) or any(d < 0 for d in y["dur_cert"]):
            fail(f"FY{fy}: a negative duration was counted")
        p25, med, p75 = quartiles(y["dur_all"])
        _, med_cert, _ = quartiles(y["dur_cert"])
        y["stats"] = (med, p25, p75, med_cert)
        notes = []
        if not y["has_received"]:
            notes.append("no received-date column: duration fields left blank")
        else:
            notes.append(f"durations from {len(y['dur_all']):,} of {y['rows']:,} cases "
                         f"(negative skipped {y['negative']:,}, a date blank or unreadable "
                         f"{y['no_both']:,}, in a file without a received column "
                         f"{y['rows_no_received_col']:,}); longest {max(y['dur_all'], default=0):,} days")
        for key, label, out in (("country", "country", country_rows),
                                ("education", "education", education_rows)):
            counts = collections.Counter(y[key])
            if not y[f"{key}_files"]:
                notes.append(f"no {label} column: no {label} rows")
                continue
            if y[f"{key}_missing_files"]:
                counts[NO_COLUMN] += y[f"{key}_missing_certified"]
                notes.append(f"{label} column missing from {y[f'{key}_missing_files']}: "
                             f"{y[f'{key}_missing_certified']:,} certified cases under {NO_COLUMN}")
            if sum(counts.values()) != g["certified"]:
                fail(f"FY{fy}: {label} rows add up to {sum(counts.values()):,}, "
                     f"certified {g['certified']:,}")
            if counts[BLANK]:
                notes.append(f"{counts[BLANK]:,} certified cases with an empty {label} cell")
            if not y["missing"]:
                out.extend([fy, k, n] for k, n in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])))
            notes.append(f"{len(counts)} {label} values")
        print(f"  FY{fy}: " + "; ".join(notes))
        if y["missing"]:
            print(f"  FY{fy}: PARTIAL, not written: {y['missing']} not on disk")
            continue
        year_rows.append([fy, y["rows"], g["certified"], g["denied"], g["withdrawn"],
                          fmt(med), fmt(p25), fmt(p75), fmt(med_cert), "; ".join(y["files"])])

    # ---- the table for a person to look over
    print("\nYear table (to look over; certified was roughly 60,000-120,000 a year in the "
          "2010s,\nmedians a few months, over a year in the 2020s)")
    print(f"  {'FY':<6}{'decided':>9}{'certified':>10}{'denied':>8}{'withdrawn':>10}"
          f"{'median':>8}{'p25':>7}{'p75':>7}{'med cert':>9}  decision dates            note")
    for fy in sorted(chosen):
        y = years.get(fy)
        if y is None or not y["files"]:
            print(f"  {fy:<6}{'-':>9}{'-':>10}{'-':>8}{'-':>10}{'-':>8}{'-':>7}{'-':>7}{'-':>9}  "
                  f"{'':<25} NOT ON DISK: " + ", ".join(e["name"] for e in chosen[fy]))
            continue
        g = y["groups"]
        med, p25, p75, med_cert = y.get("stats", (None,) * 4)
        note = "written" if not y["missing"] else \
            "PARTIAL, NOT WRITTEN (missing " + ", ".join(y["missing"]) + ")"
        print(f"  {fy:<6}{y['rows']:>9,}{g['certified']:>10,}{g['denied']:>8,}{g['withdrawn']:>10,}"
              f"{fmt(med) or '-':>8}{fmt(p25) or '-':>7}{fmt(p75) or '-':>7}{fmt(med_cert) or '-':>9}  "
              f"{y['dec_min']} to {y['dec_max']}  {note}")
    for fy in no_workbook:
        print(f"  {fy:<6} no workbook listed in the manifest")

    not_written = [fy for fy in sorted(chosen) if fy not in years or years[fy]["missing"]]
    if not_written:
        warn("fiscal years NOT in the CSVs because a workbook is not on disk: "
             + ", ".join(f"FY{fy}" for fy in not_written))
    if not education_rows:
        warn("no workbook on disk has a minimum-education column: "
             "perm_by_education.csv has a header and no rows")

    if failures:
        print(f"\n{len(failures)} CHECK(S) FAILED - nothing written:")
        for f in failures:
            print(f"  - {f}")
        return 1

    OUT.mkdir(parents=True, exist_ok=True)
    for fname, header, rows in (
        ("perm_by_year.csv", ["fiscal_year", "cases_decided", "certified", "denied", "withdrawn",
                              "median_days", "p25_days", "p75_days", "median_days_certified",
                              "source_files"], year_rows),
        ("perm_by_country.csv", ["fiscal_year", "country_of_citizenship", "certified"], country_rows),
        ("perm_by_education.csv", ["fiscal_year", "minimum_education", "certified"], education_rows),
    ):
        with (OUT / fname).open("w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh, lineterminator="\n")
            w.writerow(header)
            w.writerows(rows)
        print(f"wrote data/history/{fname}: {len(rows):,} rows")
    print(f"\nall checks passed; {len(warnings)} warning(s)" + (":" if warnings else ""))
    for w_ in warnings:
        print(f"  - {w_}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
