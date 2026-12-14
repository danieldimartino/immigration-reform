"""Read State's annual immigrant-visa waiting-list reports into one tidy CSV.

One-time tool (rerun if another year's report is added to the archive). The
source is the State Department's "Annual Report of Immigrant Visa Applicants in
the Family-sponsored and Employment-based preferences Registered at the
National Visa Center as of November 1, <year>". The reports held are for 2009
to 2018, 2020 and 2021 (there is no 2019 report in the archive), as PDFs in
data/raw/state_visas/third_party_cis/waiting_list/. They are copies kept by
cis.org, not files from State's own site. All twelve are Word documents saved
as PDF, so the text is State's own typing, not OCR.

What the figures are: people (principal applicants AND the spouses and children
who would immigrate with them) whose approved petition is at the National Visa
Center waiting for a numerically limited immigrant visa. People waiting inside
the United States for adjustment of status at USCIS are NOT counted, which is
why the employment figures are small.

Writes data/history/nvc_waiting_list.csv with columns
    report_year, as_of, table, category, country, applicants, source_file

report_year / as_of
    The November-1 date in the title on the report's first page (never the
    file name).
table
    category_total       the summary table: one row per category plus the
                         printed FAMILY_TOTAL, EMPLOYMENT_TOTAL and TOTAL lines,
                         country = Worldwide. Do not sum this table blindly:
                         the three total rows repeat their components.
    category_by_country  the "top countries" list inside one category, with
                         its "All Others" line and its Worldwide total line.
    top_countries_family / top_countries_employment / top_countries_all
                         the overall top-countries lists (category =
                         FAMILY_TOTAL, EMPLOYMENT_TOTAL, TOTAL), again with
                         All Others and Worldwide.
category
    F1 F2A F2B F3 F4 FAMILY_TOTAL E1 E2 E3 EW E4 E5 EMPLOYMENT_TOTAL TOTAL.
    Every report gives employment third preference in two parts, so E3 here is
    always skilled workers and professionals only and EW is "other workers";
    the printed "EMPLOYMENT THIRD TOTAL" (E3 + EW) and "FAMILY SECOND TOTAL"
    (F2A + F2B) are used in the checks and not written out.

Only each report's own November-1 figures are written. The prior-year column
that most reports print beside them is read only for the cross-check; it is
the one place the November 1, 2019 totals survive (in the 2020 report), and
the tool prints those rather than writing them.

State's own caveat, to carry with the numbers: the 2020 and 2021 reports say
their totals "are considerably higher than would normally be expected"
because COVID-19 kept consular posts from processing cases, which stayed at
the National Visa Center. The reports give no reason for the jump in the
family third and fourth preference between 2009 and 2010 (+54% and +46%).

Things in the reports that are easy to get wrong, and how they are handled:
  * Which table is which is decided by the section heading above it
    ("Employment THIRD Preference:", 'Employment Third "Other Workers":'), not
    by the column header, because the 2010-2015 reports print the
    skilled-worker column header over the other-workers list. Every list's
    worldwide total must then equal that category's line in the summary table.
  * The summary table's column labels drift: "FY2009 / FY2010" in the 2010
    report means November 1 of those years, while "FY 2011 / FY 2012" in the
    2011 report (and "FY 2012 / FY 2013" in the 2012 report) means November 1
    of the year before each label. The right-hand column is taken as the
    report's own; the cross-check against the previous report, the country
    lists' totals and, from 2015, the chart data rows confirm it.
  * A country appears in a list only when it is among that year's largest, so
    a country missing from a list is "not shown", never zero.
  * Country names are as printed, with spacing around hyphens removed
    ("China - mainland born" is "China-mainland born") and the five variant
    spellings in ALIASES brought to one form.
  * The by-region tables and the charts are not extracted (the data rows under
    the 2015-2021 bar charts are compared with the summary table).

Checks (the CSV is written, and the exit code is 0, only if every report is
read in full and 1 and 2 pass; the rest are listed for a person to judge):
  1. In every country list, countries + All Others = the printed total.
  2. Category lines sum to the printed second-preference, third-preference,
     family, employment and grand totals; each country list's total equals the
     matching summary line.
  3. Each report's prior-year column against the previous report's own figures.
  4. A report_year x category matrix of worldwide totals, for the eye.
  Also State's own arithmetic: every printed percentage and change, the chart
  data rows, the prior-year column's sums, and each country's figures across
  lists (family + employment = combined; categories add up to the overall).

Run:  python tools/extract_waiting_list.py
"""
from __future__ import annotations

import csv
import re
import sys
from pathlib import Path

import pdfplumber

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "state_visas" / "third_party_cis" / "waiting_list"
OUT = ROOT / "data" / "history" / "nvc_waiting_list.csv"

FAMILY = ["F1", "F2A", "F2B", "F3", "F4"]
EMPLOYMENT = ["E1", "E2", "E3", "EW", "E4", "E5"]
CATEGORIES = FAMILY + ["FAMILY_TOTAL"] + EMPLOYMENT + ["EMPLOYMENT_TOTAL", "TOTAL"]
OVERALL = {
    "top_countries_family": "FAMILY_TOTAL",
    "top_countries_employment": "EMPLOYMENT_TOTAL",
    "top_countries_all": "TOTAL",
}
TABLE_ORDER = ["category_total", "category_by_country", *OVERALL]

# Spellings brought to one form (applied after hyphen spacing is removed), so
# that one country is one name in every year and list.
ALIASES = {
    "China-Taiwan": "China-Taiwan born",                                      # 2009 F4
    "Great Britain": "Great Britain and Northern Ireland",                    # 2009 E1
    "Great Britain & Northern Ireland": "Great Britain and Northern Ireland",  # 2011-2013 E1
    "Hong Kong, S.A.R.": "Hong Kong S.A.R.",                                  # 2021 E5
    "South Korea": "Korea, South",                                            # 2009-2013 F3, F4
}

INT = r"\d{1,3}(?:,\d{3})*"
ROUNDING = 0.1501  # printed percentages are to one decimal and State truncates some; list only larger gaps
TITLE = re.compile(r"as of (\w+) (\d{1,2}), ((?:19|20)\d{2})")
COLUMN_YEAR = re.compile(r"(?:FY ?|Nov\. ?1, ?)((?:19|20)\d{2})(?!\d)")  # "FY2010", "Nov. 1, 2014"

# The summary table. "TOTAL" alone is the family or the employment total,
# depending on the block it closes.
SUMMARY_LABELS = [
    (re.compile(r"^FAMILY FIRST\b"), "F1"),
    (re.compile(r"^FAMILY SECOND TOTAL\b"), "F2_TOTAL"),
    (re.compile(r"^2A ?- ?Spouses/Children:?"), "F2A"),
    (re.compile(r"^2B ?- ?Adult Sons/Daughters:?"), "F2B"),
    (re.compile(r"^FAMILY THIRD\b"), "F3"),
    (re.compile(r"^FAMILY FOURTH\b"), "F4"),
    (re.compile(r"^EMPLOYMENT FIRST\b"), "E1"),
    (re.compile(r"^EMPLOYMENT SECOND\b"), "E2"),
    (re.compile(r"^EMPLOYMENT THIRD TOTAL\b"), "E3_TOTAL"),
    (re.compile(r"^Skilled Workers:"), "E3"),
    (re.compile(r"^Other Workers:"), "EW"),
    (re.compile(r"^EMPLOYMENT FOURTH(?: TOTAL)?\b"), "E4"),
    (re.compile(r"^EMPLOYMENT FIFTH(?: TOTAL)?\b"), "E5"),
    (re.compile(r"^GRAND TOTAL\b"), "TOTAL"),
    (re.compile(r"^TOTAL\b"), "BLOCK_TOTAL"),
]
SUMMARY_KEYS = FAMILY + ["F2_TOTAL", "FAMILY_TOTAL"] + EMPLOYMENT + ["E3_TOTAL", "EMPLOYMENT_TOTAL", "TOTAL"]
SUMMARY_CELLS = re.compile(
    rf"^({INT})(?: ({INT}))?"                       # one or two columns of applicants
    rf"(?: ?([+-]) ?({INT}))?"                      # change (2010 and 2011 reports)
    r"(?: ?\( ?([+-])? ?(\d+(?:\.\d+)?) ?% ?\))?$"  # percentage change
)

# Section headings that announce one country list each.
CATEGORY_HEADINGS = [
    (re.compile(r"^Family FIRST Preference:?$"), "F1"),
    (re.compile(r"^2A:"), "F2A"),
    (re.compile(r"^2B:"), "F2B"),
    (re.compile(r"^Family THIRD Preference:?$"), "F3"),
    (re.compile(r"^Family FOURTH Preference:?$"), "F4"),
    (re.compile(r"^Employment FIRST Preference:?$"), "E1"),
    (re.compile(r"^Employment SECOND Preference:?$"), "E2"),
    (re.compile(r"^Employment THIRD Preference:?$"), "E3"),
    (re.compile(r'^(?:Employment Third "Other Workers?":?$|Other Workers? Components\b)'), "EW"),
    (re.compile(r"^Employment FOURTH Preference:?$"), "E4"),
    (re.compile(r"^Employment FIFTH Preference:?$"), "E5"),
]
# Headings after which no country list may follow until a new heading is seen.
RESET_HEADINGS = re.compile(
    r"^(?:.*\b[Bb]y Region|.*\bBy Preference Category|Family SECOND Preference:?"
    r"|FAMILY-SPONSORED PREFERENCES|EMPLOYMENT-BASED PREFERENCES)$"
)
OVERALL_HEADING = re.compile(
    r"(?i)^(?:(family|employment)(?:-sponsored|-based)? )?(?:preference )?immigrant waiting list by country$"
)
ROW = re.compile(rf"^(?P<name>[A-Za-z][A-Za-z .,'()*/&-]*?) (?P<n>{INT})(?: (?P<pct>\d+(?:\.\d+)?) ?%)?$")


class Unreadable(Exception):
    """The report does not have the layout this reader understands."""


def num(text: str) -> int:
    return int(text.replace(",", ""))


def norm(line: str) -> str:
    """Plain hyphens, quotes and spaces, so one pattern fits every year's typography."""
    for odd, plain in (("\u2013", "-"), ("\u2014", "-"), ("\u2212", "-"), ("\u201c", '"'), ("\u201d", '"'),
                       ("\u2018", "'"), ("\u2019", "'"), ("\u00a0", " ")):
        line = line.replace(odd, plain)
    return re.sub(r"\s+", " ", line).strip()


def tidy_country(name: str) -> str:
    name = re.sub(r"\s*-\s*", "-", name.strip())
    return ALIASES.get(name, name)


def read_lines(path: Path) -> list[tuple[int, str]]:
    """Every non-empty text line of the PDF as (page number, normalised text)."""
    out = []
    with pdfplumber.open(path) as pdf:
        for page_no, page in enumerate(pdf.pages, 1):
            for line in (page.extract_text() or "").splitlines():
                line = norm(line)
                if line:
                    out.append((page_no, line))
    return out


def report_year(lines, name: str) -> int:
    head = " ".join(t for p, t in lines if p == 1)[:400]
    m = TITLE.search(head)
    if not m or (m[1], m[2]) != ("November", "1"):
        raise Unreadable(f"{name}: no 'as of November 1, <year>' in the title")
    return int(m[3])


def parse_summary(lines, name: str, year: int) -> dict:
    """The category table on pages 2-3: this year's column, last year's, and the printed changes."""
    cur: dict[str, int] = {}
    prior: dict[str, int] = {}
    change: dict[str, int] = {}
    pct: dict[str, float] = {}
    block = None
    ncols = None
    last_label = ""
    i = 0
    while i < len(lines) and "TOTAL" not in cur:
        page, t = lines[i]
        i += 1
        if t in ("Family-sponsored Preferences", "Employment-based Preferences"):
            block, ncols = t.split("-")[0].upper(), None
            continue
        if block is None:
            continue
        if t.startswith("Category "):
            years = tuple(int(y) for y in COLUMN_YEAR.findall(t))
            if len(years) not in (0, 2) or (years and years[1] != years[0] + 1):
                raise Unreadable(f"{name} p{page}: cannot tell the columns from {t!r}")
            if years and years[1] not in (year, year + 1):
                raise Unreadable(f"{name} p{page}: columns {years} do not fit a November {year} report")
            ncols = 1 if not years else 2
            continue
        for pattern, key in SUMMARY_LABELS:
            m = pattern.match(t)
            if m:
                break
        else:
            continue
        rest = t[m.end():].strip()
        if not rest:
            # A label with nothing after it: either the figures dropped to the
            # next line, or it is the wrapped tail of "EMPLOYMENT FOURTH TOTAL".
            if i < len(lines) and re.match(INT, lines[i][1]):
                rest = lines[i][1]
                i += 1
            elif key == "BLOCK_TOTAL" and last_label == "EMPLOYMENT FOURTH":
                continue
            else:
                raise Unreadable(f"{name} p{page}: no figures after {t!r}")
        last_label = m[0]
        cells = SUMMARY_CELLS.match(rest)
        if ncols is None or not cells or (cells[2] is None) != (ncols == 1):
            raise Unreadable(f"{name} p{page}: cannot read summary line {t!r}")
        if key == "BLOCK_TOTAL":
            key = f"{block}_TOTAL"
        if key in cur:
            raise Unreadable(f"{name} p{page}: summary line {key} appears twice")
        if ncols == 1:
            cur[key] = num(cells[1])
        else:
            prior[key], cur[key] = num(cells[1]), num(cells[2])
        if cells[4]:
            change[key] = num(cells[4]) * (-1 if cells[3] == "-" else 1)
        if cells[6]:
            pct[key] = float(cells[6]) * (-1 if cells[5] == "-" else 1)
    missing = [k for k in SUMMARY_KEYS if k not in cur]
    if missing:
        raise Unreadable(f"{name}: summary table lines not found: {missing}")
    return {"cur": cur, "prior": prior, "change": change, "pct": pct}


def parse_chart_rows(lines) -> dict[int, dict[str, int]]:
    """The data rows printed under the bar charts (2015 on): {year: {category: n}}."""
    out: dict[int, dict[str, int]] = {}
    for i, (_, t) in enumerate(lines):
        cats = t.split()
        if cats not in (FAMILY, EMPLOYMENT):
            continue
        for _, row in lines[i + 1:i + 3]:
            m = re.fullmatch(rf"((?:19|20)\d{{2}})((?: {INT}){{{len(cats)}}})", row)
            if m:
                out.setdefault(int(m[1]), {}).update(zip(cats, map(num, m[2].split())))
    return out


def overall_heading(lines, i: int):
    """If line i ends a '... Immigrant Waiting List By Country' heading, say which list it announces."""
    page, t = lines[i]
    if not t.lower().endswith("by country"):
        return None
    title, found = t, None
    for back in range(0, 3):
        if back:
            if i - back < 0 or lines[i - back][0] != page:
                break
            title = lines[i - back][1] + " " + title
        m = OVERALL_HEADING.match(title)
        if m:
            found = {"family": "top_countries_family", "employment": "top_countries_employment",
                     None: "top_countries_all"}[m[1].lower() if m[1] else None]
    return found


def read_rows(lines, i: int, where: str):
    """Rows of one country list, from the line after its 'Country ...' header to its total line."""
    rows = []
    while i < len(lines):
        page, t = lines[i]
        i += 1
        m = ROW.match(t)
        if not m:
            raise Unreadable(f"{where} p{page}: line inside a country list is not a row: {t!r}")
        share = float(m["pct"]) if m["pct"] else None
        if re.fullmatch(r"(?i)(?:worldwide )?total", m["name"]):
            rows.append(("Worldwide", num(m["n"]), share))
            return rows, i
        rows.append((tidy_country(m["name"]), num(m["n"]), share))
    raise Unreadable(f"{where}: country list has no total line")


def parse_tables(lines, name: str) -> dict:
    """Every country list, keyed (table, category), identified by the heading above it."""
    tables: dict[tuple[str, str], list] = {}
    context = None
    i = 0
    while i < len(lines):
        page, t = lines[i]
        overall = overall_heading(lines, i)
        if overall:
            context = (overall, OVERALL[overall])
        elif RESET_HEADINGS.match(t):
            context = None
        else:
            for pattern, cat in CATEGORY_HEADINGS:
                if pattern.match(t):
                    context = ("category_by_country", cat)
        if t == "Country" or t.startswith("Country "):
            if context is None:
                raise Unreadable(f"{name} p{page}: a country list with no heading saying what it is ({t!r})")
            if context in tables:
                raise Unreadable(f"{name} p{page}: a second list for {context}")
            tables[context], i = read_rows(lines, i + 1, f"{name} {context[1]}")
            context = None
            continue
        i += 1
    expected = [("category_by_country", c) for c in FAMILY + EMPLOYMENT] + list(OVERALL.items())
    missing = [k for k in expected if k not in tables]
    if missing:
        raise Unreadable(f"{name}: country lists not found: {missing}")
    return tables


def parse_report(path: Path) -> dict:
    lines = read_lines(path)
    year = report_year(lines, path.name)
    return {
        "file": path.name,
        "year": year,
        "summary": parse_summary(lines, path.name, year),
        "chart": parse_chart_rows(lines),
        "tables": parse_tables(lines, path.name),
    }


# ---------------------------------------------------------------- checks

def check_country_lists(reports) -> list[str]:
    """1. countries + All Others = the printed total, in every list."""
    bad = []
    for r in reports:
        for (table, cat), rows in r["tables"].items():
            names = [c for c, _, _ in rows]
            where = f"{r['year']} {table} {cat}"
            if names.count("All Others") != 1 or names.count("Worldwide") != 1 or names[-1] != "Worldwide":
                bad.append(f"{where}: needs exactly one All Others and one closing total line, got {names[-3:]}")
                continue
            if len(set(names)) != len(names):
                bad.append(f"{where}: a country is listed twice")
            parts = sum(n for c, n, _ in rows if c != "Worldwide")
            total = rows[-1][1]
            if parts != total:
                bad.append(f"{where}: rows sum to {parts:,}, printed total {total:,} (off by {parts - total:+,})")
    return bad


SUMS = [
    ("FAMILY SECOND TOTAL", "F2_TOTAL", ["F2A", "F2B"]),
    ("family TOTAL", "FAMILY_TOTAL", FAMILY),
    ("EMPLOYMENT THIRD TOTAL", "E3_TOTAL", ["E3", "EW"]),
    ("employment TOTAL", "EMPLOYMENT_TOTAL", EMPLOYMENT),
    ("GRAND TOTAL", "TOTAL", ["FAMILY_TOTAL", "EMPLOYMENT_TOTAL"]),
]


def column_sums(values: dict[str, int], tag: str) -> list[str]:
    bad = []
    for label, key, parts in SUMS:
        got = sum(values[part] for part in parts)
        if got != values[key]:
            bad.append(f"{tag}: {' + '.join(parts)} = {got:,}, printed {label} {values[key]:,} "
                       f"(off by {got - values[key]:+,})")
    return bad


def check_summary(reports) -> list[str]:
    """2. category lines sum to the printed totals; each list's total is its summary line."""
    bad = []
    for r in reports:
        bad += column_sums(r["summary"]["cur"], str(r["year"]))
        for (table, cat), rows in r["tables"].items():
            if rows[-1][1] != r["summary"]["cur"][cat]:
                bad.append(f"{r['year']} {table} {cat}: list total {rows[-1][1]:,}, "
                           f"summary table {r['summary']['cur'][cat]:,}")
    return bad


def check_prior_year(reports) -> tuple[list[str], list[str], int]:
    """3. each prior-year column against the previous report's own figures."""
    by_year = {r["year"]: r for r in reports}
    differ, orphan, compared = [], [], 0
    for r in reports:
        prior = r["summary"]["prior"]
        if not prior:
            continue
        before = by_year.get(r["year"] - 1)
        if before is None:
            orphan.append(f"{r['year']} report's prior-year column (November 1, {r['year'] - 1}) has no report "
                          f"to compare with; not written to the CSV: "
                          + ", ".join(f"{k} {prior[k]:,}" for k in CATEGORIES))
            continue
        for key in SUMMARY_KEYS:
            compared += 1
            if prior[key] != before["summary"]["cur"][key]:
                differ.append(f"{key} as of November 1, {r['year'] - 1}: {before['summary']['cur'][key]:,} in the "
                              f"{r['year'] - 1} report, {prior[key]:,} in the {r['year']} report's prior-year column")
    return differ, orphan, compared


def check_printed_arithmetic(reports) -> tuple[list[str], dict[str, int]]:
    """Extra: State's own percentages, changes, chart rows and overall lists against each other."""
    notes = []
    done = {"percentages": 0, "changes": 0, "chart figures": 0, "country cross-sums": 0}
    for r in reports:
        y, s = r["year"], r["summary"]
        if s["prior"]:
            notes += column_sums(s["prior"], f"{y} prior-year column")
        for key, printed in s["change"].items():
            done["changes"] += 1
            if s["cur"][key] - s["prior"][key] != printed:
                notes.append(f"{y} summary {key}: printed change {printed:+,}, "
                             f"columns differ by {s['cur'][key] - s['prior'][key]:+,}")
        for key, printed in s["pct"].items():
            real = 100 * (s["cur"][key] - s["prior"][key]) / s["prior"][key]
            done["percentages"] += 1
            if abs(real - printed) > ROUNDING:
                notes.append(f"{y} summary {key}: printed change {printed:+.1f}%, columns give {real:+.1f}%")
        for chart_year, values in r["chart"].items():
            column = s["cur"] if chart_year == y else s["prior"] if chart_year == y - 1 else None
            for cat, n in values.items():
                done["chart figures"] += 1
                if column is None or column[cat] != n:
                    notes.append(f"{y} chart data row {chart_year} {cat}: {n:,}, summary table "
                                 f"{column[cat] if column else 'has no such year'}")
        lists = {key: {c: n for c, n, _ in rows if c not in ("All Others", "Worldwide")}
                 for key, rows in r["tables"].items()}
        for (table, cat), rows in r["tables"].items():
            total = rows[-1][1]
            for country, n, share in rows:
                if share is None:
                    continue
                done["percentages"] += 1
                if abs(100 * n / total - share) > ROUNDING:
                    notes.append(f"{y} {cat} {country}: printed {share}% of the list, "
                                 f"{n:,} of {total:,} is {100 * n / total:.1f}%")
        fam = lists[("top_countries_family", "FAMILY_TOTAL")]
        emp = lists[("top_countries_employment", "EMPLOYMENT_TOTAL")]
        for country, n in lists[("top_countries_all", "TOTAL")].items():
            # A country's family and employment figures make up its combined figure.
            done["country cross-sums"] += 1
            known = fam.get(country, 0) + emp.get(country, 0)
            if known > n or (country in fam and country in emp and known != n):
                notes.append(f"{y} {country}: family {fam.get(country, 0):,} + employment {emp.get(country, 0):,} "
                             f"does not fit the combined list's {n:,}")
        for overall, group, label in ((fam, FAMILY, "family"), (emp, EMPLOYMENT, "employment")):
            for country, n in overall.items():
                # A country's category figures add up to its overall figure when it
                # is shown in every category's list, and to no more than it otherwise.
                shown = [lists[("category_by_country", cat)][country] for cat in group
                         if country in lists[("category_by_country", cat)]]
                done["country cross-sums"] += 1
                if sum(shown) > n or (len(shown) == len(group) and sum(shown) != n):
                    notes.append(f"{y} {country}: its {len(shown)} listed {label} categories add to "
                                 f"{sum(shown):,}, which does not fit its overall {label} figure {n:,}")
    return notes, done


def build_rows(reports) -> list[dict]:
    rows = []
    for r in reports:
        base = {"report_year": r["year"], "as_of": f"{r['year']}-11-01", "source_file": r["file"]}
        for cat in CATEGORIES:
            rows.append({**base, "table": "category_total", "category": cat, "country": "Worldwide",
                         "applicants": r["summary"]["cur"][cat]})
        for table in TABLE_ORDER[1:]:
            for cat in CATEGORIES:
                for country, n, _ in r["tables"].get((table, cat), []):
                    rows.append({**base, "table": table, "category": cat, "country": country, "applicants": n})
    return rows


def print_matrix(reports) -> None:
    short = {"FAMILY_TOTAL": "FAMILY", "EMPLOYMENT_TOTAL": "EMPLOY"}
    print("year " + "".join(f"{short.get(c, c):>10}" for c in CATEGORIES))
    for r in reports:
        print(f"{r['year']} " + "".join(f"{r['summary']['cur'][c]:>10,}" for c in CATEGORIES))


def section(title: str, problems: list[str], ok: str) -> None:
    print(f"\n{title}")
    for line in problems:
        print(f"  - {line}")
    if not problems:
        print(f"  ok: {ok}")


def main() -> int:
    paths = sorted(RAW.glob("*.pdf"))
    if not paths:
        print(f"no PDFs in {RAW}")
        return 1
    reports, unreadable = [], []
    for path in paths:
        try:
            reports.append(parse_report(path))
        except Unreadable as exc:
            unreadable.append(str(exc))
    reports.sort(key=lambda r: r["year"])
    years = [r["year"] for r in reports]
    print(f"read {len(reports)} of {len(paths)} reports: {', '.join(map(str, years))}")
    if len(set(years)) != len(years):
        unreadable.append(f"two files claim the same report year: {years}")
    section("0. Reports that could not be read", unreadable, "every report was read in full")

    lists = sum(len(r["tables"]) for r in reports)
    bad_lists = check_country_lists(reports)
    section("1. Countries + All Others = printed total", bad_lists, f"all {lists} country lists add up")
    bad_summary = check_summary(reports)
    section("2. Category lines sum to the printed totals; list totals match the summary table", bad_summary,
            "every summary table adds up and every country list's total equals its summary line")
    differ, orphan, compared = check_prior_year(reports)
    section("3. Prior-year column against the previous report", differ + orphan,
            f"all {compared} comparable figures agree")
    if differ or orphan:
        print(f"  ({compared - len(differ)} of {compared} comparable figures agree)")
    notes, done = check_printed_arithmetic(reports)
    section("Also compared: State's own percentages, changes, chart rows and country cross-sums (listed, not fatal)",
            notes, "all consistent")
    print("  (compared: " + ", ".join(f"{n:,} {what}" for what, n in done.items()) + ")")

    print("\n4. Worldwide totals by report year and category (as of November 1)")
    print_matrix(reports)
    gaps = [y for y in range(min(years), max(years) + 1) if y not in years] if years else []
    if gaps:
        print(f"no report held for: {', '.join(map(str, gaps))}")

    if unreadable or bad_lists or bad_summary:
        print(f"\nNOT written: {OUT.relative_to(ROOT)} (fix the failures above)")
        return 1
    rows = build_rows(reports)
    with OUT.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=["report_year", "as_of", "table", "category", "country",
                                                "applicants", "source_file"])
        writer.writeheader()
        writer.writerows(rows)
    print(f"\nwrote {len(rows)} rows to {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
