"""PERM by calendar month: applications received, decisions, days to decision and
the number still pending at each month's end, from the Labor Department's PERM
disclosure workbooks.

One-time tool (rerun when another fiscal year's workbook is added to the
archive). It reads the same workbooks as tools/extract_perm.py, chosen by that
tool's own file selection (extract_perm.pick_files), with the same sheet
selection, header names and date reading, and it refuses to write anything
unless its yearly totals equal data/history/perm_by_year.csv, so the two tools
cannot disagree. See extract_perm.py for where the workbooks are kept (those
over 50 MB are in the author's OneDrive, "Immigration Data Project/dol_oflc")
and for how a fiscal year's file is chosen.

Usage:  python tools/extract_perm_monthly.py [--manifest FILE] [--large DIR]
                [--jobs N] [--save-aggregates FILE | --from-aggregates FILE]

    --jobs N   read N workbooks at a time (default 4). Reading every workbook
               takes well over an hour one at a time.
    --save-aggregates FILE   also save the counts this run made (counts by
               month only, no case rows) so the CSV can be rebuilt without
               reading the workbooks again;
    --from-aggregates FILE   rebuild the CSV from such a file.

Only aggregates are written. No case-level row, case number, employer name or
anything else that identifies an employer or a person leaves this script, on
disk or on screen. Case numbers are held in memory while the workbooks are
read, only to count a case once when it is listed more than once, and are
dropped before anything is written.

Writes data/history/perm_by_month.csv (UTF-8), one row per calendar month from
the first month with a decision in the files (October 2007) to the last month
of the newest fiscal year read:

    month           YYYY-MM
    received        applications whose received date falls in the month. Each
                    case number is counted once, at its earliest received date,
                    however many times the files list it. Blank before
                    October 2014 (see Coverage).
    certified, denied, withdrawn
                    determinations dated in the month, as the files list them
                    (rows, not distinct cases; "Certified" includes
                    "Certified-Expired"), exactly as in perm_by_year.csv. A
                    case denied and later certified on reconsideration is a
                    determination in both months.
    median_days_certified
                    median calendar days from received date to decision date
                    over the certifications dated in the month (rows with both
                    dates and a decision on or after receipt). Blank before
                    October 2014.
    pending_month_end
                    applications received on or before the month's last day
                    whose LAST determination in the files is dated after it.
                    This is a reconstruction from decided cases: DOL publishes
                    no file of pending cases. A case denied and then decided
                    again on reconsideration or appeal counts as pending until
                    the later decision (the "applications remaining" DOL
                    prints in its PERM Selected Statistics come with a chart
                    of active applications that has an "Appeal" share; the
                    older annual reports' "pending cases" of the Atlanta
                    processing center run about 5,000 lower than this
                    reconstruction, see perm_pending_reported.csv). Blank
                    before September 2014.
    pending_complete
                    1 when the reconstruction for that month-end is judged
                    complete, 0 when it is an undercount, blank when
                    pending_month_end is blank. See "How far back".
    note            anything a reader of that row needs to know.

Coverage
    Decisions: every month from October 2007 (the FY2008 file) on.
    Received dates exist only in the FY2015 and later files, which list cases
    DECIDED from October 1, 2014 on. So:
    - pending_month_end starts at September 2014: every case pending on
      2014-09-30 was decided later, in a file that has its received date.
    - received and median_days_certified start at October 2014. Cases received
      before then and decided before then are in files with no received date,
      so earlier months would be partial and are left blank.
    - at the recent end, a case still pending when the newest file ends is in
      no file at all. received and pending_month_end therefore undercount the
      most recent months; those rows have pending_complete = 0 and must not be
      charted as if they were complete.

How far back the reconstruction is trustworthy (pending_complete)
    Let END be the last day of the newest fiscal year read. The reconstruction
    for a month-end M misses exactly the cases received by M and still
    undecided at END, and nothing in the files says how many those are. What
    the files do show is how many cases received by M were decided only in the
    last few months before END. OFLC works its queue in order of filing, so
    while the queue is still on the filings of M and earlier, that number is
    large; once the queue has passed them, only the slow cases (audit,
    supervised recruitment, reconsideration, appeal) are left and the number
    dries up. The rule:

        A month-end M is complete when the cases received on or before M
        whose last determination is dated in the final STREAM_MONTHS (6)
        months of the files are at most STREAM_SHARE (1%) of the count
        reconstructed for M, and the same holds for every earlier month-end.

    pending_complete = 1 up to the last such month, 0 after it. "Complete"
    means "within a few percent", not exact, and the run measures what that
    has meant in the past: it pretends the files ended at each earlier
    month-end E that has at least BACKTEST_LATER_MONTHS (24) later months of
    files, applies the same rule to what would have been known then, and
    compares the counts reconstructed then with the counts all the files give
    now. If fewer than BACKTEST_MIN (12) of those backtests mark any month, no
    month is marked complete; if any backtest held less than BACKTEST_FLOOR
    (95%) of the final count, the run fails.

    With the files through FY2025 (manifest of 2026-12-07): the certifications
    of September 2025 were of cases received about 15 months earlier; the
    rule marks the month-ends through October 2023 complete (23 months before
    the end of the files). Of 103 backtests, 37 marked no month, none of them
    later than E = July 2018 (cases already pending in September 2014 were
    still being decided). In the other 66 the count reconstructed at the
    time, for the worst month marked complete, was 96.1% to 99.8% of the
    count known now, median 98.2%, and at least 97% in 62 of them. So a month
    marked complete should be read as "within about 3%, a little low". The
    last complete month is not fixed for good: when DOL decides a batch of old
    cases late, a later run can mark fewer months complete (in the backtests
    the last complete month sometimes moved back). The run also prints the
    share of each filing month's cases decided within 6, 12, 18, 24 and 36
    months, and, when data/history/perm_pending_reported.csv is there, DOL's
    own printed counts of applications remaining beside the reconstruction
    for the same dates.

Checks (any failure exits non-zero and nothing is written):
    - every workbook the manifest lists for a fiscal year is on disk;
    - per file: the checks of extract_perm.py (one sheet with a CASE_STATUS
      header, status and decision-date columns present and unambiguous, every
      status one of the four known values, at most 0.1% of dates unreadable,
      at most 1% of decision dates outside the file's fiscal year);
    - every fiscal year: rows, certified, denied and withdrawn equal
      perm_by_year.csv; so do the median days (all cases, and certified) where
      that file has them;
    - every fiscal year: the twelve monthly rows add up to perm_by_year.csv
      once the few determinations dated outside their file's fiscal year are
      allowed for (they are counted in the month of their date, and named in
      the note column);
    - no file without a received date lists a decision dated in or after the
      first month of pending_month_end;
    - received and pending are never negative, and pending at the last
      month-end is zero (every case in the files has been decided by then);
    - no backtest of the completeness rule held less than BACKTEST_FLOOR.
"""
from __future__ import annotations

import collections
import csv
import datetime
import itertools
import json
import multiprocessing
import re
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import extract_perm as ep          # noqa: E402  file selection, header names, date reading

import openpyxl                    # noqa: E402

OUT_NAME = "perm_by_month.csv"
YEAR_CSV = "perm_by_year.csv"
GROUPS = ("certified", "denied", "withdrawn")

# the completeness rule (see "How far back" above)
STREAM_MONTHS = 6            # the final months of the files that are looked at
STREAM_SHARE = 0.01          # late decisions allowed, as a share of the month-end's count
BACKTEST_LATER_MONTHS = 24   # months of later files a backtest is judged against
BACKTEST_MIN = 12            # with fewer backtests than this, no month is marked complete
BACKTEST_FLOOR = 0.95        # a backtest that held less than this stops the run
COHORT_HORIZONS = (6, 12, 18, 24, 36)
REPORTED_CSV = "perm_pending_reported.csv"   # DOL's own printed counts, compared if present


def ym_of(d: datetime.date) -> int:
    return d.year * 12 + d.month - 1


def ym_text(ym: int) -> str:
    return f"{ym // 12:04d}-{ym % 12 + 1:02d}"


def fy_of_ym(ym: int) -> int:
    year, month = ym // 12, ym % 12 + 1
    return year + 1 if month >= 10 else year


# ---------------------------------------------------------------- one workbook
def read_workbook(entry: dict) -> dict:
    """Stream one workbook; return its counts by month.

    For a workbook with a received-date column the result also carries one
    small tuple per row (case number, received, decision, status group). That
    list goes back to the parent process in memory, is used to count each case
    once, and is never written or printed.
    """
    fy, name = entry["fy"], entry["name"]
    res: dict = {"name": name, "fy": fy, "variant": entry["variant"], "period": entry["period"],
                 "log": [], "failures": [], "warnings": []}
    log = res["log"].append

    def fail(msg):
        res["failures"].append(msg)
        log(f"  CHECK FAILED: {msg}")

    def warn(msg):
        res["warnings"].append(msg)
        log(f"  WARNING: {msg}")

    log(f"\nFY{fy}  {name}  ({entry['variant']}, {entry['period']})")
    roles = ep.ROLES
    wb = openpyxl.load_workbook(entry["path"], read_only=True)
    try:
        # ---- sheet selection and header mapping: as extract_perm.read_workbook
        with_data, other = [], []
        for ws in wb.worksheets:
            ws.reset_dimensions()          # never trust the sheet's stored size
            top = list(itertools.islice(ws.iter_rows(values_only=True), 10))
            if not top:
                continue
            if any(ep.norm_header(c) in roles["status"][0] for row in top for c in row):
                with_data.append(ws)
            else:
                other.append(f"{ws.title!r} ({max(len(row) for row in top)} columns)")
        if len(with_data) != 1:
            fail(f"{name}: expected one sheet with a CASE_STATUS header, found "
                 f"{[ws.title for ws in with_data]}")
            return res
        if other:
            warn(f"{name}: not read, no CASE_STATUS header: sheet {', '.join(other)}")
        ws = with_data[0]
        rows = ws.iter_rows(values_only=True)
        header, skipped_top = None, 0
        for row in rows:
            if any(ep.norm_header(c) in roles["status"][0] for c in row):
                header = [ep.norm_header(c) for c in row]
                printed = ["" if c is None else str(c) for c in row]
                break
            skipped_top += 1
            if skipped_top >= 10:
                break
        if header is None:
            fail(f"{name}: no CASE_STATUS header in the first 10 rows of sheet {ws.title!r}")
            return res
        col: dict[str, int | None] = {}
        mapping = []
        for role, (names, required) in roles.items():
            hits = [i for i, h in enumerate(header) if h in names]
            if len(hits) > 1:
                fail(f"{name}: {len(hits)} columns for {role}: {[printed[i] for i in hits]}")
                return res
            col[role] = hits[0] if hits else None
            if required and not hits:
                fail(f"{name}: no {role} column ({' / '.join(names)})")
                return res
            if role in ("status", "decision", "received"):
                mapping.append(f"{role}={printed[hits[0]]!r}" if hits else f"{role}=NONE")
        mapping.append("case number=" + ("found (used in memory only)" if col["case"] is not None
                                         else "NONE"))
        log(f"  sheet {ws.title!r}, {len(header)} columns, header on row {skipped_top + 1}")
        log("  mapping: " + ", ".join(mapping))

        s_i, d_i, r_i, k_i = col["status"], col["decision"], col["received"], col["case"]
        lo, hi = ep.fy_window(fy)
        n_rows = n_empty = 0
        status_printed = collections.Counter()
        groups = collections.Counter()
        by_month = collections.Counter()          # (ym of decision, group) -> rows
        outside_by_month = collections.Counter()  # the same, rows dated outside the file's year
        undated = collections.Counter()           # group -> rows with no readable decision date
        dur_all = collections.Counter()           # days -> rows (every status)
        dur_cert = collections.Counter()          # (ym of decision, days) -> certified rows
        matrix = collections.Counter()            # (ym received, ym of decision, group) -> rows
        dec_blank = dec_bad = rec_blank = rec_bad = negative = both = outside = no_case = 0
        dec_min = dec_max = None
        cases = []

        def cell(row, i):
            return row[i] if i is not None and i < len(row) else None

        for row in rows:
            if not any(v is not None and v != "" for v in row):
                n_empty += 1
                continue
            n_rows += 1
            raw_status = cell(row, s_i)
            status = ep.BLANK if raw_status is None or not str(raw_status).strip() \
                else str(raw_status).strip()
            status_printed[status] += 1
            group = ep.STATUS_GROUP.get(re.sub(r"\s*-\s*", "-", status).casefold(), "other")
            groups[group] += 1

            dec, why = ep.to_date(cell(row, d_i))
            if why == "blank":
                dec_blank += 1
            elif why:
                dec_bad += 1
            if dec is None:
                undated[group] += 1
            else:
                dec_min = dec if dec_min is None or dec < dec_min else dec_min
                dec_max = dec if dec_max is None or dec > dec_max else dec_max
                by_month[(ym_of(dec), group)] += 1
                if not lo <= dec <= hi:
                    outside += 1
                    outside_by_month[(ym_of(dec), group)] += 1
            if r_i is None:
                continue
            rec, why = ep.to_date(cell(row, r_i))
            if why == "blank":
                rec_blank += 1
            elif why:
                rec_bad += 1
            if dec is not None and rec is not None:
                both += 1
                matrix[(ym_of(rec), ym_of(dec), group)] += 1
                days = (dec - rec).days
                if days < 0:
                    negative += 1
                else:
                    dur_all[days] += 1
                    if group == "certified":
                        dur_cert[(ym_of(dec), days)] += 1
            key = cell(row, k_i)
            key = str(key).strip().upper() if key is not None and str(key).strip() else None
            if key is None:
                no_case += 1
            cases.append((key, rec.toordinal() if rec else None,
                          dec.toordinal() if dec else None))
    finally:
        wb.close()

    # ---- what was read, and the per-file checks (those of extract_perm.py)
    log(f"  rows read: {n_rows:,}" + (f"  (empty rows skipped: {n_empty:,})" if n_empty else ""))
    log("  rows per case status: "
        + ", ".join(f"{k} {v:,}" for k, v in sorted(status_printed.items())))
    if sum(status_printed.values()) != n_rows or sum(groups.values()) != n_rows:
        fail(f"{name}: status counts sum to {sum(status_printed.values()):,}, rows read {n_rows:,}")
    if n_rows == 0:
        fail(f"{name}: no data rows")
        return res
    if groups["other"]:
        fail(f"{name}: {groups['other']:,} rows with a status that is not Certified, "
             f"Certified-Expired, Denied or Withdrawn")
    log(f"  decision date: min {dec_min}  max {dec_max}  (fiscal year is {lo} to {hi}); "
        f"outside the year {outside:,}, blank {dec_blank:,}, unreadable {dec_bad:,}")
    if dec_min is None:
        fail(f"{name}: no readable decision date")
    elif outside / n_rows > ep.MAX_OUTSIDE_FY_SHARE:
        fail(f"{name}: {outside:,} of {n_rows:,} decision dates fall outside FY{fy}")
    elif outside:
        warn(f"{name}: {outside:,} decision dates fall outside FY{fy} "
             f"(counted in the month of their date)")
    if (dec_bad + rec_bad) / n_rows > ep.MAX_BAD_DATE_SHARE:
        fail(f"{name}: {dec_bad:,} decision and {rec_bad:,} received dates unreadable")
    elif dec_bad + rec_bad:
        warn(f"{name}: {dec_bad:,} decision and {rec_bad:,} received dates unreadable (skipped)")
    if r_i is None:
        log("  received date: NO COLUMN in this file -> decisions by month only")
    else:
        log(f"  rows with both dates: {both:,} of {n_rows:,}; received blank {rec_blank:,}, "
            f"unreadable {rec_bad:,}; decided before received {negative:,}; "
            f"rows with no case number {no_case:,}")
    res.update({
        "has_received": r_i is not None, "has_case": k_i is not None,
        "rows": n_rows, "groups": dict(groups),
        "by_month": [[ym, g, n] for (ym, g), n in sorted(by_month.items())],
        "outside_by_month": [[ym, g, n] for (ym, g), n in sorted(outside_by_month.items())],
        "undated": dict(undated), "negative": negative,
        "dec_min": str(dec_min) if dec_min else None, "dec_max": str(dec_max) if dec_max else None,
        "dur_all": sorted(dur_all.items()),
        "dur_cert": [[ym, d, n] for (ym, d), n in sorted(dur_cert.items())],
        "rows_matrix": [[r, d, g, n] for (r, d, g), n in sorted(matrix.items())],
        "cases": cases,
    })
    return res


# ---------------------------------------------------------------- distinct cases
def count_cases(results: list[dict]) -> dict:
    """Count each case number once. Takes the per-row tuples out of the results
    (so they cannot be saved) and returns counts by month only."""
    book: dict = {}            # case number -> [received ordinal, file bits, decision ordinals...]
    anonymous = []             # rows with no case number: each its own case
    rows = repeats_same_file = 0
    conflicts = set()
    for i, res in enumerate(results):
        bit = 1 << i
        for key, rec, dec in res.pop("cases", ()):
            rows += 1
            if key is None:
                anonymous.append([rec, bit] + ([dec] if dec is not None else []))
                continue
            entry = book.get(key)
            if entry is None:
                book[key] = [rec, bit] + ([dec] if dec is not None else [])
                continue
            if entry[1] & bit:
                repeats_same_file += 1
            entry[1] |= bit
            if rec is not None:
                if entry[0] is None:
                    entry[0] = rec
                elif rec != entry[0]:
                    conflicts.add(key)
                    entry[0] = min(entry[0], rec)
            if dec is not None and dec not in entry[2:]:
                entry.append(dec)
    cohort = collections.Counter()     # (received ym, (decision yms, ascending)) -> cases
    in_two_files = two_dates = no_received = no_decision = 0
    for entry in itertools.chain(book.values(), anonymous):
        rec, bits, decs = entry[0], entry[1], sorted(entry[2:])
        if bits & (bits - 1):
            in_two_files += 1
        if len(decs) > 1:
            two_dates += 1
        if rec is None:
            no_received += 1
            continue
        if not decs:
            no_decision += 1
        months = tuple(sorted({ym_of(datetime.date.fromordinal(d)) for d in decs}))
        cohort[(ym_of(datetime.date.fromordinal(rec)), months)] += 1
    stats = {"rows": rows, "cases": len(book) + len(anonymous),
             "rows_without_case_number": len(anonymous),
             "rows_repeating_a_case_in_the_same_file": repeats_same_file,
             "cases_in_more_than_one_file": in_two_files,
             "cases_with_more_than_one_decision_date": two_dates,
             "cases_with_conflicting_received_dates": len(conflicts),
             "cases_without_received_date": no_received,
             "cases_without_decision_date": no_decision}
    book.clear()
    return {"cohort": [[r, list(m), n] for (r, m), n in sorted(cohort.items())], "stats": stats}


# ---------------------------------------------------------------- the reconstruction
def median_of(hist: dict) -> float | None:
    values = list(itertools.chain.from_iterable(itertools.repeat(d, n) for d, n in sorted(hist.items())))
    return statistics.median(values) if values else None


def pending_series(cohort, first: int, last: int, end: int | None = None, use: str = "last"):
    """Month-end pending counts for months first..last.

    cohort: {(received ym, decision yms): cases}. With `end`, only decisions
    dated in months <= end are seen (a pretend end of the files). A case counts
    from its received month up to the month before its last (or first) seen
    decision."""
    diff = collections.Counter()
    for (rec, months), n in cohort.items():
        seen = [m for m in months if end is None or m <= end]
        if not seen:
            continue
        stop = seen[-1] if use == "last" else seen[0]
        if stop > rec:
            diff[rec] += n
            diff[stop] -= n
    out, run = {}, 0
    for ym in range(min(itertools.chain(diff, [first])), last + 1):
        run += diff.get(ym, 0)
        if ym >= first:
            out[ym] = run
    return out


def late_decided(cohort, first: int, end: int) -> dict:
    """{month M: cases received on or before M whose last determination seen
    is dated in the STREAM_MONTHS months up to `end`}, for M = first..end."""
    by_rec = collections.Counter()
    for (rec, months), n in cohort.items():
        seen = [m for m in months if m <= end]
        if seen and seen[-1] > end - STREAM_MONTHS:
            by_rec[rec] += n
    out, run = {}, 0
    for ym in range(min(itertools.chain(by_rec, [first])), end + 1):
        run += by_rec.get(ym, 0)
        if ym >= first:
            out[ym] = run
    return out


def complete_through(cohort, first: int, end: int, then: dict) -> int | None:
    """The rule: the last month-end M such that, for M and for every earlier
    month-end, the cases received by then and decided only in the final
    STREAM_MONTHS months of the files are at most STREAM_SHARE of the count
    reconstructed for it. `then` is the reconstruction from files ending at
    `end`."""
    late = late_decided(cohort, first, end)
    through = None
    for ym in range(first, end + 1):
        if late[ym] > STREAM_SHARE * then[ym]:
            break
        through = ym
    return through


def completeness(cohort, first: int, last: int, say=print):
    """Apply the rule at the end of the files and test it on the past.
    -> (last month-end marked complete or None, the worst share any backtest held)."""
    full = pending_series(cohort, first, last)
    late = late_decided(cohort, first, last)
    through = complete_through(cohort, first, last, full)
    say(f"\nThe completeness rule: a month-end is complete when the cases received by then and "
        f"decided only in the\nfinal {STREAM_MONTHS} months of the files ({ym_text(last - STREAM_MONTHS + 1)} "
        f"to {ym_text(last)}) are at most {STREAM_SHARE:.0%} of its count, and every earlier "
        f"month-end is complete")
    say(f"  {'month-end':<10}{'pending':>9}{'decided in the final months':>29}{'share':>8}")
    shown_from = (through if through is not None else first) - 5
    for ym in range(max(first, shown_from), min(last, shown_from + 12) + 1):
        share = late[ym] / full[ym] if full[ym] else float("inf")
        say(f"  {ym_text(ym):<10}{full[ym]:>9,}{late[ym]:>29,}{share:>8.2%}"
            + ("   <- last month-end marked complete" if ym == through else ""))

    say(f"\nBacktests: pretend the files ended at an earlier month-end E, apply the same rule, and "
        f"compare what would\nhave been reconstructed then with what all the files show now. Every "
        f"E with at least {BACKTEST_LATER_MONTHS} later months of\nfiles is tried; the lines "
        f"below are the March and September ones")
    say(f"  {'E':<9}{'complete through':<18}{'months back':>11}{'held at that month':>20}"
        f"{'worst month up to it':>22}")
    tests = []
    for end in range(first + STREAM_MONTHS, last - BACKTEST_LATER_MONTHS + 1):
        then = pending_series(cohort, first, end, end=end)
        cut = complete_through(cohort, first, end, then)
        if cut is None:
            tests.append((end, None, None, None))
        else:
            held = [then[m] / full[m] if full[m] else 1.0 for m in range(first, cut + 1)]
            tests.append((end, cut, held[-1], min(held)))
        if end % 12 in (2, 8):
            end_, cut_, at, worst = tests[-1]
            say(f"  {ym_text(end_):<9}" + (f"{'no month':<18}" if cut_ is None else
                f"{ym_text(cut_):<18}{end_ - cut_:>11}{at:>20.1%}{worst:>22.1%}"))
    marked = [t for t in tests if t[1] is not None]
    if len(marked) < BACKTEST_MIN:
        say(f"  only {len(marked)} backtest(s) marked a month complete, fewer than {BACKTEST_MIN}: "
            f"the rule cannot be judged, so no month is marked complete")
        return None, None
    at = sorted(t[2] for t in marked)
    worst = sorted(t[3] for t in marked)
    lags = sorted(t[0] - t[1] for t in marked)
    unmarked = [t[0] for t in tests if t[1] is None]
    say(f"  {len(tests)} backtests, E = {ym_text(tests[0][0])} to {ym_text(tests[-1][0])}; "
        f"{len(unmarked)} marked no month complete"
        + (f" (none later than E = {ym_text(unmarked[-1])}: cases already pending in "
           f"{ym_text(first)} were still being decided)" if unmarked else ""))
    say(f"  in the {len(marked)} that marked one: the count then reconstructed for the last complete "
        f"month was {at[0]:.1%} to {at[-1]:.1%} of\n  the count all the files give now "
        f"(median {statistics.median(at):.1%}); for the worst month up to it, {worst[0]:.1%} to "
        f"{worst[-1]:.1%} (median {statistics.median(worst):.1%});\n  at least 98% in "
        f"{sum(1 for w in worst if w >= 0.98)} of them, at least 97% in "
        f"{sum(1 for w in worst if w >= 0.97)}; the last complete month was {lags[0]} to {lags[-1]} "
        f"months before E (median {statistics.median(lags):g})")
    if through is None:
        say("  => no month-end passes the rule at the end of the files")
    else:
        say(f"  => pending_complete = 1 through {ym_text(through)} ({last - through} months before the "
            f"end of the files), 0 from {ym_text(through + 1)}")
    return through, worst[0]


def queue_position(rows_matrix, last: int, say=print):
    """Where the queue stood: certifications of the final months by month received."""
    say("\nCertifications dated in each of the final six months: the months they were received "
        "(5th percentile, median, 95th)")
    for dec in range(last - 5, last + 1):
        by_rec = collections.Counter()
        for (rec, d, group), n in rows_matrix.items():
            if d == dec and group == "certified":
                by_rec[rec] += n
        total = sum(by_rec.values())
        if not total:
            continue
        marks, run = [], 0
        targets = [0.05, 0.5, 0.95]
        for rec in sorted(by_rec):
            run += by_rec[rec]
            while targets and run >= targets[0] * total:
                marks.append(rec)
                targets.pop(0)
        say(f"  decided {ym_text(dec)}: {total:>7,} certifications, received {ym_text(marks[0])} / "
            f"{ym_text(marks[1])} / {ym_text(marks[2])}  (median {dec - marks[1]} months earlier)")


def compare_reported(pending: dict, first: int, through: int | None, say=print):
    """Print DOL's own printed totals (data/history/perm_pending_reported.csv, if
    it is there) beside the reconstruction for the same dates. Nothing is checked."""
    path = ep.OUT / REPORTED_CSV
    if not path.is_file():
        return
    with path.open(encoding="utf-8-sig", newline="") as fh:
        rows = [r for r in csv.DictReader(fh) if not r["stage"].strip() and r["pending"].strip()]
    say(f"\nDOL's printed totals ({REPORTED_CSV}) beside the reconstruction (printed, not checked)")
    say(f"  {'as of':<12}{'DOL printed':>12}{'reconstructed':>15}{'difference':>12}{'':>8}  complete  source")
    for r in sorted(rows, key=lambda r: (r["as_of"], r["source_file"])):
        day = datetime.date.fromisoformat(r["as_of"])
        ym = ym_of(day)
        if day.day == 1:
            ym -= 1                  # "on October 1" is the count at the end of September
        elif (day + datetime.timedelta(days=1)).month == day.month:
            continue                 # not a month-end: no reconstruction for that day
        if ym not in pending or ym < first:
            continue
        printed, mine = int(r["pending"]), pending[ym]
        say(f"  {r['as_of']:<12}{printed:>12,}{mine:>15,}{mine - printed:>+12,}"
            f"{(mine - printed) / printed:>+8.1%}  {'yes' if through is not None and ym <= through else 'NO':<8}  "
            f"{r['source_file']}")


def cohort_table(cohort, first: int, last: int, say=print):
    say("\nShare of each filing month's cases (those decided by the end of the files) whose LAST "
        "decision\ncame within N months of filing; one line per quarter-start month")
    say(f"  {'filed':<9}{'cases':>8}" + "".join(f"{'<=' + str(h) + 'mo':>9}" for h in COHORT_HORIZONS)
        + "   months of files after filing")
    by_rec = collections.defaultdict(collections.Counter)
    for (rec, months), n in cohort.items():
        if months:
            by_rec[rec][months[-1] - rec] += n
    for rec in range(first, last + 1):
        if rec % 3 != 0 or rec not in by_rec:
            continue
        total = sum(by_rec[rec].values())
        cells = []
        for h in COHORT_HORIZONS:
            if rec + h > last:
                cells.append(f"{'..':>9}")
            else:
                cells.append(f"{sum(n for lag, n in by_rec[rec].items() if lag <= h) / total:>9.1%}")
        say(f"  {ym_text(rec):<9}{total:>8,}" + "".join(cells) + f"   {last - rec}")


# ---------------------------------------------------------------- main
def load_year_csv() -> dict:
    path = ep.OUT / YEAR_CSV
    if not path.is_file():
        sys.exit(f"{path} is missing: run tools/extract_perm.py first")
    with path.open(encoding="utf-8-sig", newline="") as fh:
        return {int(r["fiscal_year"]): r for r in csv.DictReader(fh)}


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args = sys.argv[1:]

    def option(flag):
        return args[args.index(flag) + 1] if flag in args else None

    failures: list[str] = []
    warnings: list[str] = []

    def fail(msg):
        failures.append(msg)
        print(f"  CHECK FAILED: {msg}")

    if option("--from-aggregates"):
        agg = json.loads(Path(option("--from-aggregates")).read_text(encoding="utf-8"))
        print(f"aggregates read from {option('--from-aggregates')} (manifest {agg['manifest']}); "
              f"no workbook is read")
    else:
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
        chosen, _ = ep.pick_files(manifest)
        entries = [e for fy in sorted(chosen) for e in chosen[fy]]
        if not entries:
            sys.exit("the manifest lists no PERM workbook")
        print("\nFiles chosen per fiscal year (extract_perm.pick_files)")
        missing = []
        for e in entries:
            on_disk = e["path"].is_file()
            print(f"  FY{e['fy']}  {e['name']:<48} {e['variant']:<13} {e['period']:<14} "
                  f"{'on disk' if on_disk else 'NOT ON DISK'}")
            if not on_disk:
                missing.append(e["name"])
        if missing:
            sys.exit("not on disk: " + ", ".join(missing) + "\nThe monthly series needs every "
                     "workbook: a missing year would be read as months with no decisions.")
        jobs = max(1, int(option("--jobs") or 4))
        order = sorted(range(len(entries)), key=lambda i: -entries[i]["path"].stat().st_size)
        results: list = [None] * len(entries)
        if jobs == 1:
            for i in order:
                results[i] = read_workbook(entries[i])
                print(f"  read {entries[i]['name']}", flush=True)
        else:
            with multiprocessing.Pool(min(jobs, len(entries))) as pool:
                pending = [(i, pool.apply_async(read_workbook, (entries[i],))) for i in order]
                for i, task in pending:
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
        counted = count_cases([r for r in results if r["has_received"]])
        for res in results:
            res.pop("cases", None)
            res.pop("log", None)
        agg = {"manifest": manifest.name, "files": results, **counted}
        if option("--save-aggregates"):
            Path(option("--save-aggregates")).write_text(json.dumps(agg), encoding="utf-8")
            print(f"\naggregates saved to {option('--save-aggregates')}")

    files = agg["files"]
    cohort = {(r, tuple(m)): n for r, m, n in agg["cohort"]}
    stats = agg["stats"]

    # ---- yearly totals against perm_by_year.csv
    print(f"\nPer-year check against data/history/{YEAR_CSV}")
    year_csv = load_year_csv()
    by_fy = collections.defaultdict(list)
    for res in files:
        by_fy[res["fy"]].append(res)
    if sorted(by_fy) != sorted(year_csv):
        fail(f"fiscal years read {sorted(by_fy)} are not those of {YEAR_CSV} {sorted(year_csv)}")
    for fy in sorted(set(by_fy) & set(year_csv)):
        want = year_csv[fy]
        got = collections.Counter()
        for res in by_fy[fy]:
            got.update(res["groups"])
        rows = sum(res["rows"] for res in by_fy[fy])
        problems = []
        for label, have, col_name in (("rows", rows, "cases_decided"),
                                      ("certified", got["certified"], "certified"),
                                      ("denied", got["denied"], "denied"),
                                      ("withdrawn", got["withdrawn"], "withdrawn")):
            if have != int(want[col_name]):
                problems.append(f"{label} {have:,} vs {want[col_name]}")
        hist_all, hist_cert = collections.Counter(), collections.Counter()
        for res in by_fy[fy]:
            for d, n in res["dur_all"]:
                hist_all[d] += n
            for _ym, d, n in res["dur_cert"]:
                hist_cert[d] += n
        for label, hist, col_name in (("median days", hist_all, "median_days"),
                                      ("median days certified", hist_cert, "median_days_certified")):
            have = ep.fmt(median_of(hist))
            if have != want[col_name]:
                problems.append(f"{label} {have or 'blank'} vs {want[col_name] or 'blank'}")
        if problems:
            fail(f"FY{fy} differs from {YEAR_CSV}: " + "; ".join(problems))
        else:
            print(f"  FY{fy}: {rows:,} rows, certified {got['certified']:,}, denied {got['denied']:,}, "
                  f"withdrawn {got['withdrawn']:,}"
                  + (f", median days {want['median_days']} / certified {want['median_days_certified']}"
                     if want["median_days"] else "") + "  = perm_by_year.csv")

    # ---- decisions by month
    decisions = collections.defaultdict(collections.Counter)      # ym -> group -> rows
    dur_cert = collections.defaultdict(collections.Counter)       # ym -> days -> rows
    rows_matrix = collections.Counter()
    outside_notes = collections.defaultdict(list)
    for res in files:
        for ym, g, n in res["by_month"]:
            decisions[ym][g] += n
        for ym, d, n in res["dur_cert"]:
            dur_cert[ym][d] += n
        for ym, g, n in res["outside_by_month"]:
            outside_notes[ym].append(f"includes {n} {g} dated in this month but listed in the "
                                     f"FY{res['fy']} file")
        if sum(res["undated"].values()):
            fail(f"{res['name']}: {sum(res['undated'].values())} rows have no readable decision "
                 f"date and cannot be put in a month")
    first_month = min(decisions)
    last_fy = max(by_fy)
    last_month = ym_of(ep.fy_window(last_fy)[1])
    if max(decisions) > last_month:
        fail(f"a decision is dated {ym_text(max(decisions))}, after FY{last_fy} ends")

    # the twelve months of each fiscal year against the year's file(s)
    print("\nMonthly rows added up by fiscal year (a determination dated outside its file's "
          "year is counted in the month of its date)")
    for fy in sorted(by_fy):
        lo, hi = (ym_of(d) for d in ep.fy_window(fy))
        monthly = collections.Counter()
        for ym in range(lo, hi + 1):
            monthly.update(decisions.get(ym, {}))
        expect = collections.Counter()
        for res in by_fy[fy]:
            expect.update(res["groups"])
        moved_out = collections.Counter()
        moved_in = collections.Counter()
        for res in files:
            for ym, g, n in res["outside_by_month"]:
                if res["fy"] == fy:
                    moved_out[g] += n
                if lo <= ym <= hi:
                    moved_in[g] += n
        ok = all(monthly[g] == expect[g] - moved_out[g] + moved_in[g] for g in GROUPS)
        extra = ""
        if sum(moved_out.values()) or sum(moved_in.values()):
            extra = (f"  ({sum(moved_out.values())} dated outside the year, "
                     f"{sum(moved_in.values())} from another year's file)")
        if not ok:
            fail(f"FY{fy}: months add up to {dict(monthly)}, the file(s) to {dict(expect)}{extra}")
        else:
            print(f"  FY{fy}: " + ", ".join(f"{g} {monthly[g]:,}" for g in GROUPS)
                  + ("  = perm_by_year.csv" if not extra else extra))

    # ---- received and pending: the months the files support
    with_received = sorted(fy for fy, group in by_fy.items() if all(r["has_received"] for r in group))
    without = sorted(fy for fy in by_fy if fy not in with_received)
    if not with_received:
        fail("no workbook has a received-date column")
    elif without and max(without) > min(with_received):
        fail(f"FY{max(without)} has no received date but an earlier year has: the "
             f"reconstruction needs every file from FY{min(with_received)} on")
    if failures:
        print(f"\n{len(failures)} CHECK(S) FAILED - nothing written:")
        for f in failures:
            print(f"  - {f}")
        return 1
    first_received = ym_of(ep.fy_window(min(with_received))[0])     # e.g. 2014-10
    first_pending = first_received - 1                              # e.g. 2014-09
    for res in files:
        if not res["has_received"] and res["dec_max"] and \
                ym_of(datetime.date.fromisoformat(res["dec_max"])) > first_pending:
            fail(f"{res['name']} has no received date but lists a decision dated {res['dec_max']}")
    # rows by (received month, decision month, group): where the queue stood
    for res in files:
        for rec, dec, g, n in res.get("rows_matrix", ()):
            rows_matrix[(rec, dec, g)] += n

    print("\nDistinct cases (files with a received date, FY%d on)" % min(with_received))
    for k, v in stats.items():
        print(f"  {k.replace('_', ' ')}: {v:,}")
    received = collections.Counter()
    for (rec, _months), n in cohort.items():
        received[rec] += n
    pending = pending_series(cohort, first_pending, last_month)
    pending_first = pending_series(cohort, first_pending, last_month, use="first")
    if any(v < 0 for v in pending.values()) or pending[last_month] != 0:
        fail(f"pending is negative somewhere or not zero at {ym_text(last_month)}")

    cohort_table(cohort, first_received, last_month)
    queue_position(rows_matrix, last_month)
    through, worst_backtest = completeness(cohort, first_pending, last_month)
    if worst_backtest is not None and worst_backtest < BACKTEST_FLOOR:
        fail(f"the completeness rule no longer holds: a backtest held only {worst_backtest:.1%} "
             f"of the final count (floor {BACKTEST_FLOOR:.0%}); look at the rule before trusting "
             f"pending_complete")

    if failures:
        print(f"\n{len(failures)} CHECK(S) FAILED - nothing written:")
        for f in failures:
            print(f"  - {f}")
        return 1

    # ---- the rows
    end_text = ep.fy_window(last_fy)[1].isoformat()
    out_rows = []
    for ym in range(first_month, last_month + 1):
        d = decisions.get(ym, {})
        notes = list(outside_notes.get(ym, ()))
        rec = med = pend = flag = ""
        if ym < first_pending:
            notes.append(f"decisions only: the files before FY{min(with_received)} have no received date")
        else:
            pend = pending[ym]
            flag = 1 if through is not None and ym <= through else 0
            if ym == first_pending:
                notes.append("pending only: received dates are complete from the next month on")
            else:
                rec = received.get(ym, 0)
                med = ep.fmt(median_of(dur_cert.get(ym, {})))
            if not flag:
                notes.append(f"undercount: cases still pending on {end_text} are in no file, so "
                             f"received and pending_month_end are too low")
        out_rows.append([ym_text(ym), rec, d.get("certified", 0), d.get("denied", 0),
                         d.get("withdrawn", 0), med, pend, flag, "; ".join(notes)])

    print("\nPending at fiscal year-ends (reconstructed; 'first' = counting a case only up to its "
          "first decision)")
    print(f"  {'month-end':<10}{'pending':>9}{'first-decision rule':>21}  complete")
    for ym in range(first_pending, last_month + 1):
        if ym % 12 == 8:
            print(f"  {ym_text(ym):<10}{pending[ym]:>9,}{pending_first[ym]:>21,}  "
                  f"{'yes' if through is not None and ym <= through else 'NO'}")
    compare_reported(pending, first_pending, through)

    ep.OUT.mkdir(parents=True, exist_ok=True)
    with (ep.OUT / OUT_NAME).open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["month", "received", "certified", "denied", "withdrawn",
                    "median_days_certified", "pending_month_end", "pending_complete", "note"])
        w.writerows(out_rows)
    print(f"\nwrote data/history/{OUT_NAME}: {len(out_rows):,} rows, {out_rows[0][0]} to "
          f"{out_rows[-1][0]}; received from {ym_text(first_received)}, pending from "
          f"{ym_text(first_pending)}, complete through "
          f"{ym_text(through) if through is not None else 'no month'}")
    print(f"all checks passed; {len(warnings)} warning(s)" + (":" if warnings else ""))
    for w_ in warnings:
        print(f"  - {w_}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
