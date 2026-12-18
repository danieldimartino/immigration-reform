"""Immigration courts (EOIR): asylum filed, decided and pending, and the courts' caseload.

One-time reader (rerun when the archive gains a newer copy of EOIR's tables). It
reads PDFs already held verbatim under data/raw/eoir, exactly as the Executive
Office for Immigration Review published them, and writes two files to
data/history. Nothing is downloaded and nothing else is written.

Run:  python tools/extract_eoir_asylum.py        (about a minute)
The files are written only if every check passes; otherwise the exit code is 1.


What is read

  A. EOIR "Adjudication Statistics" (the workload and adjudication statistics
     page), five one-page PDFs, all marked "Data Generated: October 22, 2026":
       1  Pending Cases, New Cases, and Total Completions      FY2017-FY2026
       3  New Cases and Total Completions                       FY2017-FY2026
       4  New Cases and Total Completions - Historical          FY1983-FY2026
       8  Asylum Decisions                                      FY2017-FY2026
       9  Total Asylum Applications                             FY2017-FY2026
     EOIR regenerates these tables from its case system, so every year in them
     is restated each time; an older copy will not match.

  B. EOIR Statistics Yearbooks (called Statistical Year Book to FY2012), the
     editions for FY2000, FY2001 and FY2003 to FY2016. Each prints five fiscal
     years. Read from each: asylum receipts (affirmative, defensive), receipts
     and completions, completions by disposition, the grant rate (all cases,
     affirmative, defensive) and, from the FY2013 edition, cases pending at the
     immigration courts at fiscal year end. The FY2002 file in the archive
     holds only the tables by court and is not read. The FY2015 and FY2016
     editions were added to the archive on 2026-12-15 (see
     data/catalog/eoir_humanitarian_manifest_2026-12-15.csv); EOIR's yearbook
     page listed no edition after FY2016 that day.

    eoir_court_caseload.csv      one row per fiscal year, FY1983-FY2026
    fiscal_year, pending_cases, new_cases, total_completions, as_of, partial_year,
    source_file, pending_cases_yearbook, yearbook_edition, yearbook_as_of,
    yearbook_source_file, note

    pending_cases           cases pending on September 30, from table 1 (FY2017 on).
    new_cases               "initial receipts": new removal, deportation, exclusion,
                            asylum-only and withholding-only cases (table 4).
    total_completions       initial case completions plus subsequent case completions.
    as_of                   the "Data Generated" date printed on the PDF.
    partial_year            1 if the row covers less than the whole fiscal year.
    source_file             the PDF the three figures above come from.
    pending_cases_yearbook  cases pending at fiscal year end as the Statistics
                            Yearbooks printed them (FY2009-FY2016), each year from the
                            newest edition that prints it. A different count from
                            pending_cases; see the caveats. Kept in its own column
                            so that the two are never drawn as one line by accident.

    eoir_asylum.csv              tidy: one row per series, measure and fiscal year
    fiscal_year, measure, value, unit, series, edition, as_of, source_file, page, note

    series "Statistics Yearbook, editions to FY2012"      FY1996-FY2012
    series "Statistics Yearbook, editions from FY2013"    FY2009-FY2016
      received, received_affirmative, received_defensive, received_unknown_type
      completed, granted, denied, withdrawn, abandoned, other
      grant_rate             percent, as printed: grants / (grants + denials)
      granted_affirmative, denied_affirmative, grant_rate_affirmative
      granted_defensive, denied_defensive, grant_rate_defensive
    series "Adjudication Statistics"                      FY2017-FY2026
      received, received_affirmative, received_defensive   asylum applications filed
      pending                asylum applications pending at the end of the fiscal year
      granted, denied, abandoned, not_adjudicated, withdrawn, admin_closure
      completed              the printed total of those six outcomes

    The tables do not share a shape (different outcome lists, a pending count in
    one series only), so the file is long rather than wide. Within a yearbook
    series each table's fiscal year comes from the newest edition that prints it;
    where an older edition of the same series printed a different figure, `note`
    gives it with its edition. `as_of` is the date printed on the page.


Caveats

  - EOIR counts cases, applications and decisions, not people.
  - There are three series and they are not the same measure. Do not join them
    into one line without saying so.
      * Yearbooks to FY2012 count asylum cases received and completed by the
        immigration courts under EOIR's earlier method.
      * The FY2013 edition says it is based on "a new methodology" and that EOIR
        "has changed the methodology for counting matters received and matters
        completed": asylum receipts are "based on the initial asylum application
        received date" and completions "on the initial case completion". FY2009
        to FY2012 are in both yearbook series; the new method counts fewer
        completions and fewer grants (FY2012: 44,282 completed and 11,978
        granted in the old series, 33,576 and 10,575 in the new), and receipts
        differ in both directions. CHECK 5 prints the four years side by side.
      * The current tables count applications filed in removal, deportation,
        exclusion and asylum-only proceedings, and decisions "in completed ...
        proceedings or in proceedings that have been administratively closed.
        Initial case completions only." No year is in both the yearbooks and
        the current tables, so the size of the break at FY2016/FY2017 cannot be
        measured from these files.
  - Outcomes differ: the yearbooks print grants, denials, withdrawn, abandoned and
    "other" (changes of venue, other relief, terminations); the current table
    prints grants, denials, abandonment, not adjudicated, withdrawn and
    administrative closure. "Other" is not "not adjudicated".
  - Pending cases: the yearbooks' count for September 30, 2016 is 518,545; the
    current table's for September 30, 2017 is 975,999, while FY2017 brought
    295,259 new cases and 163,074 completions. The two counts therefore differ by
    about 300,000 in what they include; neither source says why. CHECK 6 prints
    the arithmetic.
  - "Remain pending" asylum applications are, in EOIR's words, "the number of
    pending applications at the end of the Fiscal Year as of the time this data
    was generated". The yearly change in it is not explained by applications
    filed minus asylum decisions (CHECK 7 prints the gap); cases also leave the
    count in ways the decisions table does not show.
  - The yearbooks restated earlier years in every edition, sometimes sharply:
    FY2014 receipts are 41,920 in the FY2014 edition and 55,184 in the FY2016
    edition. CHECK 5 lists the largest revisions.
  - Affirmative receipts in the FY2016 edition fall to 6,144 (FY2015) and 1,445
    (FY2016); the current table shows 22,017 for FY2017. Printed figures are kept.
  - The FY2000 and FY2001 editions print asylum receipts only in a chart. FY1996
    to FY1998 receipts are read from the labels of Figure 20 of the FY2000
    edition (total asylum receipts), which the text under the figure and Figure
    18 repeat. Those editions have no affirmative / defensive split.
  - The FY2000 edition's Figure 18 shows slightly different completion totals
    from its Table 15 (68,633 against 67,919 for FY1996); Table 15 is kept
    because its outcomes add up to its total.
  - FY2026 is a full fiscal year, but the tables were generated 22 days after it
    ended and will be restated.
  - A blank cell is not a zero: a measure a source does not print has no row.

Second reading: every row is read from the page text (pdfplumber), then looked
up in a second reading of the same page rebuilt from word positions, and in a
third made by the pdftotext program (xpdf; its raw, table and layout orders)
when it is installed; it ships with Git for Windows. pdftotext is a different
PDF reader, so it is the independent one. A row it does not print on one line
(in several editions each cell is its own piece of text) must still have every
one of its figures on that page. The stronger checks are the identities in
CHECK 1 and CHECK 2: totals that add up, and the same figure printed in two
tables.
"""
from __future__ import annotations

import csv
import datetime
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pdfplumber

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "eoir"
OUT = ROOT / "data" / "history"

failures: list[str] = []


def check(ok, text):
    print(("  ok    " if ok else "  FAIL  ") + text)
    if not ok:
        failures.append(text)
    return ok


def num(s):
    if not re.fullmatch(r"\d{1,3}(,\d{3})*|\d+", s):
        raise SystemExit(f"FAIL: unreadable number {s!r}")
    return int(s.replace(",", ""))


def half_up(x):
    return int(x + 0.5)


MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December"]
DATE = re.compile(r"(" + "|".join(MONTHS) + r")\s*(?:(\d{1,2})\s*,)?\s*((?:19|20)\d\d)")


def iso_date(text, where):
    m = DATE.search(text)
    if not m:
        raise SystemExit(f"FAIL: {where}: no date in {text[-80:]!r}")
    month = MONTHS.index(m[1]) + 1
    return f"{m[3]}-{month:02d}" + (f"-{int(m[2]):02d}" if m[2] else "")


# --------------------------------------------------------------------------
# Three readings of a page
# --------------------------------------------------------------------------

def word_lines(page):
    """The page's lines rebuilt from word positions (second reading)."""
    words = sorted(page.extract_words(x_tolerance=2, y_tolerance=2), key=lambda w: (w["top"], w["x0"]))
    lines, cur, top = [], [], None
    for w in words:
        if top is not None and abs(w["top"] - top) > 3:
            lines.append(cur)
            cur = []
        if not cur:
            top = w["top"]
        cur.append(w)
    if cur:
        lines.append(cur)
    return [" ".join(w["text"] for w in sorted(line, key=lambda w: w["x0"])) for line in lines]


PDFTOTEXT = shutil.which("pdftotext")


def pdftotext_lines(path, page_number):
    """The page as pdftotext lays it out (third reading), or None if it is not installed."""
    if not PDFTOTEXT:
        return None
    lines = []
    for mode in ("-raw", "-table", "-layout"):      # three ways of ordering the same page
        run = subprocess.run([PDFTOTEXT, "-f", str(page_number), "-l", str(page_number), mode, str(path), "-"],
                             capture_output=True, timeout=300)
        if run.returncode != 0:
            raise SystemExit(f"FAIL: pdftotext could not read {path} page {page_number}")
        lines += run.stdout.decode("utf-8", "replace").splitlines()
    return lines


def row_pattern(label, tokens):
    """A regex for the label followed by its figures, in order, on one line."""
    parts = [re.escape(t) for t in tokens]
    return re.compile(label + r"\s+" + r"\s+".join(parts) + r"(?![\d,])")


class Reading:
    """One page opened once; counts how its rows fare in the second and third readings."""
    words_ok = words_bad = tool_ok = tool_loose = tool_bad = 0

    def __init__(self, pdf, path, page_number):
        self.path, self.n = path, page_number
        self.page = pdf.pages[page_number - 1]
        self.text = self.page.extract_text() or ""
        self.squashed = re.sub(r"\s+", "", self.text)
        self._words = self._tool = None

    def confirm(self, label, tokens):
        """Look one row up in the other readings."""
        if self._words is None:
            self._words = word_lines(self.page)
            self._tool = pdftotext_lines(self.path, self.n)
        where = f"{self.path.relative_to(RAW).as_posix()} p{self.n} row {label} {' '.join(tokens)}"
        pat = row_pattern(label, tokens)
        if any(pat.search(line) for line in self._words):
            Reading.words_ok += 1
        else:
            Reading.words_bad += 1
            failures.append(f"second reading (word positions) does not find {where}")
        if self._tool is None:
            return
        if any(pat.search(line) for line in self._tool):
            Reading.tool_ok += 1
            return
        found = set(re.findall(r"\d[\d,]*%?", "\n".join(self._tool)))
        if all(t in found for t in tokens):
            Reading.tool_loose += 1          # beside a chart: the figures are there, not on one line
        else:
            Reading.tool_bad += 1
            failures.append(f"third reading (pdftotext) does not find {where}")


# --------------------------------------------------------------------------
# A. Adjudication Statistics (current tables)
# --------------------------------------------------------------------------

CURRENT = {
    # key: (path, title, header as printed without footnote marks, figures per row, words a footnote must say)
    "pending": ("eoir/media/1344791/1_Pending_New_Receipts_and_Total_Completions.pdf",
                "Pending Cases, New Cases, and Total Completions",
                "FY Pending Cases Initial Receipts Total Completions", 3,
                ["Pending cases equals removal, deportation, exclusion, asylum-only, and withholding only",
                 "Initial receipts equals removal, deportation, exclusion, asylum-only, and withholding only",
                 "Total completions equals initial case completions plus subsequent case completions"]),
    "flows": ("eoir/media/1395636/3_New_Cases_and_Total_Completions.pdf",
              "New Cases and Total Completions",
              "Fiscal Year Initial Receipts Initial Receipts Total Completions Total Completions", 4,
              ["Initial receipts equals removal, deportation, exclusion, asylum-only, and withholding only",
               "Total completions equals initial case completions plus subsequent case completions"]),
    "historical": ("eoir/media/1344801/4_New_Cases_and_Total_Completions_-_Historical.pdf",
                   "New Cases and Total Completions - Historical",
                   "Fiscal Year Initial Receipts Initial Receipts Total Completions Total Completions", 4,
                   ["Initial receipts equals removal, deportation, exclusion, asylum-only, and withholding only",
                    "Total completions equals initial case completions plus subsequent case completions"]),
    "decisions": ("eoir/media/1344851/8_Asylum_Decisions_0.pdf",
                  "Asylum Decisions",
                  "FY Grants Denials Abandonment Not Adjudicated Withdrawn Admin Closure Total", 7,
                  ["Asylum decisions on affirmative and defensive applications",
                   "administratively closed", "Initial case completions only"]),
    "applications": ("eoir/media/1344871/9_Total_Asylum_Applications_0.pdf",
                     "Total Asylum Applications",
                     "Fiscal Year Affirmative Filed Defensive Filed Total Filed Remain Pending", 4,
                     ["asylum applications filed and total asylum applications pending in removal, deportation, "
                      "exclusion, and asylum-only proceedings",
                      "pending applications at the end of the Fiscal Year as of the time this data was generated"]),
}
QUARTER = re.compile(r"(?m)^(\d{4})\n\((First|Second|Third|Fourth)\s+([\d,][\d, ]*)\nQuarter\)")
QUARTER_END = {"First": (12, 31, -1), "Second": (3, 31, 0), "Third": (6, 30, 0), "Fourth": (9, 30, 0)}


def unmark(line):
    """A header line without footnote marks ("Cases1" -> "Cases")."""
    return re.sub(r"(?<=[A-Za-z])\d\b", "", line).strip()


def read_current(key):
    """{fiscal_year: [figures]}, the as-of date, {fiscal_year: quarter} for partial years, pages read."""
    rel, title, header, width, must_say = CURRENT[key]
    path = RAW / rel
    rows, quarters, as_of = {}, {}, None
    with pdfplumber.open(path) as pdf:
        for n in range(1, len(pdf.pages) + 1):
            r = Reading(pdf, path, n)
            lines = [unmark(line) for line in r.text.splitlines()]
            if title not in lines[:4]:
                raise SystemExit(f"FAIL: {rel} p{n}: title is not {title!r}: {lines[:4]}")
            flat = re.sub(r"\s+", " ", r.text)
            for words in must_say:
                if words not in flat:
                    raise SystemExit(f"FAIL: {rel} p{n}: the footnotes no longer say {words!r}; "
                                     f"read the definitions again before using the figures")
            generated = [line for line in lines if line.startswith("Data Generated:")]
            if len(generated) != 1:
                raise SystemExit(f"FAIL: {rel} p{n}: expected one 'Data Generated' line, found {generated}")
            page_as_of = iso_date(generated[0], rel)
            if as_of not in (None, page_as_of):
                raise SystemExit(f"FAIL: {rel}: pages carry different dates")
            as_of = page_as_of
            text = r.text
            for m in QUARTER.finditer(text):         # "2026 / (Third 1,234 ... / Quarter)"
                quarters[int(m[1])] = m[2]
            text = QUARTER.sub(lambda m: f"{m[1]} {m[3]}", text)
            has_header = any(re.sub(r"\s+", " ", unmark(line)) == header for line in text.splitlines())
            for line in text.splitlines():
                m = re.fullmatch(r"((?:19|20)\d\d)((?:\s[\d,]+)+)", line.strip())
                if not m:
                    continue
                tokens = m[2].split()
                if len(tokens) != width:
                    if len(tokens) >= 8 and all(re.fullmatch(r"(19|20)\d\d", t) for t in tokens):
                        continue                    # the chart's axis
                    raise SystemExit(f"FAIL: {rel} p{n}: row {line!r} has {len(tokens)} figures, expected {width}")
                if not has_header:                  # a page with figures must carry the column header
                    raise SystemExit(f"FAIL: {rel} p{n}: header is not {header!r}")
                fy = int(m[1])
                if fy in rows:
                    raise SystemExit(f"FAIL: {rel}: fiscal year {fy} printed twice")
                rows[fy] = [num(t) for t in tokens]
                if fy not in quarters:
                    r.confirm(m[1], tokens)
    years = sorted(rows)
    if not years or years != list(range(years[0], years[-1] + 1)):
        raise SystemExit(f"FAIL: {rel}: fiscal years are not consecutive: {years}")
    return rows, as_of, quarters, rel


def fiscal_year_end(fy):
    return datetime.date(fy, 9, 30)


def current_tables():
    print("\nA. Adjudication Statistics (current tables)")
    data = {key: read_current(key) for key in CURRENT}
    for key, (rows, as_of, quarters, rel) in data.items():
        print(f"  read  {rel}: FY{min(rows)}-FY{max(rows)}, {len(rows)} rows, data generated {as_of}"
              + (f", partial years {quarters}" if quarters else ""))
    dates = {v[1] for v in data.values()}
    check(len(dates) == 1, f"all five tables carry one 'Data Generated' date: {sorted(dates)}")

    print("\nCHECK 1  the current tables agree with each other and with their own totals")
    pending, flows, hist = data["pending"][0], data["flows"][0], data["historical"][0]
    same = all(pending[fy][1:] == [flows[fy][0], flows[fy][2]] == [hist[fy][0], hist[fy][2]] for fy in pending)
    check(same and sorted(pending) == sorted(flows),
          f"initial receipts and total completions FY{min(pending)}-FY{max(pending)} are the same in tables 1, 3 and 4")
    check(all(flows[fy] == hist[fy] for fy in flows), "table 3 equals the same years of table 4, column for column")
    partial = {}
    for name, rows in (("3", flows), ("4", hist)):
        off = []
        for fy, (rec, rec_avg, comp, comp_avg) in rows.items():
            months = {round(rec / rec_avg, 1) if rec_avg else None, round(comp / comp_avg, 1) if comp_avg else None}
            if months != {12.0}:
                off.append((fy, sorted(months, key=str)))
            elif abs(half_up(rec / 12) - rec_avg) > 1 or abs(half_up(comp / 12) - comp_avg) > 1:
                off.append((fy, "average is not total / 12"))
        newest = max(rows)
        if off and [fy for fy, _ in off] == [newest]:
            partial[newest] = off[0][1]
            off = []
        check(not off, f"table {name}: every 'average per month' is the year's total / 12"
              + (f" except {off}" if off else "")
              + (f"; FY{newest} is divided by {partial[newest]} months" if newest in partial else ""))
    dec = data["decisions"][0]
    bad = [fy for fy, v in dec.items() if sum(v[:6]) != v[6]]
    check(not bad, f"asylum decisions: the six outcomes add up to the printed total in every year"
          + (f" except {bad}" if bad else ""))
    app = data["applications"][0]
    bad = [fy for fy, v in app.items() if v[0] + v[1] != v[2]]
    check(not bad, "asylum applications: affirmative + defensive = total filed in every year"
          + (f" except {bad}" if bad else ""))
    flat = [x for rows in (pending, flows, hist, dec, app) for v in rows.values() for x in v]
    check(all(x >= 0 for x in flat), f"no negative figure ({len(flat)} figures)")
    check(sorted(dec) == sorted(app) == sorted(pending), "the asylum tables cover the same years as table 1")

    # Partial year: a quarter label, a date before the year's end, or an average over fewer months.
    as_of = datetime.date.fromisoformat(data["pending"][1])
    newest = max(pending)
    quarters = {fy: q for v in data.values() for fy, q in v[2].items()}
    partial_years = sorted(set(quarters) | set(partial) | ({newest} if as_of <= fiscal_year_end(newest) else set()))
    print(f"  note  newest fiscal year FY{newest} ends {fiscal_year_end(newest)}; data generated {as_of}; "
          + (f"PARTIAL years: {partial_years}" if partial_years
             else f"it is a full year, generated {(as_of - fiscal_year_end(newest)).days} days after it ended"))
    return data, partial_years


# --------------------------------------------------------------------------
# B. Statistics Yearbooks
# --------------------------------------------------------------------------

YEARBOOKS = [
    # edition, file, {table: page}
    (2000, "eoir/statspub/SYB2000Final.pdf", {"disposition_old": 31, "receipts_chart": 33}),
    (2001, "eoir/statspub/FY01syb.pdf", {"disposition_old": 32}),
    (2003, "eoir/statspub/fy03syb.pdf", {"receipts_type": 26, "receipts_completions": 27, "grant_rate": 31,
                                         "grant_rate_by_type": 32, "disposition": 33}),
    (2004, "eoir/statspub/fy04syb.pdf", {"receipts_type": 27, "receipts_completions": 28, "grant_rate": 33,
                                         "grant_rate_by_type": 34, "disposition": 35}),
    (2005, "eoir/statspub/fy05syb.pdf", {"receipts_type": 27, "receipts_completions": 28, "grant_rate": 33,
                                         "grant_rate_by_type": 34, "disposition": 35}),
    (2006, "eoir/statspub/fy06syb.pdf", {"receipts_type": 28, "receipts_completions": 29, "grant_rate": 34,
                                         "grant_rate_by_type": 35, "disposition": 36}),
    (2007, "eoir/statspub/fy07syb.pdf", {"receipts_type": 28, "receipts_completions": 29, "grant_rate": 34,
                                         "grant_rate_by_type": 35, "disposition": 36}),
    (2008, "eoir/statspub/fy08syb.pdf", {"receipts_type": 28, "receipts_completions": 29, "grant_rate": 34,
                                         "grant_rate_by_type": 35, "disposition": 36}),
    (2009, "eoir/statspub/fy09syb.pdf", {"receipts_type": 27, "receipts_completions": 28, "grant_rate": 32,
                                         "grant_rate_by_type": 33, "disposition": 34}),
    (2010, "eoir/statspub/fy10syb.pdf", {"receipts_type": 27, "receipts_completions": 28, "grant_rate": 32,
                                         "grant_rate_by_type": 33, "disposition": 34}),
    (2011, "eoir/statspub/fy11syb.pdf", {"receipts_type": 30, "receipts_completions": 31, "grant_rate": 35,
                                         "grant_rate_by_type": 36, "disposition": 37}),
    (2012, "eoir/statspub/fy12syb.pdf", {"receipts_type": 30, "receipts_completions": 31, "grant_rate": 35,
                                         "grant_rate_by_type": 36, "disposition": 37}),
    (2013, "eoir/statspub/fy13syb.pdf", {"receipts_type": 35, "receipts_completions": 36, "grant_rate": 38,
                                         "grant_rate_by_type": 40, "disposition": 41, "court_pending": 64}),
    (2014, "eoir/pages/attachments/2015/03/16/fy14syb.pdf",
     {"receipts_type": 34, "receipts_completions": 35, "grant_rate": 37, "grant_rate_by_type": 39,
      "disposition": 40, "court_pending": 63}),
    (2015, "eoir/page/file/fysb15/fy_2015_syb.pdf",
     {"receipts_type": 35, "receipts_completions": 36, "grant_rate": 38, "grant_rate_by_type": 40,
      "disposition": 41, "court_pending": 65}),
    (2016, "eoir/page/file/fysb16/fy_2016_syb.pdf",
     {"receipts_type": 34, "receipts_completions": 35, "grant_rate": 37, "grant_rate_by_type": 39,
      "disposition": 40, "court_pending": 64}),
]
# What a page must say (spaces removed: several editions' text has none) and its header.
PAGE = {
    "receipts_type": (["AsylumReceipts"], r"Affirmative\s*Defensive\s*(Unknown\s*)?Total"),
    "receipts_completions": (["AsylumReceiptsandCompletions"], r"(?m)^\s*Receipts\s*Completions\s*$"),
    "grant_rate": (["AsylumGrantRate"], r"Grants\s*Denials\s*Grant\s*Rate"),
    "grant_rate_by_type": (["AffirmativeGrant", "DefensiveGrant"], r"Grants\s*Denials"),
    "disposition": (["AsylumCompletionsbyDisposition"], r"Grants\s*Denials\s*Withdrawn\s*Abandoned\s*Other\s*Total"),
    "disposition_old": (["IJAsylum"], r"Grants\s*Denials\s*Other\s*Withdrawals\s*Abandon\s*Total\s*Grant"),
    "court_pending": (["ImmigrationCourtPending"], r"End\s*Of\s*Pending"),
    "receipts_chart": (["TotalAsylumReceipts", "NumberofExpeditedAsylumReceipts"], r"Expedited\s*Asylum\s*Receipts"),
}
FY_ROW = re.compile(r"FY\s?(\d\d)((?:\s+[\d,]+%?)+)\s*$")
TYPE_HEADING = {"AffirmativeGrant": "affirmative", "DefensiveGrant": "defensive"}


def four_digit(yy):
    return 1900 + yy if yy >= 80 else 2000 + yy


def yearbook_page(pdf, path, edition, table, n):
    """Rows of one yearbook table: [(fiscal_year, yy label, tokens, kind)], and the page's printed date."""
    r = Reading(pdf, path, n)
    where = f"{path.relative_to(RAW).as_posix()} p{n} ({table})"
    must, header = PAGE[table]
    for words in must:
        if words.lower() not in r.squashed.lower():
            raise SystemExit(f"FAIL: {where}: the page does not say {words!r}")
    if not re.search(header, r.text):
        raise SystemExit(f"FAIL: {where}: header not found ({header})")
    # The page footer: "... Statistics Yearbook March 2017", "Office of Planning and Analysis January 9, 2001".
    footers = [line for line in r.text.splitlines()
               if re.search(r"YearBook|Yearbook|OfficeofPlanningandAnalysis", re.sub(r"\s+", "", line)) and DATE.search(line)]
    if not footers:
        raise SystemExit(f"FAIL: {where}: no dated footer on the page")
    printed = iso_date(footers[-1], where)
    rows, kind = [], None
    for line in r.text.splitlines():
        squashed = re.sub(r"\s+", "", line)
        for words, name in TYPE_HEADING.items():
            if words in squashed:
                kind = name
        m = FY_ROW.search(line.strip())
        if not m:
            continue
        tokens = m[2].split()
        rows.append((four_digit(int(m[1])), m[1], tokens, kind if table == "grant_rate_by_type" else None))
    want = list(range(edition - 4, edition + 1))
    if table == "grant_rate_by_type":
        for name in ("affirmative", "defensive"):
            if sorted(fy for fy, _, _, k in rows if k == name) != want:
                raise SystemExit(f"FAIL: {where}: {name} rows are not FY{want[0]}-FY{want[-1]}: {rows}")
        if len(rows) != 10:
            raise SystemExit(f"FAIL: {where}: {len(rows)} rows, expected 10")
    elif sorted(fy for fy, _, _, _ in rows) != want:
        raise SystemExit(f"FAIL: {where}: rows are not FY{want[0]}-FY{want[-1]}: {[(fy, t) for fy, _, t, _ in rows]}")
    for fy, yy, tokens, _ in rows:
        r.confirm(r"FY\s?" + yy, tokens)
    return rows, printed, r


def read_yearbooks():
    """{(table, fiscal_year): [(edition, {measure: value}, page, source, printed date)]} and per-edition checks."""
    print("\nB. Statistics Yearbooks")
    found: dict = {}
    problems: dict = {k: [] for k in ("sum", "receipts", "link", "rate", "type")}
    unknown_type = []
    n_rate = 0

    def keep(table, fy, edition, values, page, rel, printed):
        found.setdefault((table, fy), []).append((edition, values, page, rel, printed))

    for edition, rel, pages in YEARBOOKS:
        path = RAW / rel
        got = {}
        with pdfplumber.open(path) as pdf:
            for table, n in pages.items():
                rows, printed, reading = yearbook_page(pdf, path, edition, table, n)
                got[table] = (rows, printed, n)
                if table == "receipts_chart":
                    # Figure 20's labels; the text under it and Figure 18 (six pages back) repeat them.
                    fig18 = Reading(pdf, path, n - 6)
                    said = set(re.findall(r"\d[\d,]*", reading.text.split("Figure 20")[-1] + fig18.text))
                    for fy, _, tokens, _ in rows:
                        if len(tokens) != 1 or tokens[0] not in said:
                            problems["link"].append(f"FY{edition} ed. FY{fy} receipts {tokens} not repeated on p{n} or p{n - 6}")
        where = f"FY{edition} ed."
        for table, (rows, printed, n) in got.items():
            for fy, _, tokens, kind in rows:
                if table == "receipts_type":
                    if len(tokens) not in (3, 4):
                        raise SystemExit(f"FAIL: {rel} p{n}: receipts row has {len(tokens)} figures")
                    v = [num(t) for t in tokens]
                    values = {"received_affirmative": v[0], "received_defensive": v[1], "received": v[-1]}
                    if len(v) == 4:
                        values["received_unknown_type"] = v[2]
                    if sum(v[:-1]) != v[-1]:
                        problems["receipts"].append(f"{where} FY{fy}: {v}")
                elif table == "receipts_completions":
                    if len(tokens) != 2:
                        raise SystemExit(f"FAIL: {rel} p{n}: receipts/completions row has {len(tokens)} figures")
                    values = {"received": num(tokens[0]), "completed": num(tokens[1])}
                elif table == "receipts_chart":
                    values = {"received": num(tokens[0])}
                elif table == "court_pending":
                    if len(tokens) != 1:
                        raise SystemExit(f"FAIL: {rel} p{n}: pending row has {len(tokens)} figures")
                    values = {"pending_cases": num(tokens[0])}
                elif table in ("grant_rate", "grant_rate_by_type"):
                    if len(tokens) != 3 or not tokens[2].endswith("%"):
                        raise SystemExit(f"FAIL: {rel} p{n}: grant-rate row is not grants, denials, rate: {tokens}")
                    g, d, rate = num(tokens[0]), num(tokens[1]), num(tokens[2][:-1])
                    suffix = "" if kind is None else "_" + kind
                    values = {"granted" + suffix: g, "denied" + suffix: d, "grant_rate" + suffix: rate}
                    n_rate += 1
                    if abs(100 * g / (g + d) - rate) > 1.0:
                        problems["rate"].append(f"{where} FY{fy}{suffix}: {g:,} / ({g:,} + {d:,}) = "
                                                f"{100 * g / (g + d):.1f}%, printed {rate}%")
                else:                                   # disposition, disposition_old
                    old = table == "disposition_old"
                    if len(tokens) != (7 if old else 6):
                        raise SystemExit(f"FAIL: {rel} p{n}: disposition row has {len(tokens)} figures")
                    v = [num(t) for t in tokens[:6]]
                    names = (["granted", "denied", "other", "withdrawn", "abandoned", "completed"] if old
                             else ["granted", "denied", "withdrawn", "abandoned", "other", "completed"])
                    values = dict(zip(names, v))
                    if sum(v[:5]) != v[5]:
                        problems["sum"].append(f"{where} FY{fy}: {v}")
                    if old:
                        rate = num(tokens[6][:-1])
                        values["grant_rate"] = rate
                        n_rate += 1
                        g, d = values["granted"], values["denied"]
                        if abs(100 * g / (g + d) - rate) > 1.0:
                            problems["rate"].append(f"{where} FY{fy}: {100 * g / (g + d):.1f}%, printed {rate}%")
                keep(table if kind is None else table + "_" + kind, fy, edition, values, n, rel, printed)
        # The same figure printed in two tables of one edition.
        for fy in range(edition - 4, edition + 1):
            one = {t: next((v for e, v, *_ in found.get((t, fy), []) if e == edition), None)
                   for t in ("receipts_type", "receipts_completions", "grant_rate", "disposition",
                             "grant_rate_by_type_affirmative", "grant_rate_by_type_defensive")}
            if one["receipts_type"] and one["receipts_completions"] \
                    and one["receipts_type"]["received"] != one["receipts_completions"]["received"]:
                problems["link"].append(f"{where} FY{fy}: receipts {one['receipts_type']['received']:,} by type, "
                                        f"{one['receipts_completions']['received']:,} beside completions")
            if one["disposition"] and one["receipts_completions"] \
                    and one["disposition"]["completed"] != one["receipts_completions"]["completed"]:
                problems["link"].append(f"{where} FY{fy}: completions {one['disposition']['completed']:,} by disposition, "
                                        f"{one['receipts_completions']['completed']:,} beside receipts")
            if one["disposition"] and one["grant_rate"] and (
                    one["disposition"]["granted"], one["disposition"]["denied"]) != (
                    one["grant_rate"]["granted"], one["grant_rate"]["denied"]):
                problems["link"].append(f"{where} FY{fy}: grants and denials differ between the grant-rate table "
                                        f"and the disposition table")
            a, d, g = one["grant_rate_by_type_affirmative"], one["grant_rate_by_type_defensive"], one["grant_rate"]
            if a and d and g:
                for what in ("granted", "denied"):
                    rest = g[what] - a[what + "_affirmative"] - d[what + "_defensive"]
                    if rest:
                        unknown_type.append((edition, fy, what, rest))
                    if rest < 0 or rest > 0.02 * g[what]:
                        problems["type"].append(f"{where} FY{fy}: {what} affirmative + defensive leave {rest:,} of {g[what]:,}")
        tables = ", ".join(f"{t} p{n}" for t, (_, _, n) in got.items())
        print(f"  read  FY{edition} edition ({rel}; pages dated {sorted({p for _, p, _ in got.values()})}): {tables}")

    print("\nCHECK 2  each yearbook table against its own totals and against the same figure printed elsewhere in the edition")
    n_disp = sum(len(v) for (t, _), v in found.items() if t.startswith("disposition"))
    check(not problems["sum"], f"outcomes add up to the printed total of completions in all {n_disp} rows"
          + ("".join("\n          " + p for p in problems["sum"])))
    n_rec = sum(len(v) for (t, _), v in found.items() if t == "receipts_type")
    check(not problems["receipts"], f"affirmative + defensive (+ unknown) = total receipts in all {n_rec} rows"
          + ("".join("\n          " + p for p in problems["receipts"])))
    check(not problems["link"], "receipts, completions, grants and denials are the same wherever an edition prints "
          "them twice; the FY2000 chart labels are repeated in the text" + ("".join("\n          " + p for p in problems["link"])))
    check(not problems["rate"], f"the printed grant rate is grants / (grants + denials) within one point in all {n_rate} rows"
          + ("".join("\n          " + p for p in problems["rate"])))
    most = max((abs(r) for *_, r in unknown_type), default=0)
    check(not problems["type"], f"affirmative + defensive grants and denials never exceed the total; the rest (type "
          f"unknown) is at most {most:,} in a year" + ("".join("\n          " + p for p in problems["type"])))
    return found


def newest_per_year(found, tables, editions=lambda e: True):
    """{fiscal_year: (edition, values, page, source, printed, {measure: [(edition, value)] printed differently)}

    Only the editions that `editions` accepts are considered."""
    # One reading per (fiscal year, edition): the group's tables merged, the first-named table winning.
    merged: dict = {}
    for table in reversed(tables):
        for (t, fy), readings in found.items():
            if t != table:
                continue
            for edition, values, page, rel, printed in readings:
                if not editions(edition):
                    continue
                old = merged.get((fy, edition), (edition, {}, page, rel, printed))
                merged[(fy, edition)] = (edition, {**old[1], **values}, page, rel, printed)
    out: dict = {}
    for (fy, _), reading in merged.items():
        out.setdefault(fy, []).append(reading)
    chosen = {}
    for fy, readings in out.items():
        readings.sort(key=lambda x: x[0])
        edition, values, page, rel, printed = readings[-1]
        other = {}
        for e, v, *_ in readings[:-1]:
            for measure, value in v.items():
                if measure in values and value != values[measure]:
                    other.setdefault(measure, []).append((e, value))
        chosen[fy] = (edition, values, page, rel, printed, other)
    return chosen


# --------------------------------------------------------------------------
# Output
# --------------------------------------------------------------------------

CASELOAD_COLUMNS = ["fiscal_year", "pending_cases", "new_cases", "total_completions", "as_of", "partial_year",
                    "source_file", "pending_cases_yearbook", "yearbook_edition", "yearbook_as_of",
                    "yearbook_source_file", "note"]
ASYLUM_COLUMNS = ["fiscal_year", "measure", "value", "unit", "series", "edition", "as_of", "source_file", "page", "note"]
CURRENT_SERIES = "Adjudication Statistics"
# The FY2013 edition introduced "a new methodology ... for counting matters received and matters
# completed" (its foreword), so the yearbooks are two series, with FY2009-FY2012 in both.
NEW_METHOD_FROM = 2013
YEARBOOK_OLD = "Statistics Yearbook, editions to FY2012"
YEARBOOK_NEW = "Statistics Yearbook, editions from FY2013"
YEARBOOK_SERIES = [(YEARBOOK_OLD, lambda e: e < NEW_METHOD_FROM), (YEARBOOK_NEW, lambda e: e >= NEW_METHOD_FROM)]
SERIES_ORDER = [YEARBOOK_OLD, YEARBOOK_NEW, CURRENT_SERIES]
# (table group, tables that print it in order of preference, measures, unit)
YEARBOOK_OUTPUT = [
    (("receipts_type", "receipts_completions", "receipts_chart"),
     ["received", "received_affirmative", "received_defensive", "received_unknown_type"], "cases"),
    (("disposition", "disposition_old"),
     ["completed", "granted", "denied", "withdrawn", "abandoned", "other"], "cases"),
    (("grant_rate", "disposition_old"), ["grant_rate"], "percent"),
    (("grant_rate_by_type_affirmative",), ["granted_affirmative", "denied_affirmative", "grant_rate_affirmative"], "cases"),
    (("grant_rate_by_type_defensive",), ["granted_defensive", "denied_defensive", "grant_rate_defensive"], "cases"),
]
MEASURE_ORDER = ["received", "received_affirmative", "received_defensive", "received_unknown_type", "pending",
                 "completed", "granted", "denied", "abandoned", "not_adjudicated", "withdrawn", "admin_closure",
                 "other", "grant_rate", "granted_affirmative", "denied_affirmative", "grant_rate_affirmative",
                 "granted_defensive", "denied_defensive", "grant_rate_defensive"]


def build(data, partial_years, found):
    pending, _, hist = data["pending"][0], data["flows"][0], data["historical"][0]
    as_of = data["pending"][1]
    newest = max(pending)
    days = (datetime.date.fromisoformat(as_of) - fiscal_year_end(newest)).days

    def year_note(fy):
        if fy in partial_years:
            return "partial fiscal year"
        if fy == newest:
            return f"full fiscal year; data generated {days} days after it ended"
        return ""

    # ---- caseload
    yb = newest_per_year(found, ("court_pending",))
    caseload = []
    for fy in sorted(hist):
        row = {"fiscal_year": fy, "pending_cases": pending[fy][0] if fy in pending else "",
               "new_cases": hist[fy][0], "total_completions": hist[fy][2], "as_of": as_of,
               "partial_year": int(fy in partial_years),
               "source_file": data["pending"][3] if fy in pending else data["historical"][3], "note": year_note(fy)}
        if fy in yb:
            edition, values, page, rel, printed, other = yb[fy]
            row.update(pending_cases_yearbook=values["pending_cases"], yearbook_edition=f"FY{edition}",
                       yearbook_as_of=printed, yearbook_source_file=rel)
            if other.get("pending_cases"):
                row["note"] = "; ".join(x for x in [row["note"], "yearbook pending also printed: " + ", ".join(
                    f"{v:,} (FY{e} ed.)" for e, v in other["pending_cases"])] if x)
        caseload.append(row)

    # ---- asylum
    asylum = []
    app, dec = data["applications"], data["decisions"]
    for fy in sorted(app[0]):
        a, d = app[0][fy], dec[0][fy]
        for measure, value, unit, src in (
                ("received", a[2], "applications", app), ("received_affirmative", a[0], "applications", app),
                ("received_defensive", a[1], "applications", app), ("pending", a[3], "applications", app),
                ("completed", d[6], "decisions", dec), ("granted", d[0], "decisions", dec),
                ("denied", d[1], "decisions", dec), ("abandoned", d[2], "decisions", dec),
                ("not_adjudicated", d[3], "decisions", dec), ("withdrawn", d[4], "decisions", dec),
                ("admin_closure", d[5], "decisions", dec)):
            asylum.append({"fiscal_year": fy, "measure": measure, "value": value, "unit": unit,
                           "series": CURRENT_SERIES, "edition": CURRENT["applications" if src is app else "decisions"][1],
                           "as_of": src[1], "source_file": src[3], "page": 1, "note": year_note(fy)})
    revisions = []
    for series, editions in YEARBOOK_SERIES:
        for tables, measures, unit in YEARBOOK_OUTPUT:
            chosen = newest_per_year(found, tables, editions)
            for fy in sorted(chosen):
                edition, values, page, rel, printed, other = chosen[fy]
                for measure in measures:
                    if measure not in values:
                        continue
                    note = ""
                    if other.get(measure):
                        note = "also printed: " + ", ".join(f"{v:,} (FY{e} ed.)" for e, v in other[measure])
                        for e, v in other[measure]:
                            revisions.append((series, measure, fy, e, v, edition, values[measure]))
                    asylum.append({"fiscal_year": fy, "measure": measure, "value": values[measure],
                                   "unit": "percent" if measure.startswith("grant_rate") else unit,
                                   "series": series, "edition": f"FY{edition}", "as_of": printed,
                                   "source_file": rel, "page": page, "note": note})
    order = {m: i for i, m in enumerate(MEASURE_ORDER)}
    asylum.sort(key=lambda r: (SERIES_ORDER.index(r["series"]), order[r["measure"]], r["fiscal_year"]))
    return caseload, asylum, revisions


def report(caseload, asylum, revisions, data):
    print("\nCHECK 3  second and third readings of every row")
    check(Reading.words_bad == 0, f"word-position reading finds {Reading.words_ok} of "
          f"{Reading.words_ok + Reading.words_bad} rows, each with its figures in order on one line")
    if PDFTOTEXT:
        total = Reading.tool_ok + Reading.tool_loose + Reading.tool_bad
        check(Reading.tool_bad == 0, f"pdftotext finds {Reading.tool_ok} of {total} rows on one line; the "
              f"other {Reading.tool_loose} sit beside a chart and every figure of theirs is on the page"
              + (f"; {Reading.tool_bad} rows have a figure it does not print" if Reading.tool_bad else ""))
    else:
        print("  note  pdftotext is not installed; the third reading was skipped")

    print("\nCHECK 4  coverage and shape of the output")
    years = [r["fiscal_year"] for r in caseload]
    check(years == list(range(years[0], years[-1] + 1)) and len(set(years)) == len(years),
          f"caseload: one row per fiscal year, FY{years[0]}-FY{years[-1]}, none missing ({len(years)} rows)")
    have = [r["fiscal_year"] for r in caseload if r["pending_cases"] != ""]
    check(have == list(range(have[0], have[-1] + 1)), f"caseload: pending_cases FY{have[0]}-FY{have[-1]}, none missing")
    have = [r["fiscal_year"] for r in caseload if r.get("pending_cases_yearbook", "") != ""]
    check(have == list(range(have[0], have[-1] + 1)), f"caseload: pending_cases_yearbook FY{have[0]}-FY{have[-1]}, none missing")
    keys = [(r["series"], r["measure"], r["fiscal_year"]) for r in asylum]
    check(len(keys) == len(set(keys)), f"asylum: one row per series, measure and fiscal year ({len(keys)} rows)")
    gaps = []
    for series in SERIES_ORDER:
        for measure in MEASURE_ORDER:
            ys = sorted(r["fiscal_year"] for r in asylum if r["series"] == series and r["measure"] == measure)
            if ys:
                print(f"        {series:42} {measure:24} FY{ys[0]}-FY{ys[-1]}  {len(ys)} rows")
                if ys != list(range(ys[0], ys[-1] + 1)):
                    gaps.append((series, measure))
    check(not gaps, "asylum: every measure covers consecutive fiscal years" + (f" except {gaps}" if gaps else ""))
    span = {s: sorted({r["fiscal_year"] for r in asylum if r["series"] == s}) for s in SERIES_ORDER}
    both = set(span[YEARBOOK_NEW]) & set(span[CURRENT_SERIES])
    check(not both and span[CURRENT_SERIES][0] == span[YEARBOOK_NEW][-1] + 1,
          f"asylum: the yearbooks end at FY{span[YEARBOOK_NEW][-1]} and the current tables start at "
          f"FY{span[CURRENT_SERIES][0]}; no year is in both")
    overlap = sorted(set(span[YEARBOOK_OLD]) & set(span[YEARBOOK_NEW]))
    check(overlap == list(range(NEW_METHOD_FROM - 4, NEW_METHOD_FROM)),
          f"asylum: the two yearbook series overlap in FY{overlap[0]}-FY{overlap[-1]} only")
    check(all(isinstance(r["value"], int) and r["value"] >= 0 for r in asylum), "asylum: every value is a whole number, none negative")
    check(all(r["source_file"] and (RAW / r["source_file"]).is_file() for r in asylum + caseload)
          and all((RAW / r["yearbook_source_file"]).is_file() for r in caseload if r.get("yearbook_source_file")),
          "every row names a source file that exists under data/raw/eoir")
    value = {(r["series"], r["measure"], r["fiscal_year"]): r["value"] for r in asylum}
    bad = []
    for series in (YEARBOOK_OLD, YEARBOOK_NEW):
        for fy in span[series]:
            parts = [value.get((series, m, fy)) for m in ("granted", "denied", "withdrawn", "abandoned", "other")]
            if None not in parts and sum(parts) != value[(series, "completed", fy)]:
                bad.append((series, fy))
            rec = [value.get((series, m, fy)) for m in ("received_affirmative", "received_defensive")]
            if None not in rec and sum(rec) + value.get((series, "received_unknown_type", fy), 0) \
                    != value[(series, "received", fy)]:
                bad.append((series, fy))
    check(not bad, "asylum: the identities still hold in the output after choosing the newest edition per year"
          + (f" except {bad}" if bad else ""))

    print("\nCHECK 5  where yearbook editions disagree (the newest of each series is kept; older figures are in `note`)")
    for series in (YEARBOOK_OLD, YEARBOOK_NEW):
        by_measure = {}
        for s, measure, fy, e, old, kept_edition, kept in revisions:
            if s == series:
                by_measure.setdefault(measure, []).append(
                    (abs(kept - old) / old if old else 0, fy, e, old, kept_edition, kept))
        print(f"        {series}")
        for measure in MEASURE_ORDER:
            if measure not in by_measure or measure.startswith("grant_rate"):
                continue
            worst = max(by_measure[measure])
            print(f"          {measure:24} {len(by_measure[measure]):3} older figures differ; largest: FY{worst[1]} "
                  f"{worst[3]:,} (FY{worst[2]} ed.) -> {worst[5]:,} (FY{worst[4]} ed.), {100 * worst[0]:.0f}%")
    yb = [(r["fiscal_year"], r["note"]) for r in caseload if "yearbook pending also printed" in r["note"]]
    for fy, note in yb:
        print(f"        pending_cases_yearbook   FY{fy}: {note}")
    print(f"        the change of method at the FY{NEW_METHOD_FROM} edition, in the years both series print:")
    for fy in overlap:
        print(f"          FY{fy}: " + "; ".join(
            f"{m} {value[(YEARBOOK_OLD, m, fy)]:,} -> {value[(YEARBOOK_NEW, m, fy)]:,}"
            for m in ("received", "completed", "granted", "denied", "other")))
    print("  note  informational; no figure is changed")

    print("\nCHECK 6  pending cases against the year's new cases and completions")
    rows = {r["fiscal_year"]: r for r in caseload}
    worst = 0.0
    for fy in sorted(rows):
        r, p = rows[fy], rows.get(fy - 1)
        if r["pending_cases"] == "" or not p or p["pending_cases"] == "":
            continue
        change = r["pending_cases"] - p["pending_cases"]
        net = r["new_cases"] - r["total_completions"]
        worst = max(worst, abs(change - net) / r["pending_cases"])
        print(f"        FY{fy}: pending {p['pending_cases']:>9,} -> {r['pending_cases']:>9,} ({change:+10,}); "
              f"new - completed {net:+10,}; unexplained {change - net:+8,}")
    check(worst <= 0.05, f"the unexplained part is never more than 5% of pending cases (largest {100 * worst:.1f}%)")
    last_yb = max(fy for fy in rows if rows[fy].get("pending_cases_yearbook", "") != "")
    first = min(fy for fy in rows if rows[fy]["pending_cases"] != "")
    if first == last_yb + 1:
        a, b = rows[last_yb]["pending_cases_yearbook"], rows[first]["pending_cases"]
        net = rows[first]["new_cases"] - rows[first]["total_completions"]
        print(f"  note  yearbook count for FY{last_yb} {a:,}; current count for FY{first} {b:,}: a rise of {b - a:,} "
              f"in a year whose new cases less completions were {net:,}. The two counts are not the same measure "
              f"(difference about {b - a - net:,}).")

    print("\nCHECK 7  pending asylum applications against applications filed and asylum decisions (informational)")
    for fy in sorted(k[2] for k in value if k[:2] == (CURRENT_SERIES, "pending")):
        prev = value.get((CURRENT_SERIES, "pending", fy - 1))
        if prev is None:
            continue
        change = value[(CURRENT_SERIES, "pending", fy)] - prev
        net = value[(CURRENT_SERIES, "received", fy)] - value[(CURRENT_SERIES, "completed", fy)]
        print(f"        FY{fy}: pending {change:+10,}; filed - decisions {net:+10,}; difference {change - net:+10,}")
    print("  note  the decisions table does not account for the change in pending applications; do not derive one from the other")

    print("\nLatest figures")
    last = caseload[-1]
    print(f"  FY{last['fiscal_year']} (data generated {last['as_of']}): pending cases {last['pending_cases']:,}; "
          f"new cases {last['new_cases']:,}; total completions {last['total_completions']:,}")
    fy = last["fiscal_year"]
    line = ", ".join(f"{m} {value[(CURRENT_SERIES, m, fy)]:,}" for m in MEASURE_ORDER if (CURRENT_SERIES, m, fy) in value)
    print(f"  asylum FY{fy}: {line}")
    peak = max((r for r in caseload if r["pending_cases"] != ""), key=lambda r: r["pending_cases"])
    print(f"  pending cases peaked at {peak['pending_cases']:,} at the end of FY{peak['fiscal_year']}")


def main():
    data, partial_years = current_tables()
    found = read_yearbooks()
    caseload, asylum, revisions = build(data, partial_years, found)
    report(caseload, asylum, revisions, data)
    if failures:
        print(f"\nFAILED: {len(failures)} problem(s); nothing written")
        for f in failures[:40]:
            print("  -", f)
        return 1
    for name, columns, rows in (("eoir_court_caseload.csv", CASELOAD_COLUMNS, caseload),
                                ("eoir_asylum.csv", ASYLUM_COLUMNS, asylum)):
        with open(OUT / name, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=columns, lineterminator="\n", extrasaction="ignore")
            w.writeheader()
            w.writerows(rows)
        print(f"\nwrote data/history/{name}: {len(rows)} rows")
    return 0


if __name__ == "__main__":
    sys.exit(main())
