"""Prevailing wage determinations for PERM: how many, and how long they took.

One-time tool (rerun when another fiscal year's workbook is added to the
archive). Before an employer can recruit and file a PERM application
(Form ETA-9089, see extract_perm.py) it must ask the Labor Department's
National Prevailing Wage Center what the job has to pay: a prevailing wage
determination, Form ETA-9141. The Office of Foreign Labor Certification (OFLC)
publishes one or two "PW Disclosure Data" workbooks per fiscal year (earlier
years: "PW Case Data", "PW_FYnnnn"), one row per request. They are public, kept
verbatim under data/raw/dol_oflc/ and listed in
data/catalog/dol_oflc_manifest_*.csv.

Usage:  python tools/extract_prevailing_wage.py [--manifest FILE] [--large DIR] [--jobs N]

    --jobs N   read N workbooks at a time (default 4).

Workbooks over 50 MB are not in the repository; they are in the author's
OneDrive ("Immigration Data Project/dol_oflc"), the same arrangement as the
PERM workbooks (see extract_perm.py). A workbook is used only if its size is
the size the manifest lists, wherever it is found.

Only aggregates are written. No case-level row, case number, employer name or
anything else that identifies an employer or a person leaves this script, on
disk or on screen. Case numbers are held in memory while the workbooks are
read, only to count a request once, and are dropped before anything is written.

Which file stands for a fiscal year
    Every .xlsx in the manifest whose name starts with "PW_" or "PWD_" is a
    candidate, except the "PW_Worksites" files (additional worksites of the
    same requests: not used). The fiscal year comes from "FYnn" / "FYnnnn" in
    the name, as in extract_perm.py; of several quarterly cumulative files the
    latest is used. FY2021, FY2022 and FY2023 have two files, "old form" and
    "revised form" (the Form ETA-9141 changed in 2021): different requests, so
    they are added together. A fiscal year is written only when every file the
    manifest lists for it is on disk.

Columns are found by header name, never by position, and the mapping is printed
for every file. Names are compared after upper-casing and turning every run of
non-alphanumerics into "_". The names come from DOL's record layouts kept
beside the workbooks:
    visa class     VISA_CLASS; APPLICATION_TYPE in FY2010 (its layout: "type of
                   visa classification supported by the employer request")
    status         CASE_STATUS; STATUS in FY2011 and FY2015
    received       RECEIVED_DATE (FY2020 on: "date the application was received
                   at OFLC") or SUBMIT_DATE (FY2015-FY2019: "date request for
                   wage was submitted")
    determination  DETERMINATION_DATE (FY2016 on), PW_DETERMINATION_DATE
                   (FY2010-FY2012, FY2014), PW_DETERM_DATE (FY2013): "the date
                   on which [OFLC] issued a prevailing wage determination"
    FY2015 is the exception: its workbook's column names are not those of its
    record layout. The layout describes SUBMIT_DATE and DETERMINATION_DATE; the
    workbook has SUBMIT_DATE and DETERMINATION_ISSUED (and, further right,
    DATE_REQUEST_RECIEVED and PREVAIL_WAGE_DETERM_DATE). DETERMINATION_ISSUED
    is used, and the run prints how often it equals PREVAIL_WAGE_DETERM_DATE.
    The FY2010-FY2014 workbooks have no received or submitted date at all, so
    those years have a count and no day fields. (Their case numbers contain a
    Julian date, which the layouts describe as part of the number's format but
    not as the date of filing. It is not a stand-in for the received date: in
    the FY2015-FY2019 files, which have both, it is the submitted date for
    about two rows in three and earlier than it for nearly all the rest (by
    more than a week for 12% to 17% of rows). The run prints what that date
    would give for FY2010-FY2014, for a person to judge, and does not write
    it.)
    The FY2010 workbook lists only determinations dated from March 4, 2010 on,
    so its count is not a full year's; the row's note says so.

Which rows are counted
    A file lists every request whose initial determination OR whose later
    redetermination or Center Director review fell in the fiscal year. A row
    is counted when all of these hold:
    - its visa class is PERM (exactly; requests for H-1B, H-2B, CW-1 and the
      rest are left out);
    - its status is not Withdrawn (the withdrawn rows are left out whether or
      not they carry a determination date);
    - it has a determination date, and that date falls in the file's fiscal
      year. A row whose determination is dated before the file's year is in
      the file only because of a later redetermination or Center Director
      review, and is left out. (Of the 3,767 such rows in the FY2010-FY2025
      files, all but 21 have a redetermination or review status; the 21, in
      the FY2021 and FY2022 old-form files, are marked "Determination
      Issued" with an earlier date.) The run reports how many such rows there
      are and how many of them were found among the counted requests of
      earlier files. In the FY2011-FY2014 files all of them were. From FY2015
      on most were not (2,425 rows in eleven years, at most 0.35% of a year's
      count): those requests are not listed in the file of the year of their
      determination, so their first determination is in no year's count. Why
      the earlier file leaves them out is not stated in the layouts.
    A request (case number) is counted once: if it is listed more than once,
    the earliest determination date is kept. (The FY2010-FY2012 files list a
    redetermined request twice, once as issued and once as reviewed.)

Writes data/history/prevailing_wage_by_year.csv (UTF-8):
    fiscal_year     fiscal year (October 1 to September 30) of the
                    determination date
    determinations  PERM requests counted as above
    median_days, p25_days, p75_days
                    calendar days from the received (submitted) date to the
                    determination date, over the counted requests that have
                    both dates and a determination on or after receipt.
                    Quartiles by linear interpolation, as in perm_by_year.csv.
                    Blank when the year's files have no received date.
    source_files    the workbook(s), "; " between two
    note            what a reader of that row needs to know

Checks (any failure exits non-zero and nothing is written):
    per file   one sheet with a status header; visa class, status and
               determination-date columns present and unambiguous; the file's
               size is the manifest's; some PERM rows; no visa class that
               contains "PERM" other than "PERM" itself; at most 0.1% of dates
               unreadable; at most 1% of PERM determination dates after the
               file's fiscal year.
    per year   the counted requests add up; no negative duration is counted;
               p25 <= median <= p75.
The year table printed at the end is for a person to look over.
"""
from __future__ import annotations

import collections
import csv
import datetime
import itertools
import multiprocessing
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import extract_perm as ep          # noqa: E402  header names, date reading, quartiles, folders

import openpyxl                    # noqa: E402

OUT_NAME = "prevailing_wage_by_year.csv"

# role -> (accepted header names after normalising, required?)
ROLES = {
    "visa": (("VISA_CLASS", "APPLICATION_TYPE"), True),
    "status": (("CASE_STATUS", "STATUS"), True),
    "determination": (("DETERMINATION_DATE", "PW_DETERMINATION_DATE", "PW_DETERM_DATE",
                       "DETERMINATION_ISSUED"), True),
    "received": (("RECEIVED_DATE", "SUBMIT_DATE"), False),
    # the rest are read for checks and counts only
    "determination_2": (("PREVAIL_WAGE_DETERM_DATE",), False),
    "received_2": (("DATE_REQUEST_RECIEVED",), False),
    "case": (("CASE_NUMBER",), False),
}
OFF_LAYOUT = {"DETERMINATION_ISSUED"}      # a name the file's own record layout does not have
PERM = "PERM"
MAX_BAD_DATE_SHARE = 0.001
MAX_AFTER_YEAR_SHARE = 0.01
CASE_JULIAN = re.compile(r"^P-\d{3}-(\d{2})(\d{3})-\d+$")


# ---------------------------------------------------------------- the manifest
def pick_files(manifest: Path):
    """-> {fy: [entry, ...]}: the workbook(s) that stand for each fiscal year."""
    with manifest.open(encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))
    for col in ("title", "ext", "local_path", "status", "size_bytes"):
        if not rows or col not in rows[0]:
            sys.exit(f"{manifest.name}: no '{col}' column")
    candidates = []
    for r in rows:
        name = Path(r["local_path"]).name
        if not re.match(r"PWD?[ _]", name, re.I) or re.search(r"worksite", name, re.I):
            continue
        if r["ext"].lower() != "xlsx":
            continue
        fy, fy_title = ep.fiscal_year_of(name), ep.fiscal_year_of(r["title"])
        if fy is None or (fy_title is not None and fy_title != fy):
            sys.exit(f"{manifest.name}: cannot tell the fiscal year of {name!r} (title {r['title']!r})")
        q = re.search(r"_Q([1-4])(?!\d)", name, re.I)
        path, where = ep.RAW / r["local_path"], "repository"
        if not path.is_file():
            for folder in ep.LARGE:
                if (folder / r["local_path"]).is_file():
                    path, where = folder / r["local_path"], "large-file folder"
                    break
        size = r["size_bytes"]
        if path.is_file() and (not str(size).isdigit() or path.stat().st_size != int(size)):
            sys.exit(f"{path}: {path.stat().st_size} bytes, but the manifest lists {size!r}")
        variant = "old form" if re.search(r"old[ _]?form", name, re.I) else \
            "revised form" if re.search(r"revised[ _]?form", name, re.I) else "main file"
        candidates.append({
            "fy": fy, "name": name, "path": path, "where": where, "variant": variant,
            "quarter": int(q.group(1)) if q else 5,
            "period": f"Q{q.group(1)} cumulative" if q else "full year",
            "manifest_status": r["status"], "size": size,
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
    return dict(chosen)


# ---------------------------------------------------------------- one workbook
def read_workbook(entry: dict) -> dict:
    """Stream one workbook; return counts, and for the counted PERM rows one
    small tuple each (case number, determination, received) that goes back to
    the parent process in memory and is never written or printed."""
    fy, name = entry["fy"], entry["name"]
    res: dict = {"name": name, "fy": fy, "log": [], "failures": [], "warnings": []}
    log = res["log"].append

    def fail(msg):
        res["failures"].append(msg)
        log(f"  CHECK FAILED: {msg}")

    def warn(msg):
        res["warnings"].append(msg)
        log(f"  WARNING: {msg}")

    log(f"\nFY{fy}  {name}  ({entry['variant']}, {entry['period']})")
    status_names = ROLES["status"][0]
    wb = openpyxl.load_workbook(entry["path"], read_only=True)
    try:
        with_data, other = [], []
        for ws in wb.worksheets:
            ws.reset_dimensions()          # never trust the sheet's stored size
            top = list(itertools.islice(ws.iter_rows(values_only=True), 10))
            if not top:
                continue
            if any(ep.norm_header(c) in status_names for row in top for c in row):
                with_data.append(ws)
            else:
                other.append(f"{ws.title!r} ({max(len(row) for row in top)} columns)")
        if len(with_data) != 1:
            fail(f"{name}: expected one sheet with a status header, found "
                 f"{[ws.title for ws in with_data]}")
            return res
        if other:
            warn(f"{name}: not read, no status header: sheet {', '.join(other)}")
        ws = with_data[0]
        rows = ws.iter_rows(values_only=True)
        header, skipped_top = None, 0
        for row in rows:
            if any(ep.norm_header(c) in status_names for c in row):
                header = [ep.norm_header(c) for c in row]
                printed = ["" if c is None else str(c) for c in row]
                break
            skipped_top += 1
            if skipped_top >= 10:
                break
        if header is None:
            fail(f"{name}: no status header in the first 10 rows of sheet {ws.title!r}")
            return res
        col: dict[str, int | None] = {}
        mapping, off_layout = [], []
        for role, (names, required) in ROLES.items():
            hits = [i for i, h in enumerate(header) if h in names]
            if len(hits) > 1:
                fail(f"{name}: {len(hits)} columns for {role}: {[printed[i] for i in hits]}")
                return res
            col[role] = hits[0] if hits else None
            if required and not hits:
                fail(f"{name}: no {role} column ({' / '.join(names)})")
                return res
            if hits and header[hits[0]] in OFF_LAYOUT:
                off_layout.append(printed[hits[0]])
            if role == "case":
                mapping.append("case number=" + ("found (used in memory only)" if hits else "NONE"))
            elif not role.endswith("_2"):
                mapping.append(f"{role}={printed[hits[0]]!r}" if hits else f"{role}=NONE")
        log(f"  sheet {ws.title!r}, {len(header)} columns, header on row {skipped_top + 1}")
        log("  mapping: " + ", ".join(mapping))
        others = [printed[i] for i, h in enumerate(header)
                  if i not in col.values() and re.search(r"DATE|RECEIV|RECIEV|SUBMIT|ISSUED|ASSIGNED|SENT_TO", h)
                  and not re.search(r"EXPIR|SURVEY", h)]
        if others:
            log(f"  other date-like headers (not used): {others}")
        if off_layout:
            warn(f"{name}: {off_layout} is not a name in this year's record layout "
                 f"(see the docstring); used as the determination date")

        v_i, s_i, d_i, r_i = col["visa"], col["status"], col["determination"], col["received"]
        d2_i, r2_i, k_i = col["determination_2"], col["received_2"], col["case"]
        lo, hi = ep.fy_window(fy)
        n_rows = n_empty = 0
        visa_counts = collections.Counter()
        status_counts = collections.Counter()      # PERM rows, as printed
        left_out = collections.Counter()
        counted_status = collections.Counter()
        det_bad = rec_bad = rec_blank = 0
        det_min = det_max = None
        det2 = collections.Counter()
        rec2 = collections.Counter()
        julian = collections.Counter()
        julian_days = collections.Counter()        # days from the case number's date to determination
        counted, earlier = [], []

        def cell(row, i):
            return row[i] if i is not None and i < len(row) else None

        for row in rows:
            if not any(v is not None and v != "" for v in row):
                n_empty += 1
                continue
            n_rows += 1
            raw = cell(row, v_i)
            visa = ep.BLANK if raw is None or not str(raw).strip() else str(raw).strip().upper()
            visa_counts[visa] += 1
            if visa != PERM:
                continue
            raw = cell(row, s_i)
            status = ep.BLANK if raw is None or not str(raw).strip() else str(raw).strip()
            status_counts[status] += 1
            det, why = ep.to_date(cell(row, d_i))
            if why == "unreadable":
                det_bad += 1
            if status.casefold().startswith("withdraw"):
                left_out["withdrawn" + (", with a determination date" if det else "")] += 1
                continue
            if det is None:
                left_out["no determination date"] += 1
                continue
            key = cell(row, k_i)
            key = str(key).strip().upper() if key is not None and str(key).strip() else None
            if det < lo:
                left_out["determined before the file's year (redetermination or review only)"] += 1
                earlier.append(key)
                continue
            if det > hi:
                left_out["determination dated after the file's year"] += 1
                continue
            counted_status[status] += 1
            det_min = det if det_min is None or det < det_min else det_min
            det_max = det if det_max is None or det > det_max else det_max
            rec = None
            if r_i is not None:
                rec, why = ep.to_date(cell(row, r_i))
                if why == "blank":
                    rec_blank += 1
                elif why:
                    rec_bad += 1
            if d2_i is not None:
                other_det, why = ep.to_date(cell(row, d2_i))
                det2["blank or unreadable" if other_det is None else
                     "same day" if other_det == det else "different day"] += 1
            if r2_i is not None and rec is not None:
                other_rec, why = ep.to_date(cell(row, r2_i))
                rec2["blank or unreadable" if other_rec is None else
                     "same day" if other_rec == rec else "different day"] += 1
            m = CASE_JULIAN.match(key) if key else None
            if m and 1 <= int(m.group(2)) <= 366:
                in_number = datetime.date(2000 + int(m.group(1)), 1, 1) \
                    + datetime.timedelta(days=int(m.group(2)) - 1)
                if rec is not None:
                    gap = (rec - in_number).days
                    julian["same day as received" if gap == 0 else
                           "1-7 days before received" if 0 < gap <= 7 else
                           "more than 7 days before received" if gap > 7 else "after received"] += 1
                else:
                    julian_days[(det - in_number).days] += 1
            else:
                julian["no date in the case number"] += 1
            counted.append((key, det.toordinal(), rec.toordinal() if rec else None))
    finally:
        wb.close()

    log(f"  rows read: {n_rows:,}" + (f"  (empty rows skipped: {n_empty:,})" if n_empty else ""))
    log("  rows per visa class: " + ", ".join(f"{k} {v:,}" for k, v in visa_counts.most_common()))
    odd = [k for k in visa_counts if PERM in k and k != PERM]
    if odd:
        fail(f"{name}: visa class values that contain PERM but are not PERM: {odd}")
    n_perm = visa_counts[PERM]
    if not n_perm:
        fail(f"{name}: no PERM rows")
        return res
    log("  PERM rows per status: " + ", ".join(f"{k} {v:,}" for k, v in status_counts.most_common()))
    log("  PERM rows left out: " + (", ".join(f"{k} {v:,}" for k, v in left_out.most_common()) or "none"))
    log(f"  PERM rows counted: {len(counted):,} (" + ", ".join(
        f"{k} {v:,}" for k, v in counted_status.most_common()) + ")")
    log(f"  determination date of the counted rows: {det_min} to {det_max}  (fiscal year is {lo} to {hi})")
    if sum(left_out.values()) + len(counted) != n_perm:
        fail(f"{name}: counted {len(counted):,} + left out {sum(left_out.values()):,} "
             f"is not the {n_perm:,} PERM rows")
    if (det_bad + rec_bad) / n_perm > MAX_BAD_DATE_SHARE:
        fail(f"{name}: {det_bad:,} determination and {rec_bad:,} received dates unreadable")
    elif det_bad + rec_bad:
        warn(f"{name}: {det_bad:,} determination and {rec_bad:,} received dates unreadable (skipped)")
    after = left_out["determination dated after the file's year"]
    if after / n_perm > MAX_AFTER_YEAR_SHARE:
        fail(f"{name}: {after:,} of {n_perm:,} PERM determination dates fall after FY{fy}")
    elif after:
        warn(f"{name}: {after:,} PERM determination dates fall after FY{fy} (left out)")
    if r_i is None:
        log("  received date: NO COLUMN in this file -> a count, no day fields")
    else:
        log(f"  received date of the counted rows: blank {rec_blank:,}, unreadable {rec_bad:,}")
    if det2:
        log("  determination date against PREVAIL_WAGE_DETERM_DATE (counted rows): "
            + ", ".join(f"{k} {v:,}" for k, v in det2.most_common()))
    if rec2:
        log("  received date against DATE_REQUEST_RECIEVED (counted rows): "
            + ", ".join(f"{k} {v:,}" for k, v in rec2.most_common()))
    if julian:
        log("  date inside the case number (counted rows; printed only): "
            + ", ".join(f"{k} {v:,}" for k, v in julian.most_common()))
    if julian_days:
        q1, q2, q3 = ep.quartiles(list(itertools.chain.from_iterable(
            itertools.repeat(d, n) for d, n in julian_days.items() if d >= 0)))
        log(f"  days from the date inside the case number to determination (printed only, NOT "
            f"written: the layouts do not call it the filing date): median {ep.fmt(q2)}, "
            f"p25 {ep.fmt(q1)}, p75 {ep.fmt(q3)}, over {sum(n for d, n in julian_days.items() if d >= 0):,} rows")
    res.update({"has_received": r_i is not None, "off_layout": off_layout, "n_perm": n_perm,
                "det_min": det_min, "det_max": det_max,
                "left_out": dict(left_out), "counted": counted, "earlier": earlier})
    return res


# ---------------------------------------------------------------- main
def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args = sys.argv[1:]

    def option(flag):
        return args[args.index(flag) + 1] if flag in args else None

    failures: list[str] = []
    warnings: list[str] = []
    if option("--large"):
        ep.LARGE[:] = [Path(option("--large"))]
    if option("--manifest"):
        manifest = Path(option("--manifest"))
    else:
        found = sorted(ep.CATALOG.glob("dol_oflc_manifest_*.csv"))
        if not found:
            sys.exit(f"no dol_oflc_manifest_*.csv in {ep.CATALOG}")
        manifest = found[-1]
    print(f"manifest: {manifest.name}")
    chosen = pick_files(manifest)
    if not chosen:
        sys.exit("the manifest lists no prevailing wage workbook")
    print("\nFiles chosen per fiscal year")
    for fy in sorted(chosen):
        for e in chosen[fy]:
            e["on_disk"] = e["path"].is_file()
            extra = f"; not used: {e['superseded']}" if e["superseded"] else ""
            print(f"  FY{fy}  {e['name']:<48} {e['variant']:<13} {e['period']:<14} "
                  f"{'on disk, ' + e['where'] if e['on_disk'] else 'NOT ON DISK'} "
                  f"(manifest: {e['manifest_status']}, {e['size']} bytes){extra}")

    entries = [e for fy in sorted(chosen) for e in chosen[fy] if e["on_disk"]]
    jobs = max(1, int(option("--jobs") or 4))
    order = sorted(range(len(entries)), key=lambda i: -entries[i]["path"].stat().st_size)
    results: list = [None] * len(entries)
    if jobs == 1:
        for i in order:
            results[i] = read_workbook(entries[i])
            print(f"  read {entries[i]['name']}", flush=True)
    else:
        with multiprocessing.Pool(min(jobs, len(entries))) as pool:
            tasks = [(i, pool.apply_async(read_workbook, (entries[i],))) for i in order]
            for i, task in tasks:
                results[i] = task.get()
                print(f"  read {entries[i]['name']}", flush=True)
    for res in results:
        print("\n".join(res["log"]))
        failures.extend(res["failures"])
        warnings.extend(res["warnings"])
    if failures:
        print(f"\n{len(failures)} CHECK(S) FAILED - nothing written:")
        for f in failures:
            print(f"  - {f}")
        return 1

    # ---- one request, one count: the earliest determination date is kept
    book: dict = {}              # case number -> (determination ordinal, received ordinal, file index)
    nameless = []
    repeats = collections.Counter()
    for i, res in enumerate(results):
        for key, det, rec in res.pop("counted"):
            if key is None:
                nameless.append((det, rec, i))
                continue
            have = book.get(key)
            if have is None:
                book[key] = (det, rec, i)
                continue
            other = results[have[2]]["name"]
            repeats[(res["name"], "the same file" if have[2] == i else other,
                     "same determination date" if have[0] == det else "different determination date")] += 1
            if det < have[0]:
                book[key] = (det, rec, i)
    print("\nRequests listed more than once among the counted rows (counted once, earliest "
          "determination kept)")
    if not repeats:
        print("  none")
    for (file_name, where, kind), n in sorted(repeats.items()):
        print(f"  {file_name}: {n:,} rows repeat a case number already counted in {where}, {kind}")
    print("\nRows left out because their determination is dated before the file's year: were "
          "they counted in an earlier file?")
    for res in results:
        earlier = res.pop("earlier")
        if not earlier:
            continue
        found_n = sum(1 for key in earlier if key is not None and key in book)
        print(f"  {res['name']}: {len(earlier):,} such rows, {found_n:,} found among the counted "
              f"requests, {len(earlier) - found_n:,} not found")
        res["earlier_not_found"] = len(earlier) - found_n

    years: dict = {}
    for det, rec, i in itertools.chain(book.values(), nameless):
        d = datetime.date.fromordinal(det)
        fy = d.year + 1 if d.month >= 10 else d.year
        y = years.setdefault(fy, {"n": 0, "days": [], "negative": 0, "no_received": 0,
                                  "files": collections.Counter()})
        y["n"] += 1
        y["files"][results[i]["name"]] += 1
        if rec is None:
            y["no_received"] += 1
        elif det < rec:
            y["negative"] += 1
        else:
            y["days"].append(det - rec)
    n_cases = len(book) + len(nameless)
    book.clear()

    # ---- per-year rows
    out_rows = []
    print("\nYear table (to look over)")
    print(f"  {'FY':<6}{'determinations':>15}{'median':>8}{'p25':>7}{'p75':>7}{'with days':>11}  note")
    for fy in sorted(chosen):
        group = [r for r in results if r["fy"] == fy]
        missing = [e["name"] for e in chosen[fy] if not e["on_disk"]]
        y = years.get(fy)
        if not group or y is None:
            print(f"  {fy:<6} NOT ON DISK or no counted rows: " + ", ".join(e["name"] for e in chosen[fy]))
            warnings.append(f"FY{fy} is not in the CSV")
            continue
        if set(y["files"]) - {r["name"] for r in group}:
            failures.append(f"FY{fy}: counted rows come from another year's file: {dict(y['files'])}")
        if sum(y["files"].values()) != y["n"]:
            failures.append(f"FY{fy}: the files' counted requests do not add up to {y['n']:,}")
        if any(d < 0 for d in y["days"]):
            failures.append(f"FY{fy}: a negative duration was counted")
        notes = []
        has_received = [r["has_received"] for r in group]
        if not any(has_received):
            p25 = med = p75 = None
            notes.append("no received or submitted date in the source file: day fields blank")
            if y["days"]:
                failures.append(f"FY{fy}: durations without a received column")
        else:
            p25, med, p75 = ep.quartiles(y["days"])
            if not all(has_received):
                failures.append(f"FY{fy}: only some of the year's files have a received date")
            if med is None or not p25 <= med <= p75:
                failures.append(f"FY{fy}: quartiles out of order or missing")
            if len(y["days"]) != y["n"]:
                notes.append(f"days from {len(y['days']):,} of the {y['n']:,} "
                             f"(received date blank {y['no_received']:,}, after the determination "
                             f"{y['negative']:,})")
        lo, hi = ep.fy_window(fy)
        first = min((r["det_min"] for r in group if r["det_min"]), default=None)
        last = max((r["det_max"] for r in group if r["det_max"]), default=None)
        if first is None or (first - lo).days > 31 or (hi - last).days > 31:
            notes.append(f"not a full year: the determinations counted are dated {first} to {last}")
        if len(group) > 1:
            notes.append("old-form and revised-form files added: " + ", ".join(
                f"{r['name']} {y['files'][r['name']]:,}" for r in group))
        for r in group:
            if r["off_layout"]:
                notes.append(f"the workbook's column names are not those of its record layout: "
                             f"{', '.join(r['off_layout'])} used as the determination date")
        if missing:
            print(f"  {fy:<6} PARTIAL, not written: {missing} not on disk")
            warnings.append(f"FY{fy} is not in the CSV: {missing} not on disk")
            continue
        print(f"  {fy:<6}{y['n']:>15,}{ep.fmt(med) or '-':>8}{ep.fmt(p25) or '-':>7}"
              f"{ep.fmt(p75) or '-':>7}{len(y['days']):>11,}  {'; '.join(notes)}")
        out_rows.append([fy, y["n"], ep.fmt(med), ep.fmt(p25), ep.fmt(p75),
                         "; ".join(r["name"] for r in group), "; ".join(notes)])
    stray = sorted(set(years) - set(chosen))
    if stray:
        failures.append(f"counted determinations fall in fiscal years with no file: {stray}")
    if sum(y["n"] for y in years.values()) != n_cases:
        failures.append("the years do not add up to the requests counted")

    if failures:
        print(f"\n{len(failures)} CHECK(S) FAILED - nothing written:")
        for f in failures:
            print(f"  - {f}")
        return 1
    ep.OUT.mkdir(parents=True, exist_ok=True)
    with (ep.OUT / OUT_NAME).open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["fiscal_year", "determinations", "median_days", "p25_days", "p75_days",
                    "source_files", "note"])
        w.writerows(out_rows)
    print(f"\nwrote data/history/{OUT_NAME}: {len(out_rows):,} rows")
    print(f"all checks passed; {len(warnings)} warning(s)" + (":" if warnings else ""))
    for w_ in warnings:
        print(f"  - {w_}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
