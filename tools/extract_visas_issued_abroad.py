"""Extract preference visas issued abroad by country and category, FY2000 to FY2024.

Usage:  python tools/extract_visas_issued_abroad.py [--skip-parts]

A one-time extraction, like the other tools/extract_* scripts: not part of the
daily pipeline. It needs pdfplumber, which is not a pipeline dependency.

Table VI of the State Department's Report of the Visa Office is "Preference
Immigrant Visas Issued (by Foreign State of Chargeability)": for one fiscal
year, how many family and employment preference visas consulates abroad issued
to each foreign state. It is the abroad half of Table V, which
tools/extract_visa_numbers.py reads (visas issued abroad PLUS adjustments of
status in the United States); this script is that reader pointed at Table VI,
and imports from it everything that does not depend on the table's columns
(lines from positioned words, names that wrap, parts side by side).

The PDFs are held verbatim under data/raw/state_visas/ and are found through
the newest data/catalog/state_visas_manifest_*.csv: the 25 rows whose title
starts with "Preference Immigrant Visas Issued" (one PDF holding the whole
table for each year) and, for FY2006 on, the "Part 1/2/3/4/5" rows whose path
names Table VI (the same pages as separate PDFs, read only to confirm they
agree with the whole).

Writes data/history/visas_issued_abroad.csv, the same shape as
visa_numbers_used.csv, one row per fiscal year, foreign state and category:

    fiscal_year, chargeability, level, category, visas, source_file

chargeability and level are exactly as in visa_numbers_used.csv (see
extract_visa_numbers.py): names as printed and not harmonised across years,
"China - mainland born" and "China - Taiwan born" written out, level one of
country, region or worldwide, and the "TOTAL" lines under a foreign state with
dependent areas checked but not written.

category, and the printed column each one is:

    F1, F2B, F3, F4   1st, 2B, 3rd, 4th family preference
    F2A               "2A Total": the printed sum of "2A Exempt" and "2A
                      Subject". The two parts are checked and not written.
    FAMILY_TOTAL      "Family Preference Total"
    E1, E2            1st, 2nd employment preference
    E3                the column headed "3rd": WITHOUT Other Workers
    EW                "3rd Other Workers". E3 + EW is checked against the
                      printed "3rd Total", which is not written.
    E4                "4th Total", the printed sum of the sub-class columns
                      below
    BC SD SE SF SG    the fourth preference's sub-classes, each under the visa
    SH SI SJ SK SL    symbol the column is headed with, exactly as printed.
    SN SR SSC         Which year prints which is in SUBCLASSES, with what the
                      report's own key says each symbol means.
    E5                "5th Total": the printed sum of the 5th preference
                      sub-columns (four to FY2021, eight from FY2022). The
                      parts are checked and not written.
    EMPLOYMENT_TOTAL  "Employment Preference Total"
    SCHEDULE_A        FY2006 to FY2010 only: the column headed "Shedule A"
                      (sic), Schedule A workers given the numbers recaptured
                      by the REAL ID Act of 2005; zero in every row from
                      FY2008. Outside the employment preference total and
                      inside the grand total.
    TOTAL             "Grand Total": family plus employment preferences (plus
                      Schedule A in FY2006 to FY2010)

In FY2004 and FY2005 alone, E4, EMPLOYMENT_TOTAL and TOTAL are NOT the printed
columns but the sum of the printed parts: those two editions are marked
preliminary and their total columns leave classes out. See REBUILT_TOTALS.

What the fourth preference holds here. SL, the juvenile court dependent
(special immigrant juvenile), has a column of its own in all 25 years, and in
all 25 years together it holds one visa (FY2015, El Salvador): juveniles get
their green cards by adjusting status, not abroad. E4 in this file is
therefore workers and their families: ministers, religious workers, employees
of the U.S. government abroad and the small classes. The Iraqi and Afghan
special immigrants are outside it. SQ is not a column in any year. SI is a
column in FY2006 alone and is zero in every row of it;
from FY2007 Table II counts SI and SQ under "Special Immigrants", outside the
employment preference total, and this table's 4th Total equals Table II's
fourth preference without them. SM (armed forces) is outside too: a note under
the FY2000 to FY2003 tables counts those few visas apart. From FY2024 most
employees of the U.S. government abroad are outside as well: the National
Defense Authorization Act for FY2024 gave them numbers of their own, Table II
counts 2,838 such visas under "Special Immigrants", and SE falls to 45.

How it reads. As extract_visa_numbers.py does: each page is taken as
positioned words, the heading row ("Foreign State ...") must be one of the
headings in LAYOUTS or the run stops, numbers are assigned to columns by where
they sit, and what does not fit is never guessed at. What Table VI needs that
Table V did not, each case listed in the output:
  - the page is read from the heading row down, because FY2023 and FY2024
    print two lines of the title on top of each other;
  - the rules FY2000-FY2003 draw into the heading row with underscores are
    dropped from it;
  - FY2002 prints a page number under each page: a lone number on the page's
    last line, well below the last row, one more on each page; dropped;
  - FY2008 Part II prints seven "TOTAL" lines without the word (UNLABELLED_TOTALS);
  - a lone 0 beside the second line of "South Georgia and the South Sandwich
    Islands" in FY2015, FY2022 and FY2023 is dropped (WRAPPED_BESIDE_A_ZERO);
  - FY2022 prints one name above its numbers (NUMBERS_UNDER_NAME);
  - one part PDF prints a cell under its row (CELL_UNDER_ITS_ROW).
Footnote markers, cells in MISPRINTS (none), blank cells read as zero and lone
zeros are handled and listed as for Table V.

Checks, all printed. A failure of 1 to 4 not listed in PRINTED_AS_IS exits
non-zero and writes nothing.
  1. country rows sum to each region's total and to the worldwide total, and
     region totals sum to the worldwide total, for every column of every year;
  2. in every row of every year, the family categories sum to the family
     total, the fourth preference's sub-classes to the 4th total, the
     employment categories to the employment total, the two totals (and
     Schedule A) to the grand total, and each set of sub-columns to its
     parent; each "TOTAL" line equals the foreign state and dependent areas
     above it. For FY2004 and FY2005 the check is instead that every line's
     printed totals are exactly what REBUILT_TOTALS says they are;
  3. all 25 fiscal years are present, once each, and each prints the
     sub-classes SUBCLASSES says it does;
  4. the same rows in the same order come out of every part of a year, and
     the separate "Part" PDFs (FY2006 on) give the same numbers as the
     whole-table PDF (--skip-parts leaves the second half out);
  5. against visa_numbers_used.csv (Table V): no cell of this file should be
     larger than the same cell there, since visas issued abroad are part of
     visas issued plus adjustments. The cells that are larger are listed;
     they do not stop the run, because both tables are kept as printed. The
     four foreign states the site treats separately must be named as in
     Table V in every year, and that does stop the run.
Where State's printed table does not add up, the printed values are kept and
the case is listed in PRINTED_AS_IS: FY2008 prints Fiji's employment total as 0
and its grand total without its 6 employment visas, while the region and
worldwide lines count them.

The output ends with the worldwide totals year by category, the fourth
preference's sub-classes year by year and what each symbol means, for a person
to look over. One check was made by hand and is not in this script: the
worldwide line of every category and sub-class equals the class lines of
Table II ("Classes of Immigrants Issued Visas at Foreign Service Posts") in the
same year's report, in all 25 years, except that the FY2004 report's own
Table II has no broadcasters where this table has 32 (the FY2006 report's
Table II has the 32).
"""
import csv, re, sys, pathlib, collections, statistics

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))      # the other tool, also under `python -I`
import extract_visa_numbers as tv          # noqa: E402  lines from words, wrapped names, parts side by side

ROOT, RAW, CATALOG = tv.ROOT, tv.RAW, tv.CATALOG
OUT = ROOT / "data" / "history" / "visas_issued_abroad.csv"
TABLE_V_CSV = tv.OUT

TITLE = "Preference Immigrant Visas Issued"
TABLE_VI_PATH = re.compile(r"table[_ ]?vi(?!i)", re.I)     # Table VI, never VII or VIII
FIRST_YEAR, LAST_YEAR = 2000, 2024

# The fourth employment preference's sub-classes: symbol as the column is
# headed -> (what the report's own key calls it, the years that print the column).
# The key is the report's appendix "Immigrant and Nonimmigrant Visa Symbols"
# (FY2000 app. D, FY2001 app. E, FY2002 and FY2003 app. F; the note under the
# FY2000-FY2005 tables points to it), the class lines of Table II in every
# year, and State's "Immigrant Visa Symbols" list of 2024 for SS. main() stops
# if a year prints a different set from the one written here.
SUBCLASSES = {
    "BC": ("Certain international broadcasters (BC-1), spouse and children", (2001, 2024)),
    "SD": ("Minister of religion (SD-1), spouse and children", (2000, 2024)),
    "SE": ("Certain employees or former employees of the U.S. Government abroad (SE-1), spouse and children",
           (2000, 2024)),
    "SF": ("Certain former employees of the Panama Canal Company or Canal Zone Government (SF-1), spouse or child",
           (2000, 2024)),
    "SG": ("Certain former employees of the U.S. Government in the Panama Canal Zone (SG-1), spouse or child",
           (2000, 2024)),
    "SH": ("Certain former employees of the Panama Canal Company or Canal Zone Government on April 1, 1979 "
           "(SH-1), spouse or child", (2000, 2024)),
    "SI": ("Iraqi and Afghan translators (SI-1), spouse and children: a fourth preference column in FY2006 "
           "only, all zero; from FY2007 Table II lists the class under Special Immigrants, outside the preferences",
           (2006, 2006)),
    "SJ": ("Spouse or child (SJ-2) of certain foreign medical graduates (SJ-1); the report's key lists SJ-2 alone",
           (2000, 2024)),
    "SK": ("Certain retired international organization employees (SK-1), spouse, unmarried sons or daughters, "
           "surviving spouses", (2000, 2024)),
    "SL": ("Certain juvenile court dependents (SL-1): special immigrant juveniles", (2000, 2024)),
    "SN": ("Certain retired NATO-6 civilian employees (SN-1), spouse, unmarried sons or daughters, surviving "
           "spouses", (2001, 2024)),
    "SR": ("Certain religious workers (SR-1), spouse and children: the sub-group with its own numerical limit",
           (2000, 2024)),
    "SSC": ("Printed 'SSC': class SS-1, surviving spouse or child of an employee of the U.S. Government abroad",
            (2022, 2024)),
}

FAMILY = ["F1", "F2A_EXEMPT", "F2A_SUBJECT", "F2A", "F2B", "F3", "F4", "FAMILY_TOTAL"]
E123 = ["E1", "E2", "E3", "EW", "E3_TOTAL"]
E5_4 = ["E5_1", "E5_2", "E5_3", "E5_4"]
E5_8 = E5_4 + ["E5_5", "E5_6", "E5_7", "E5_8"]
TOTALS = ["E5", "EMPLOYMENT_TOTAL", "TOTAL"]
# The heading row, after "Foreign State", as pdfplumber reads it once the
# underscores are dropped. A sub-class column is named by the symbol printed.
LAYOUTS = {
    # FY2000-FY2003, two parts on landscape pages
    "1st Exempt Subject Total 2B 3rd 4th Total 1st 2nd 3rd Workers Total SD SE": FAMILY + E123 + ["SD", "SE"],
    "1st Exempt Subject Total 2B 3rd 4th Total 1st 2nd 3rd Workers Total BC SD SE":
        FAMILY + E123 + ["BC", "SD", "SE"],
    "SF SG SH SJ SK SL SR Total Creation Employment Program Areas Total Total Total":
        ["SF", "SG", "SH", "SJ", "SK", "SL", "SR", "E4"] + E5_4 + TOTALS,
    "SF SG SH SJ SK SL SN SR Total Creation Employment Program Areas Total Total Total":
        ["SF", "SG", "SH", "SJ", "SK", "SL", "SN", "SR", "E4"] + E5_4 + TOTALS,
    # FY2004 on, four parts; Part I
    "1st 2A Exempt 2A Subject 2A Total 2B 3rd 4th Total": FAMILY,
    "1st 2A Exempt 2A Subject 2A Total 2B 3rd 4th Family Preference Total": FAMILY,
    # FY2004 and FY2005: the fourth preference is split between Parts II and III
    "1st 2nd 3rd Workers 3rd Total BC SD SE": E123 + ["BC", "SD", "SE"],
    "SF SG SH SJ SK SL SN SR 4th Total": ["SF", "SG", "SH", "SJ", "SK", "SL", "SN", "SR", "E4"],
    "Creation Employment Pilot Program Areas 5th Total Total Total": E5_4 + TOTALS,
    # FY2006 on: Part II first to third, Part III the fourth, Part IV the fifth and totals
    "1st 2nd 3rd Other Workers 3rd Total": E123,
    "BC SD SE SF SG SH SI SJ SK SL SN SR 4th Total":
        ["BC", "SD", "SE", "SF", "SG", "SH", "SI", "SJ", "SK", "SL", "SN", "SR", "E4"],
    "BC SD SE SF SG SH SJ SK SL SN SR 4th Total":
        ["BC", "SD", "SE", "SF", "SG", "SH", "SJ", "SK", "SL", "SN", "SR", "E4"],
    "BC SD SE SF SG SH SJ SK SL SN SR SSC 4th Total":
        ["BC", "SD", "SE", "SF", "SG", "SH", "SJ", "SK", "SL", "SN", "SR", "SSC", "E4"],
    "Creation Employment Program Areas Total Total Shedule A Total":
        E5_4 + ["E5", "EMPLOYMENT_TOTAL", "SCHEDULE_A", "TOTAL"],
    "Creation Employment Program Areas Total Total Total": E5_4 + TOTALS,
    "Creation Employment Areas Program Total Total Total": E5_4 + TOTALS,
    # FY2022 on: Part IV is the fifth preference and the employment total, Part V the grand total
    "(C5) ment (T5) Areas (I5) (R5) 103) (Rural) ment) structure) Total Total": E5_8 + ["E5", "EMPLOYMENT_TOTAL"],
    "(C5) ment (T5) Areas (I5) (R5) 103) (Rural) ment) structure) 5th Total Total":
        E5_8 + ["E5", "EMPLOYMENT_TOTAL"],
    "Family and Employment Preferences Grand Total": ["TOTAL"],
}

# Written categories, in order. Everything else read is a sub-column or a
# repeated total, used only for the checks.
CATEGORIES = (["F1", "F2A", "F2B", "F3", "F4", "FAMILY_TOTAL", "E1", "E2", "E3", "EW", "E4"] + list(SUBCLASSES)
              + ["E5", "EMPLOYMENT_TOTAL", "SCHEDULE_A", "TOTAL"])
# parent -> the columns that must sum to it (those a year lacks are left out)
SUMS = [
    ("F2A", ["F2A_EXEMPT", "F2A_SUBJECT"]),
    ("FAMILY_TOTAL", ["F1", "F2A", "F2B", "F3", "F4"]),
    ("E3_TOTAL", ["E3", "EW"]),
    ("E4", list(SUBCLASSES)),
    ("E5", E5_8),
    ("EMPLOYMENT_TOTAL", ["E1", "E2", "E3", "EW", "E4", "E5"]),
    ("TOTAL", ["FAMILY_TOTAL", "EMPLOYMENT_TOTAL", "SCHEDULE_A"]),
]
# Categories both tables print, for check 5.
SHARED_WITH_TABLE_V = ["F1", "F2A", "F2B", "F3", "F4", "FAMILY_TOTAL", "E1", "E2", "E3", "EW", "E4", "E5",
                       "EMPLOYMENT_TOTAL", "SCHEDULE_A", "TOTAL"]
# The four foreign states the site treats separately, as Table V names them.
LISTED = ["China - mainland born", "India", "Mexico", "Philippines"]

# Cases where State's printed table does not add up. The printed values are
# kept; each entry is (fiscal_year, check, where, column) -> what the PDF shows.
# Nothing may be added here without looking at the page.
PRINTED_AS_IS = {
    # FY2008 Part IV, Oceania. Fiji's line prints an employment preference total
    # of 0 and a grand total of 248, which is its family total alone; Parts II
    # and III give Fiji 4 third preference and 2 fourth preference (SE) visas.
    # The region and worldwide lines do count those 6 (53 and 13,472; 485 and
    # 183,368), so the country rows fall 6 short of them. The TOTAL lines under
    # Australia and New Zealand on the same page are wrong in the same two
    # columns (0 and 40 under Australia's 33 and 73; 4 and 38 under New
    # Zealand's 13 and 47); TOTAL lines are not written. The Part 4 PDF prints
    # the same figures.
    (2008, "row", "Fiji (country)", "EMPLOYMENT_TOTAL"):
        "Fiji prints 0; its 3rd (4) and 4th (2) preference visas in Parts II and III add to 6",
    (2008, "countries->region", "Oceania", "EMPLOYMENT_TOTAL"):
        "Region Total For Oceania prints 53, which counts the 6 that Fiji's own line leaves out",
    (2008, "countries->worldwide", "Worldwide", "EMPLOYMENT_TOTAL"): "Grand Totals prints 13,472; the same 6",
    (2008, "countries->region", "Oceania", "TOTAL"):
        "Region Total For Oceania prints 485; Fiji's grand total prints 248, its family total alone",
    (2008, "countries->worldwide", "Worldwide", "TOTAL"): "Grand Totals prints 183,368; the same 6",
    (2008, "row", "TOTAL line after Cocos (Keeling) Islands", "EMPLOYMENT_TOTAL"):
        "the TOTAL line under Australia prints 0 where Australia prints 33",
    (2008, "group", "TOTAL line after Cocos (Keeling) Islands", "EMPLOYMENT_TOTAL"): "the same line",
    (2008, "group", "TOTAL line after Cocos (Keeling) Islands", "TOTAL"):
        "the same line prints 40 where Australia prints 73",
    (2008, "row", "TOTAL line after Niue", "EMPLOYMENT_TOTAL"):
        "the TOTAL line under New Zealand prints 4 where New Zealand prints 13",
    (2008, "group", "TOTAL line after Niue", "EMPLOYMENT_TOTAL"): "the same line",
    (2008, "group", "TOTAL line after Niue", "TOTAL"): "the same line prints 38 where New Zealand prints 47",
}

# Cells that are printed as something other than a whole number:
# (fiscal_year, name, column, text as printed) -> value read. Each must be
# borne out by the sums of its row and column (checks 1 and 2 still run on it).
MISPRINTS = {
}

# A "TOTAL" line printed without the word: (fiscal_year, the row above it).
# Read as TOTAL; check 2 then requires it to equal the foreign state and
# dependent areas above it, and the other parts print the word in that place.
UNLABELLED_TOTALS = {
    # FY2008 Part II prints the word under one foreign state only (Portugal and
    # Macau); under the seven others the line is numbers alone, as in
    # Denmark 5 6 0 0 0 / Greenland 0 0 0 0 0 / 5 6 0 0 0.
    (2008, "Greenland"), (2008, "Wallis and Futuna"), (2008, "Turks and Caicos Islands"),
    (2008, "Netherlands Antilles"), (2008, "Western Sahara"), (2008, "Cocos (Keeling) Islands"), (2008, "Niue"),
}

# A name that wraps, with a lone 0 printed in one column beside its second
# line: (first line, second line). The 0 is dropped and the two lines joined;
# the other parts of the year print the same name with no such 0.
WRAPPED_BESIDE_A_ZERO = {
    ("South Georgia and the", "South Sandwich Islands"),
}

# A name whose numbers are printed under it rather than beside its first
# line: (fiscal_year, name). FY2022 prints "French Southern and Antarctic
# Lands" on one line and its numbers alone on the next (Part IV: "French
# Southern and Antarctic", then "Lands" beside the numbers). Without this the
# name would be taken for the end of the row above, as every other wrapped
# name after FY2003 is.
NUMBERS_UNDER_NAME = {
    (2022, "French Southern and Antarctic Lands"),
}

# A cell printed alone on the line under its row: (file, row) -> column. The
# whole-table PDF prints the same cell in line, and check 4 compares the two.
CELL_UNDER_ITS_ROW = {
    ("FY2023_AR_TableVI_Part3.pdf", "Region Total For North America"): "E4",
}

# A foreign state the two tables spell differently in the same year: as
# Table VI prints it -> as Table V prints it. Used by check 5 only, when the
# name itself is not in Table V that year; the file keeps what is printed.
SPELLED_IN_TABLE_V = {
    "St. Pierre & Miquelon": "St. Pierre and Miquelon",
    "Hong Kong S.A.R.": "Hong Kong S.A.R",
    "Cocos (Keeling) Islands": "Cocos Islands",
    "Modova": "Moldova",                    # sic, FY2007 to FY2009
}

# FY2004 and FY2005 are headed "Preliminary data - subject to change" and their
# three total columns are not the sum of the columns beside them. In every row
# of both years (check 2 requires it):
#   printed "4th Total"                 = the sub-classes without BC and SR
#   printed "Employment Preference Total" = 1st + 2nd + 3rd Total + that 4th
#                                         Total + SR, plus the visas in SM_ROWS
#   printed "Grand Total"               = family total + that employment total
#                                         + 5th Total
# so the fourth preference lacks broadcasters and religious workers, and the
# employment total lacks broadcasters and the whole fifth preference. For these
# two years E4, EMPLOYMENT_TOTAL and TOTAL are therefore written as the sum of
# the printed parts, as every other year prints them. The sums are the final
# figures: Table II of the FY2006 report gives the same employment preference
# total for each year (LATER_TABLE_II), and its class lines the same sub-classes.
REBUILT_TOTALS = (2004, 2005)
# Visas the printed employment total of those years holds beyond the columns
# of the table. They equal the SM visas (armed forces special immigrants,
# outside the preferences) that Table II counts in FY2004 (7) and FY2005 (4),
# and Japan and the Philippines are the two foreign states the notes under the
# FY2000-FY2003 tables give for SM visas; the FY2004 and FY2005 tables do not
# say what these are. They are not written.
SM_ROWS = {(2004, "Japan"): 3, (2004, "Philippines"): 4, (2005, "Philippines"): 4}
# "Employment-Based Preference Total" for the year in Table II of the FY2006
# report (FY06AnnualReportTableII.pdf), which the rebuilt worldwide total must equal.
LATER_TABLE_II = {2004: 28_656, 2005: 21_290}

# Part PDFs that are an earlier edition of the table than the whole-table PDF.
# Their differences are counted and shown, and do not stop the run.
EARLIER_EDITIONS = {
}

ReadError, NUMBER, text_of = tv.ReadError, tv.NUMBER, tv.text_of


def heading_of(line):
    """The heading row's text after "Foreign State", without the rules
    FY2000-FY2003 draw into it ("1st _ Exempt _ Subject", "SE__")."""
    words = [re.sub(r"[_⏐|]", "", w["text"]) for w in line]
    text = tv.tidy(" ".join(w for w in words if w))
    return text[len("Foreign State"):].strip()


def read_page(page, where, notes):
    """One page -> (fiscal years named on it, heading, [(name, values or None)]).
    heading is None if the page holds no table. values is None for a line
    with no numbers."""
    words = page.extract_words(x_tolerance=3, y_tolerance=3)
    years = {int(y) for y in re.findall(r"\bFiscal Year (\d{4})", " ".join(w["text"] for w in words))}
    tops = [a["top"] for a in words if a["text"] == "Foreign"
            and any(b["text"] == "State" and abs(b["top"] - a["top"]) < 2 and 0 <= b["x0"] - a["x1"] < 12
                    for b in words)]
    if not tops:
        rows = collections.Counter(round(w["top"]) for w in words if NUMBER.match(w["text"]))
        if sum(1 for n in rows.values() if n >= 7) > 3:
            raise ReadError(f"{where}: rows of numbers but no 'Foreign State' heading row")
        return years, None, []
    # From the heading row down: the title lines above it are not needed, and
    # FY2023-FY2024 Part IV prints two of them on top of each other.
    top = min(tops) - 3
    lines = tv.page_lines(page.filter(lambda obj: obj.get("top", top) >= top))
    if not lines or not text_of(lines[0]).startswith("Foreign State"):
        raise ReadError(f"{where}: the heading row is not the first line read: {text_of(lines[0]) if lines else ''!r}")
    heading = heading_of(lines[0])
    if heading not in LAYOUTS:
        raise ReadError(f"{where}: unknown column heading {heading!r}")
    columns = LAYOUTS[heading]
    n = len(columns)
    body = lines[1:]
    year = min(years) if len(years) == 1 else None

    # Where the columns are: from this page's rows that end in exactly n numbers.
    full = []
    for line in body:
        nums = [w for w in line if NUMBER.match(w["text"])]
        if len(nums) == n and len(line) > n and all(NUMBER.match(w["text"]) for w in line[-n:]):
            full.append(line[-n:])
    if not full:
        raise ReadError(f"{where}: no complete row; cannot place the columns")
    best = None
    for edge in ("x1", "mid_x", "x0"):
        def pos(w, edge=edge):
            return (w["x0"] + w["x1"]) / 2 if edge == "mid_x" else w[edge]
        cols = [[pos(row[j]) for row in full] for j in range(n)]
        spread = max(max(c) - min(c) for c in cols)
        if best is None or spread < best[0]:
            best = (spread, [statistics.median(c) for c in cols], pos)
    spread, anchors, pos = best
    gaps = [b - a for a, b in zip(anchors, anchors[1:])]
    if gaps and min(gaps) <= 0:
        raise ReadError(f"{where}: columns out of order")
    tolerance = max(3.0, spread) + 1.5
    if gaps and tolerance * 2 >= min(gaps):
        raise ReadError(f"{where}: columns too close to tell apart (spread {spread:.1f}, gap {min(gaps):.1f})")
    notes["columns"].append((spread, min(gaps) if gaps else 999.0, where))

    mids = [line[0]["mid"] for line in body]
    spacing = statistics.median(b - a for a, b in zip(mids, mids[1:])) if len(mids) > 1 else 0

    out, missing_above = [], []
    for k, line in enumerate(body):
        text = text_of(line)
        if re.match(r"^(_+\s*)+$|^(Note:|NOTE:|\(NOTE:)", text):
            break
        if (len(line) == 1 and NUMBER.match(text) and k == len(body) - 1 and out
                and mids[k] - mids[k - 1] > 2.5 * spacing):
            notes["page_numbers"].append((where, int(text)))       # alone, well below the last row
            break
        cells, name_words = {}, []
        for w in line:
            if NUMBER.match(w["text"]):
                j = min(range(n), key=lambda j: abs(pos(w) - anchors[j]))
                if abs(pos(w) - anchors[j]) <= tolerance:
                    if j in cells:
                        raise ReadError(f"{where}: two numbers in column {columns[j]}: {text!r}")
                    cells[j] = int(w["text"].replace(",", ""))
                    continue
                if w["x1"] < anchors[0] - tolerance and name_words and (cells == {}):
                    notes["footnote_markers"].append(f"{where}: {text_of(name_words)} [{w['text']}]")
                    continue
                raise ReadError(f"{where}: number {w['text']} is not under any column: {text!r}")
            if re.search(r"\d", w["text"]):
                j = min(range(n), key=lambda j: abs(pos(w) - anchors[j]))
                key = (year, text_of(name_words), columns[j], w["text"])
                if key in MISPRINTS and abs(pos(w) - anchors[j]) <= tolerance and j not in cells:
                    cells[j] = MISPRINTS[key]
                    notes["misprints"].append(f"{where}: {key[1]} {key[2]} printed {key[3]!r}, read as {cells[j]}")
                    continue
            if cells:
                raise ReadError(f"{where}: text after the numbers: {text!r}")
            name_words.append(w)
        name = text_of(name_words)
        if re.search(r"\d", name):
            raise ReadError(f"{where}: digits left in a name: {text!r}")
        above = out[-1][0] if out else None
        if out and out[-1][1] is None and len(cells) == n and (year, tv.tidy(f"{above} {name}")) in NUMBERS_UNDER_NAME:
            out[-1] = (tv.tidy(f"{above} {name}"), [cells[j] for j in range(n)])
            notes["numbers_under_name"].append(f"{where}: {out[-1][0]}")
            continue
        if not name:
            under = CELL_UNDER_ITS_ROW.get((where.rsplit(" p", 1)[0], above))
            if under and out[-1][1] is not None and sorted(cells) == missing_above == [columns.index(under)]:
                out[-1][1][missing_above[0]] = cells[missing_above[0]]
                notes["blank_cells"].pop()                          # not blank after all
                notes["cells_under_row"].append(f"{where}: {above}: {under} {text}")
                missing_above = []
                continue
            if any(cells.values()):
                if (year, above) not in UNLABELLED_TOTALS or len(cells) < n:
                    raise ReadError(f"{where}: numbers with no name: {text!r}")
                name = "TOTAL"
                notes["unlabelled_totals"].append(f"{where}: under {above}: {text}")
            else:
                notes["stray_zeros"].append(f"{where}: {', '.join(columns[j] for j in sorted(cells))}")
                continue
        if (above, name) in WRAPPED_BESIDE_A_ZERO and cells and len(cells) < n and not any(cells.values()):
            notes["stray_zeros"].append(f"{where}: beside '{name}', the second line of '{above} {name}': "
                                        f"{', '.join(columns[j] for j in sorted(cells))}")
            cells = {}
        values = None
        if cells:
            missing_above = [j for j in range(n) if j not in cells]
            if missing_above:
                notes["blank_cells"].append(f"{where}: {name}: {', '.join(columns[j] for j in missing_above)}")
            values = [cells.get(j, 0) for j in range(n)]
        out.append((name, values))
        if name.lower().startswith("grand total"):
            break
    return years, heading, out


def read_pdf(path, label):
    """One PDF -> (fiscal years, [Part], notes)."""
    import pdfplumber
    notes = collections.defaultdict(list)
    years, pages = set(), []
    with pdfplumber.open(path) as pdf:
        for k, page in enumerate(pdf.pages):
            where = f"{label} p{k + 1}"
            try:
                page_years, heading, lines = read_page(page, where, notes)
            except ReadError as e:
                raise ReadError(str(e) if str(e).startswith(where) else f"{where}: {e}")
            years |= page_years
            if heading is None:
                notes["pages_without_table"].append(where)
                continue
            pages.append((k, where, heading, lines))
    # Page numbers: one more on each page, or they are not page numbers.
    numbered = {where: n for where, n in notes["page_numbers"]}
    offsets = {numbered[where] - k for k, where, _, _ in pages if where in numbered}
    if len(offsets) > 1:
        raise ReadError(f"{label}: lone numbers under the table that do not run on from page to page: {numbered}")
    notes["page_numbers"] = ([f"{label}: {len(numbered)} pages, numbered {min(numbered.values())} to "
                              f"{max(numbered.values())}"] if numbered else [])
    wrap = tv.wrap_mode([lines for _, _, _, lines in pages])
    parts = {}
    for _, where, heading, lines in pages:
        columns = tuple(LAYOUTS[heading])
        if columns not in parts:
            parts[columns] = tv.Part(list(columns))
        parts[columns].add_page(lines, where, wrap)
    for part in parts.values():
        part.finish(label)
    return years, list(parts.values()), notes


def find_files():
    manifests = sorted(CATALOG.glob("state_visas_manifest_*.csv"))
    if not manifests:
        sys.exit(f"No state_visas_manifest_*.csv in {CATALOG}")
    whole, pieces = [], []
    with open(manifests[-1], encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            path = r["local_path"] or ""
            if not TABLE_VI_PATH.search(path.rsplit("/", 1)[-1]):
                if (r["title"] or "").startswith(TITLE):
                    sys.exit(f"Titled as Table VI but the file name is not: {path}")
                continue
            if r["status"] != "ok" or not (RAW / path).is_file():
                sys.exit(f"Listed in the manifest but not on disk: {path}")
            if r["title"].startswith(TITLE):
                whole.append(path)
            elif r["title"].startswith("Part "):
                pieces.append(path)
            else:
                sys.exit(f"Unexpected Table VI row in the manifest: {r['title']!r} {path}")
    return manifests[-1], list(dict.fromkeys(whole)), list(dict.fromkeys(pieces))


def rebuild_totals(year, rows):
    """A year in REBUILT_TOTALS: prove that its three printed total columns
    are what the note there says, in every row, then put the sums of the
    printed parts in their place. -> (problems, lines to print)."""
    problems, changed = [], collections.Counter()
    subs = [c for c in SUBCLASSES if c in rows[0]["values"]]
    world = next(r["values"] for r in rows if r["level"] == "worldwide")
    before = {c: world[c] for c in ("E4", "EMPLOYMENT_TOTAL", "TOTAL")}
    for row in rows:
        v, label = row["values"], f"FY{year} {row['name']} ({row['level']})"
        fourth = sum(v[c] for c in subs)
        if v["E4"] != fourth - v["BC"] - v["SR"]:
            problems.append(f"{label}: printed 4th Total {v['E4']:,} is not the sub-classes without BC and SR "
                            f"({fourth - v['BC'] - v['SR']:,})")
        beyond = v["EMPLOYMENT_TOTAL"] - (v["E1"] + v["E2"] + v["E3_TOTAL"] + v["E4"] + v["SR"])
        expected = sum(n for (y, name), n in SM_ROWS.items() if y == year and (
            row["level"] == "worldwide" or row["level"] == "country" and name == row["name"]
            or row["level"] == "region" and any(r["name"] == name and r["region"] == row["name"]
                                                 and r["level"] == "country" for r in rows)))
        if beyond != expected:
            problems.append(f"{label}: printed employment total holds {beyond:,} beyond 1st + 2nd + 3rd + printed "
                            f"4th + SR; SM_ROWS says {expected:,}")
        if v["TOTAL"] != v["FAMILY_TOTAL"] + v["EMPLOYMENT_TOTAL"] + v["E5"]:
            problems.append(f"{label}: printed grand total {v['TOTAL']:,} is not family + printed employment "
                            f"total + 5th")
        new = {"E4": fourth, "EMPLOYMENT_TOTAL": v["E1"] + v["E2"] + v["E3"] + v["EW"] + fourth + v["E5"]}
        new["TOTAL"] = v["FAMILY_TOTAL"] + new["EMPLOYMENT_TOTAL"]
        for c, x in new.items():
            changed[c] += x != v[c]
            v[c] = x
    if world["EMPLOYMENT_TOTAL"] != LATER_TABLE_II[year]:
        problems.append(f"FY{year}: rebuilt worldwide employment total {world['EMPLOYMENT_TOTAL']:,}; the later "
                        f"Table II says {LATER_TABLE_II[year]:,}")
    lines = [f"FY{year}: 4th Total printed {before['E4']:,}, written {world['E4']:,} ({changed['E4']} of "
             f"{len(rows)} lines change); employment total printed {before['EMPLOYMENT_TOTAL']:,}, written "
             f"{world['EMPLOYMENT_TOTAL']:,} ({changed['EMPLOYMENT_TOTAL']} lines), as in Table II of the FY2006 "
             f"report; grand total printed {before['TOTAL']:,}, written {world['TOTAL']:,} "
             f"({changed['TOTAL']} lines)"]
    return problems, lines


def check_rows(year, rows):
    """Checks 1 and 2 for one year -> list of (check, where, column, gap, detail)."""
    bad = []
    columns = list(rows[0]["values"])
    previous = None
    for row in rows:
        row["label"] = (f"TOTAL line after {previous}" if row["level"] == "group_total"
                        else f"{row['name']} ({row['level']})")
        previous = row["name"]
    # 2. sums across each row
    for row in rows:
        v = row["values"]
        for parent, kids in SUMS:
            kids = [k for k in kids if k in v]
            if parent in v and kids and sum(v[k] for k in kids) != v[parent]:
                gap = sum(v[k] for k in kids) - v[parent]
                bad.append(("row", row["label"], parent, gap,
                            f"{' + '.join(kids)} = {sum(v[k] for k in kids):,}, printed {v[parent]:,}"))
    # 2. each TOTAL line against the foreign state and dependent areas above it:
    # the two or more rows directly above it that it matches best
    run = []
    for row in rows:
        if row["level"] == "country":
            run.append(row)
            continue
        if row["level"] == "group_total":
            best = None
            for k in range(2, len(run) + 1):
                sums = {c: sum(r["values"][c] for r in run[-k:]) for c in columns}
                wrong = [c for c in columns if sums[c] != row["values"][c]]
                if best is None or len(wrong) < len(best[0]):
                    best = (wrong, sums, k)
            if best is None:
                bad.append(("group", row["label"], "*", None, "fewer than two rows above it"))
            else:
                wrong, sums, k = best
                row["group"] = [r["name"] for r in run[-k:]]
                for c in wrong:
                    bad.append(("group", row["label"], c, sums[c] - row["values"][c],
                                f"{' + '.join(row['group'])} = {sums[c]:,}, printed {row['values'][c]:,}"))
        run = []
    # 1. country rows to region and worldwide; regions to worldwide
    world = [r for r in rows if r["level"] == "worldwide"]
    if len(world) != 1:
        raise ReadError(f"FY{year}: {len(world)} Grand Totals lines")
    world = world[0]["values"]
    regions = {r["name"]: r["values"] for r in rows if r["level"] == "region"}
    for c in columns:
        for region, v in regions.items():
            s = sum(r["values"][c] for r in rows if r["level"] == "country" and r["region"] == region)
            if s != v[c]:
                bad.append(("countries->region", region, c, s - v[c], f"countries {s:,}, printed {v[c]:,}"))
        s = sum(r["values"][c] for r in rows if r["level"] == "country")
        if s != world[c]:
            bad.append(("countries->worldwide", "Worldwide", c, s - world[c], f"countries {s:,}, printed {world[c]:,}"))
        s = sum(v[c] for v in regions.values())
        if s != world[c]:
            bad.append(("regions->worldwide", "Worldwide", c, s - world[c], f"regions {s:,}, printed {world[c]:,}"))
    return bad


def year_ranges(years):
    """[2004, 2005, 2007] -> 'FY2004-FY2005, FY2007'."""
    out, years = [], sorted(years)
    for y in years:
        if out and y == out[-1][1] + 1:
            out[-1][1] = y
        else:
            out.append([y, y])
    return ", ".join(f"FY{a}" if a == b else f"FY{a}-FY{b}" for a, b in out)


def against_table_v(tables):
    """Check 5 -> (problems, lines about names, [(year, name, level, category, here, there)] where
    here > there, cells compared)."""
    if not TABLE_V_CSV.is_file():
        return [f"{TABLE_V_CSV.name} is not there: run tools/extract_visa_numbers.py first"], [], [], 0
    used, names_v = {}, collections.defaultdict(set)
    with open(TABLE_V_CSV, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            used[(int(r["fiscal_year"]), r["chargeability"], r["level"], r["category"])] = int(r["visas"])
            names_v[int(r["fiscal_year"])].add((r["chargeability"], r["level"]))
    problems, over, compared = [], [], 0
    only_here, only_there, respelled = (collections.defaultdict(list) for _ in range(3))
    for year, table in sorted(tables.items()):
        if year not in names_v:
            problems.append(f"FY{year} is not in {TABLE_V_CSV.name}")
            continue
        matched = set()
        for row in table["rows"]:
            if row["level"] == "group_total":
                continue
            name = row["name"]
            if (name, row["level"]) not in names_v[year]:
                name = SPELLED_IN_TABLE_V.get(name)
                if (name, row["level"]) not in names_v[year]:
                    only_here[row["name"]].append((year, row["values"]["TOTAL"]))
                    continue
                respelled[f"{row['name']} = {name}"].append(year)
            matched.add((name, row["level"]))
            for cat in SHARED_WITH_TABLE_V:
                key = (year, name, row["level"], cat)
                if cat not in row["values"] or key not in used:
                    continue
                compared += 1
                if row["values"][cat] > used[key]:
                    over.append((year, row["name"], row["level"], cat, row["values"][cat], used[key]))
        for name, _ in names_v[year] - matched:
            only_there[name].append(year)
    lines = ["Spelled differently in the two tables, compared all the same: "
             + ("; ".join(f"{k} ({year_ranges(v)})" for k, v in sorted(respelled.items())) or "none"),
             "Rows only in Table V, nothing to compare: "
             + ("; ".join(f"{k} ({year_ranges(v)})" for k, v in sorted(only_there.items())) or "none"),
             "Rows only in Table VI, nothing to compare (visas in them, all categories): "
             + ("; ".join(f"{k} ({year_ranges([y for y, _ in v])}: {sum(n for _, n in v):,})"
                          for k, v in sorted(only_here.items())) or "none")]
    return problems, lines, over, compared


def short(c):
    return c.replace("EMPLOYMENT_TOTAL", "EMP_TOT").replace("FAMILY_TOTAL", "FAM_TOT").replace("SCHEDULE_A", "SCH_A")


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    skip_parts = "--skip-parts" in sys.argv[1:]
    manifest, whole, pieces = find_files()
    print(f"Manifest {manifest.name}: {len(whole)} whole-table PDFs, {len(pieces)} part PDFs")

    tables, notes, failures = {}, collections.defaultdict(list), []
    for path in whole:
        label = path.rsplit("/", 1)[-1]
        try:
            years, parts, n = read_pdf(RAW / path, label)
            if len(years) != 1:
                raise ReadError(f"{label}: fiscal years named on its pages: {sorted(years)}")
            year = years.pop()
            if year in tables:
                raise ReadError(f"{label}: FY{year} already read from {tables[year]['path']}")
            tables[year] = {"path": path, "rows": tv.merge(parts, label), "parts": len(parts)}
            for k, v in n.items():
                notes[k] += v
        except ReadError as e:
            failures.append(str(e))
    if failures:
        print("\nCOULD NOT READ:")
        for f in failures:
            print("  " + f)
    if not tables:
        sys.exit(1)

    # 3. every year, once; and the sub-classes each year prints
    missing = [y for y in range(FIRST_YEAR, LAST_YEAR + 1) if y not in tables]
    extra = [y for y in tables if not FIRST_YEAR <= y <= LAST_YEAR]
    print(f"\nCheck 3. Fiscal years read: {len(tables)} ({min(tables)}-{max(tables)})"
          + (f"; MISSING {missing}" if missing else "; none missing")
          + (f"; UNEXPECTED {extra}" if extra else ""))
    for year, table in sorted(tables.items()):
        printed = [c for c in SUBCLASSES if c in table["rows"][0]["values"]]
        expected = [c for c, (_, (a, b)) in SUBCLASSES.items() if a <= year <= b]
        if printed != expected:
            failures.append(f"FY{year}: fourth preference sub-classes printed {printed}, SUBCLASSES says {expected}")
        lacking = [c for c in CATEGORIES if c not in table["rows"][0]["values"]
                   and c not in SUBCLASSES and c != "SCHEDULE_A"]
        if lacking:
            failures.append(f"FY{year}: no column for {lacking}")

    # The two preliminary editions: their printed totals proved, then rebuilt
    rebuilt = []
    for year in REBUILT_TOTALS:
        if year in tables:
            problems, lines = rebuild_totals(year, tables[year]["rows"])
            failures += problems
            rebuilt += lines

    # 1 and 2
    all_bad, printed_as_is = [], []
    for year, table in sorted(tables.items()):
        try:
            for check, where, col, gap, detail in check_rows(year, table["rows"]):
                key = (year, check, where, col)
                (printed_as_is if key in PRINTED_AS_IS else all_bad).append((key, gap, detail))
        except ReadError as e:
            failures.append(str(e))
    unused = [k for k in PRINTED_AS_IS if k not in {b[0] for b in printed_as_is}]
    n1 = [b for b in all_bad if b[0][1] not in ("row", "group")]
    n2 = [b for b in all_bad if b[0][1] in ("row", "group")]
    print(f"\nCheck 1. Countries sum to region and worldwide totals, regions to worldwide, every column: "
          f"{len(n1)} unexplained mismatches")
    for (year, check, where, col), gap, detail in n1:
        print(f"  FY{year} {check} {where} {col}: gap {gap:+,} ({detail})")
    print(f"Check 2. Categories sum to their totals in every row; TOTAL lines equal the rows above: "
          f"{len(n2)} unexplained mismatches")
    for (year, check, where, col), gap, detail in n2:
        print(f"  FY{year} {check} {where} {col}: " + (f"gap {gap:+,} " if gap is not None else "") + f"({detail})")
    print(f"Printed tables that do not add up (printed values kept): {len(printed_as_is)}")
    for (year, check, where, col), gap, detail in printed_as_is:
        print(f"  FY{year} {check} {where} {col}: " + (f"gap {gap:+,} " if gap is not None else "")
              + f"({detail}) -- {PRINTED_AS_IS[(year, check, where, col)]}")
    if unused:
        print(f"PRINTED_AS_IS entries that no longer apply: {unused}")
    print(f"Preliminary editions whose total columns leave out BC, SR and the 5th preference (totals written "
          f"as the sum of the printed parts; the rule holds in every line): {len(rebuilt)}")
    for line in rebuilt:
        print("  " + line)
    print("  Beyond the table's columns, in the printed employment totals (not written): "
          + "; ".join(f"FY{y} {n} {x}" for (y, n), x in SM_ROWS.items()))

    # 4. the separate Part PDFs against the whole-table PDF
    part_problems = []
    if skip_parts:
        print("\nCheck 4. SKIPPED (--skip-parts): the part PDFs were not compared with the whole-table PDFs.")
    else:
        part_values = collections.defaultdict(dict)
        earlier = collections.defaultdict(list)
        for path in pieces:
            label = path.rsplit("/", 1)[-1]
            try:
                years, parts, part_notes = read_pdf(RAW / path, label)
                notes["cells_under_row"] += part_notes["cells_under_row"]      # the rest repeat the whole table's
                if len(years) != 1:
                    raise ReadError(f"{label}: fiscal years named on its pages: {sorted(years)}")
                year = years.pop()
                for part in parts:
                    for row in part.rows:
                        for col, v in row["values"].items():
                            part_values[year].setdefault((row["level"], row["name"], col), {})[label] = v
            except ReadError as e:
                part_problems.append(str(e))
        compared = 0
        for year, table in sorted(tables.items()):
            if year not in part_values:
                continue
            mine = {(r["level"], r["name"], c): v for r in table["rows"] for c, v in r["values"].items()}
            theirs = part_values[year]
            for key in sorted(set(mine) | set(theirs)):
                if key[0] == "group_total":         # TOTAL lines share one name
                    continue
                compared += 1
                if key not in theirs:
                    part_problems.append(f"FY{year}: {key} is in the whole-table PDF but in no part PDF")
                elif key not in mine:
                    part_problems.append(f"FY{year}: {key} is in a part PDF but not the whole-table PDF")
                else:
                    for label, v in theirs[key].items():
                        if v == mine[key]:
                            continue
                        line = f"FY{year} {key[1]} ({key[0]}) {key[2]}: whole {mine[key]:,}, {label} {v:,}"
                        (earlier[label] if label in EARLIER_EDITIONS else part_problems).append(line)
        no_parts = [y for y in sorted(tables) if y not in part_values]
        print(f"\nCheck 4. Part PDFs against the whole-table PDF: {compared:,} cells compared for "
              f"{len(part_values)} years, {len(part_problems)} unexplained disagreements. "
              f"No part PDFs exist for {no_parts}.")
        for p in part_problems[:60]:
            print("  " + p)
        for label, why in EARLIER_EDITIONS.items():
            lines = earlier.get(label, [])
            print(f"  {label} is an earlier edition ({why}): {len(lines)} cells differ; the whole-table PDF is kept.")
            for line in lines:
                if "(worldwide)" in line:
                    print("    " + line)
            if not lines:
                part_problems.append(f"{label} is listed in EARLIER_EDITIONS but agrees with the whole-table PDF")

    # 5. against Table V
    problems, name_lines, over, compared = against_table_v(tables)
    failures += problems
    print(f"\nCheck 5. Against {TABLE_V_CSV.name} (Table V, issued abroad plus adjustments): "
          f"{compared:,} cells compared, {len(over)} where this table is larger.")
    by_row = collections.defaultdict(list)
    for year, name, level, cat, here, there in over:
        by_row[(year, name, level)].append(f"{cat} {here:,} > {there:,}")
    for (year, name, level), cells in by_row.items():
        print(f"  FY{year} {name} ({level}): " + "; ".join(cells))
    for line in name_lines:
        print("  " + line)
    for year, table in sorted(tables.items()):
        absent = [n for n in LISTED if not any(r["name"] == n and r["level"] == "country" for r in table["rows"])]
        if absent:
            failures.append(f"FY{year}: no country row named {absent}")
    print("  The four listed foreign states (" + ", ".join(LISTED) + ") are named as in Table V in "
          + ("every year." if not any("no country row" in f for f in failures) else "NOT every year."))

    # What the reader set aside
    print(f"\nFootnote markers dropped from names: {len(notes['footnote_markers'])}")
    for f in notes["footnote_markers"]:
        print("  " + f)
    print(f"Cells not printed as a whole number (MISPRINTS): {len(notes['misprints'])}")
    for f in notes["misprints"]:
        print("  " + f)
    print(f"Blank cells read as zero (check 2 confirms each: its row adds up only if it is zero): "
          f"{len(notes['blank_cells'])}")
    for f in notes["blank_cells"]:
        print("  " + f)
    print(f"Lone zeros printed on a line with no name or beside the second line of a name, ignored: "
          f"{len(notes['stray_zeros'])}")
    for f in notes["stray_zeros"]:
        print("  " + f)
    print(f"TOTAL lines printed without the word TOTAL: {len(notes['unlabelled_totals'])}")
    for f in notes["unlabelled_totals"]:
        print("  " + f)
    print(f"Names with their numbers printed on the line under them: {len(notes['numbers_under_name'])}")
    for f in notes["numbers_under_name"]:
        print("  " + f)
    print(f"Cells printed on the line under their row (part PDFs): {len(notes['cells_under_row'])}")
    for f in notes["cells_under_row"]:
        print("  " + f)
    print(f"Page numbers under the table, dropped: {'; '.join(notes['page_numbers']) or 'none'}")
    print(f"Pages with no table (notes): {', '.join(notes['pages_without_table']) or 'none'}")
    widest = max(notes["columns"])
    tightest = min(notes["columns"], key=lambda c: c[1] / (max(3.0, c[0]) + 1.5))
    print(f"Column positions: numbers in one column sit within {widest[0]:.1f} pt of each other at worst "
          f"({widest[2]}); the closest columns are {tightest[1]:.1f} pt apart ({tightest[2]}).")

    # Rows to write
    out_rows, seen = [], set()
    for year, table in sorted(tables.items()):
        for row in table["rows"]:
            if row["level"] == "group_total":
                continue
            for cat in CATEGORIES:
                if cat not in row["values"]:
                    continue
                key = (year, row["name"], row["level"], cat)
                if key in seen:
                    failures.append(f"FY{year}: {row['name']} ({row['level']}) {cat} appears twice")
                seen.add(key)
                out_rows.append([year, row["name"], row["level"], cat, row["values"][cat], table["path"]])

    # Names for a human to look over: a mis-joined name would show up here.
    name_years = collections.defaultdict(set)
    for year, table in tables.items():
        for row in table["rows"]:
            if row["level"] == "country":
                name_years[row["name"]].add(year)
    rare = sorted((min(y), n, len(y)) for n, y in name_years.items() if len(y) <= 2)
    print(f"\nChargeability names: {len(name_years)} distinct. In one or two years only ({len(rare)}): "
          + "; ".join(f"{n} (FY{y}{'' if k == 1 else '+1'})" for y, n, k in rare))
    counts = collections.Counter()
    for year, table in tables.items():
        for row in table["rows"]:
            counts[(year, row["level"])] += 1

    # The matrices
    world = {year: next(r["values"] for r in table["rows"] if r["level"] == "worldwide")
             for year, table in tables.items()}
    cats = [c for c in CATEGORIES if c not in SUBCLASSES and any(c in w for w in world.values())]
    print("\nWorldwide totals as printed (the Grand Totals line), and rows read per year:")
    print("  FY   " + "".join(f"{short(c):>8}" for c in cats) + "  countries  TOTAL-lines  parts")
    for year in sorted(tables):
        print(f"  {year} " + "".join(f"{world[year][c]:>8,}" if c in world[year] else f"{'':>8}" for c in cats)
              + f"  {counts[(year, 'country')]:>9}  {counts[(year, 'group_total')]:>11}  {tables[year]['parts']:>5}")
    subs = [c for c in SUBCLASSES if any(c in w for w in world.values())]
    print("\nFourth employment preference issued abroad, worldwide, by printed sub-class (blank: no such column):")
    print("  FY   " + "".join(f"{c:>7}" for c in subs) + f"{'E4':>8}")
    for year in sorted(tables):
        print(f"  {year} " + "".join(f"{world[year][c]:>7,}" if c in world[year] else f"{'':>7}" for c in subs)
              + f"{world[year]['E4']:>8,}")
    juveniles = [f"FY{year} {r['name']} {r['values'][c]} {c}" for year, table in sorted(tables.items())
                 for r in table["rows"] for c in ("SL", "SI") if r["level"] == "country" and r["values"].get(c, 0)]
    print("  Country rows with a juvenile court dependent (SL) or an Iraqi or Afghan translator (SI): "
          + ("; ".join(juveniles) or "none in any year"))
    print("\nWhat each sub-class is, by the report's own key:")
    for code, (meaning, (a, b)) in SUBCLASSES.items():
        print(f"  {code:<4} FY{a}-FY{b}  {meaning}")
    print("\nE4 issued abroad, the latest five years:")
    print("  FY    Worldwide  " + "  ".join(f"{n:>21}" for n in LISTED))
    for year in sorted(tables)[-5:]:
        by_name = {r["name"]: r["values"]["E4"] for r in tables[year]["rows"] if r["level"] == "country"}
        print(f"  {year}  {world[year]['E4']:>9,}  " + "  ".join(f"{by_name.get(n, -1):>21,}" for n in LISTED))

    if failures:
        print("\nFAILURES:")
        for f in failures:
            print("  " + f)
    if failures or all_bad or part_problems or missing or extra or unused:
        print(f"\nNOT WRITTEN: {OUT.relative_to(ROOT).as_posix()} (fix the reader, or list a printed error "
              f"in PRINTED_AS_IS after looking at the page)")
        sys.exit(1)
    with open(OUT, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["fiscal_year", "chargeability", "level", "category", "visas", "source_file"])
        w.writerows(out_rows)
    print(f"\nWrote {OUT.relative_to(ROOT).as_posix()}: {len(out_rows):,} rows, {len(tables)} fiscal years"
          + (" (check 4 skipped)" if skip_parts else ""))


if __name__ == "__main__":
    main()
