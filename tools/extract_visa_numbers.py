"""Extract visa numbers used by country and preference category, FY2000 to FY2024.

Usage:  python tools/extract_visa_numbers.py

A one-time extraction, like the other tools/extract_* scripts: not part of the
daily pipeline. It needs pdfplumber, which is not a pipeline dependency.

Table V of the State Department's Report of the Visa Office is "Immigrant
Visas Issued and Adjustments of Status Subject to Numerical Limitations (by
Foreign State of Chargeability)": for one fiscal year, how many numerically
limited immigrant numbers (visas issued abroad plus adjustments of status in
the United States) each foreign state used in each preference category. The
PDFs are held verbatim under data/raw/state_visas/ and are found through the
newest data/catalog/state_visas_manifest_*.csv: the 25 rows whose title starts
with the table's name (one PDF holding the whole table for each year), and
the "Part 1/2/3/4" rows whose path names Table V (the same pages as separate
PDFs, which this script reads only to confirm they agree with the whole).

Writes data/history/visa_numbers_used.csv, one row per fiscal year, foreign
state and category:

    fiscal_year, chargeability, level, category, visas, source_file

chargeability is the name as printed, with whitespace tidied and footnote
markers dropped. Four things are changed so that a name stands on its own:
the minus sign State used before FY2004 in "China-mainland born" is written
" - "; the rows printed as a continuation of China ("-Taiwan born",
"- PRC nationals adjusting under CSPA") get "China" in front; a name wrapped
over two or three lines is joined; and a typographic apostrophe (Cote
d'Ivoire, FY2000-FY2003) is written as a plain one. Names are NOT harmonised
across years (Cape Verde / Cabo Verde, Swaziland / Eswatini, "China - Taiwan
born" / Taiwan and so on stay as each year printed them).

level is country, region (the six "Region Total for ..." lines; chargeability
is then the region's name) or worldwide (the "Grand Totals" line;
chargeability is Worldwide). Dependent areas are country rows of their own,
as printed. Most years also print, under a foreign state that has dependent
areas, a line "TOTAL" for the state and its areas together; those lines are
read and checked (they must equal the rows above them) but not written,
because they repeat rows already in the file.

category, and the printed column each one is:

    F1                1st family preference
    F2A               "2A Total": the printed sum of "2A Exempt" and "2A
                      Subject" (to the per-country limit). The two parts are
                      read and checked against the total but not written.
    F2B, F3, F4       2B, 3rd, 4th family preference
    FAMILY_TOTAL      "Family Pref. Total"
    E1, E2            1st, 2nd employment preference
    E3                the column headed "3rd": third preference WITHOUT Other
                      Workers
    EW                "3rd Other Workers". Every year prints 3rd, Other
                      Workers and "3rd Total" as three columns, so E3 + EW is
                      the whole third preference; the script checks that sum
                      against the printed "3rd Total", which is not written.
    E4                "4th Total": the printed sum of "4th" and "4th Certain
                      Religious Workers" (SR). The two parts are checked
                      against it and not written.
    E5                "5th Total": the printed sum of the 5th preference
                      sub-columns (four in FY2000-FY2021; eight in
                      FY2022-FY2024, unreserved C5/T5/I5/R5 and the reserved
                      set-asides). The parts are checked and not written.
    EMPLOYMENT_TOTAL  "Employment Preference Total"
    SCHEDULE_A        FY2006 and FY2007 only: "Schedule A Workers", the
                      numbers recaptured by the REAL ID Act of 2005. Printed
                      outside the employment preference total and inside the
                      grand total.
    TOTAL             "Grand Total": family plus employment preferences (plus
                      Schedule A in FY2006 and FY2007)

No year prints an undivided F2, and no year prints diversity visas in this
table (they are Table VII), so there is no F2 and no DV category. A parent
total is always the printed one: no year needed sub-columns summed by the
script.

How it reads. Each page is taken as positioned words, not text lines. The
column heading row ("Foreign State ...") must be one of the headings in
LAYOUTS, or the run stops. Numbers are assigned to columns by where they sit
on the page: the columns' positions are learned from the page's own complete
rows, and every number must fall on one of them. What does not fit is never
guessed at; it is one of these, each listed in the output:
  - a digit left of the first column, after a name: a footnote marker, dropped;
  - a cell printed as something other than a whole number: read only if it
    is in MISPRINTS (one cell: FY2013 Comoros 1st preference prints ".0.0");
  - a blank cell: read as zero. FY2019 leaves the "4th" column blank in 71
    rows and FY2009 leaves Samoa's 2B blank. Check 2 proves each one, because
    the row's printed total is reached only if the blank is zero;
  - a single 0 on a line with no name (FY2009-FY2019 Part 2, between a
    region's last country and its total): ignored;
  - anything else stops the run.
A name too long for its column wraps. FY2000-FY2003 print the numbers beside
the name's last line, later years beside its first; see wrap_mode().

Checks, all printed. Any failure not listed in PRINTED_AS_IS exits non-zero.
  1. country rows sum to each region's total and to the worldwide total, and
     region totals sum to the worldwide total, for every column of every year;
  2. in every row of every year, the family categories sum to the family
     total, the employment categories to the employment total, the two totals
     (and Schedule A) to the grand total, and each set of sub-columns to its
     parent; each "TOTAL" line equals the foreign state and dependent areas
     above it;
  3. all 25 fiscal years are present, once each;
  4. the same rows in the same order come out of every part of a year, and
     the separate "Part" PDFs give the same numbers as the whole-table PDF
     (--skip-parts leaves the second half out; it saves two minutes).
Where State's printed table does not add up, the printed values are kept and
the case is listed in PRINTED_AS_IS with what the PDF shows: FY2024's Europe
and Grand Totals lines (1st employment preference 268 higher and 4th family
preference 2 higher than the country rows printed above them) and one TOTAL
line of FY2003. For FY2007 the Part 1 and Part 2 PDFs are an earlier edition
than the whole-table PDF and differ from it; the whole-table PDF is the one
written (EARLIER_EDITIONS).

The output also lists every chargeability name that appears in only one or
two years, and prints the worldwide totals year by category, for a person to
look over.
"""
import csv, re, sys, pathlib, collections, statistics

ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw" / "state_visas"
CATALOG = ROOT / "data" / "catalog"
OUT = ROOT / "data" / "history" / "visa_numbers_used.csv"

TITLE = "Immigrant Visas Issued and Adjustments of Status Subject to Numerical Limitations"
TABLE_V_PATH = re.compile(r"table[_ ]?v(?!i)", re.I)      # Table V, never VI or VII
FIRST_YEAR, LAST_YEAR = 2000, 2024

REGIONS = ["Africa", "Asia", "Europe", "North America", "Oceania", "South America"]

FAMILY = ["F1", "F2A_EXEMPT", "F2A_SUBJECT", "F2A", "F2B", "F3", "F4", "FAMILY_TOTAL"]
E5_4 = ["E5_1", "E5_2", "E5_3", "E5_4"]
E5_8 = E5_4 + ["E5_5", "E5_6", "E5_7", "E5_8"]
# The heading row, after "Foreign State", exactly as pdfplumber reads it.
LAYOUTS = {
    # FY2000-FY2005: Part I is family and the start of employment; Part II the rest.
    "1st Exempt Subject Total 2B 3rd 4th Total 1st 2nd 3rd Workers": FAMILY + ["E1", "E2", "E3", "EW"],
    "1st Exempt Subject 2A Total 2B 3rd 4th Total 1st 2nd 3rd Workers": FAMILY + ["E1", "E2", "E3", "EW"],
    "Total 4th Workers Total Creation Areas Program Areas Total Total Total":
        ["E3_TOTAL", "E4_OTHER", "E4_SR", "E4"] + E5_4 + ["E5", "EMPLOYMENT_TOTAL", "TOTAL"],
    # FY2006 on: Part 1 family, Part 2 employment 1st-4th, Part 3 5th and totals.
    "1st Exempt Subject 2A Total 2B 3rd 4th Family Pref. Total": FAMILY,
    "1st 2A Exempt 2A Subject 2A Total 2B 3rd 4th Family Pref Total": FAMILY,
    "1st 2nd 3rd Workers 3rd Total 4th Workers 4th Total":
        ["E1", "E2", "E3", "EW", "E3_TOTAL", "E4_OTHER", "E4_SR", "E4"],
    "Creation Areas Program Areas 5th Total Total Grand Total": E5_4 + ["E5", "EMPLOYMENT_TOTAL", "TOTAL"],
    "Creation Areas Areas Program 5th Total Total Grand Total": E5_4 + ["E5", "EMPLOYMENT_TOTAL", "TOTAL"],
    # FY2006 and FY2007 add Schedule A Workers between the employment and grand totals.
    "Creation Employ. Areas Pilot Program Target Areas Total Total Schedule A Total":
        E5_4 + ["E5", "EMPLOYMENT_TOTAL", "SCHEDULE_A", "TOTAL"],
    "Creation Areas Program Areas 5th Total Total Workers Grand Total":
        E5_4 + ["E5", "EMPLOYMENT_TOTAL", "SCHEDULE_A", "TOTAL"],
    # FY2022 on: Part 3 is the 5th preference alone, Part 4 the two totals.
    "(C5) Areas (T5) Areas (I5) (R5) L. 117-103) (Rural) ment) structure) 5th Total": E5_8 + ["E5"],
    "Employment Preference Total Family and Employment Preferences Grand Total": ["EMPLOYMENT_TOTAL", "TOTAL"],
}

# Written categories, in order. Everything else read is a sub-column or a
# repeated total, used only for the checks.
CATEGORIES = ["F1", "F2A", "F2B", "F3", "F4", "FAMILY_TOTAL", "E1", "E2", "E3", "EW", "E4", "E5",
              "EMPLOYMENT_TOTAL", "SCHEDULE_A", "TOTAL"]
# parent -> the columns that must sum to it (those a year lacks are left out)
SUMS = [
    ("F2A", ["F2A_EXEMPT", "F2A_SUBJECT"]),
    ("FAMILY_TOTAL", ["F1", "F2A", "F2B", "F3", "F4"]),
    ("E3_TOTAL", ["E3", "EW"]),
    ("E4", ["E4_OTHER", "E4_SR"]),
    ("E5", E5_8),
    ("EMPLOYMENT_TOTAL", ["E1", "E2", "E3", "EW", "E4", "E5"]),
    ("TOTAL", ["FAMILY_TOTAL", "EMPLOYMENT_TOTAL", "SCHEDULE_A"]),
]

# Cases where State's printed table does not add up. The printed values are
# kept; each entry is (fiscal_year, check, where, column) -> what the PDF shows.
# Nothing may be added here without looking at the page.
PRINTED_AS_IS = {
    # FY2003: the TOTAL line under Netherlands / Aruba / Netherlands Antilles
    # prints 2 in the first 5th-preference column; the three rows above it
    # and its own "5th Total" all print 0. TOTAL lines are not written.
    (2003, "group", "TOTAL line after Netherlands Antilles", "E5_1"):
        "TOTAL line prints 2 under 5th Employ. Creation; Netherlands, Aruba, Netherlands Antilles print 0",
    (2003, "row", "TOTAL line after Netherlands Antilles", "E5"):
        "same line: 5th Total prints 0 beside that 2",
    # FY2024: the Europe and Grand Totals lines print a 4th family preference
    # 2 higher, and a 1st employment preference 268 higher, than the country
    # rows printed above them add to. The same two lines' family and employment
    # totals agree with the country rows, so each line also fails to add up
    # across. Confirmed from the page text of Table_V.pdf and of the part PDFs.
    (2024, "countries->region", "Europe", "F4"): "Region Total For Europe prints 1,176; the 81 rows above it add to 1,174",
    (2024, "countries->worldwide", "Worldwide", "F4"): "Grand Totals prints 66,326; the Europe line carries the same 2",
    (2024, "row", "Europe (region)", "FAMILY_TOTAL"): "the line prints 574, 2,044, 412, 860, 1,176 and a total of 5,064",
    (2024, "row", "Worldwide (worldwide)", "FAMILY_TOTAL"):
        "the line prints 23,294, 76,025, 26,299, 24,017, 66,326 and a total of 215,959",
    (2024, "countries->region", "Europe", "E1"): "Region Total For Europe prints 10,988; the 81 rows above it add to 10,720",
    (2024, "countries->worldwide", "Worldwide", "E1"): "Grand Totals prints 47,462; the Europe line carries the same 268",
    (2024, "row", "Europe (region)", "EMPLOYMENT_TOTAL"):
        "the 1st to 5th preferences printed on the line add to 20,066; Part 4 prints 19,798, which the country rows match",
    (2024, "row", "Worldwide (worldwide)", "EMPLOYMENT_TOTAL"):
        "the 1st to 5th preferences printed on the line add to 167,662; Part 4 prints 167,394, which the country rows match",
}

# Cells that are printed as something other than a whole number:
# (fiscal_year, name, column, text as printed) -> value read. Each must be
# borne out by the sums of its row and column (checks 1 and 2 still run on it).
MISPRINTS = {
    (2013, "Comoros", "F1", ".0.0"): 0,    # family total 2 = 2A 2; Africa's F1 total agrees
}

# Part PDFs that are an earlier edition of the table than the whole-table PDF.
# Their differences are counted and shown, and do not stop the run.
EARLIER_EDITIONS = {
    # FY2007: the whole-table PDF and Part 3 were made on 23 November 2009;
    # Parts 1 and 2 on the site are older files with slightly different numbers.
    "FY07AnnualReportTableVp1.pdf": "made 27 April 2009; the whole-table PDF 23 November 2009",
    "FY07AnnualReportTableVp2.pdf": "made 5 February 2009; the whole-table PDF 23 November 2009",
}

NUMBER = re.compile(r"^\d{1,3}(?:,\d{3})*$|^\d+$")
DASH = "-\u2212\u2013\u2014"
HEADING = re.compile(r"^(%s)\s*(?:[%s]\s*(Continued)?)?$" % ("|".join(REGIONS), DASH), re.I)
REGION_TOTAL = re.compile(r"^Region Total\b\s*(?:for\b)?\s*(.*)$", re.I)


class ReadError(Exception):
    pass


def tidy(text):
    text = re.sub("[\u2212\u2013\u2014]", "-", text).replace("\u2019", "'")
    return re.sub(r"\s+", " ", text).strip()


def page_lines(page):
    """The page's words grouped into printed lines, each left to right.

    Words are built from characters at the same height only (y_tolerance 0.5),
    because FY2022-FY2024 Part 3 prints the second line of one wrapped name
    ("South Georgia and the South Sandwich / Islands") on top of the next
    row's name, 0.8 points higher. Such a piece is returned as a line of its
    own, ahead of the row it was printed over."""
    words = page.extract_words(x_tolerance=3, y_tolerance=0.5)
    words = [w for w in words if w["x0"] >= 0 and w["x1"] <= float(page.width)
             and w["top"] >= 0 and w["bottom"] <= float(page.height)]
    for w in words:
        w["mid"] = (w["top"] + w["bottom"]) / 2
    words.sort(key=lambda w: w["mid"])
    lines, last = [], None
    for w in words:
        if last is None or w["mid"] - last > 4:
            lines.append([])
        lines[-1].append(w)
        last = w["mid"]
    out = []
    for line in lines:
        line.sort(key=lambda w: w["x0"])
        if any(b["x0"] < a["x1"] - 1 for a, b in zip(line, line[1:])):
            text = [w for w in line if not NUMBER.match(w["text"])]
            tops = collections.Counter(round(w["top"], 1) for w in text)
            main = max(tops, key=lambda t: (tops[t], t))
            over = [w for w in text if abs(w["top"] - main) > 0.3]
            rest = [w for w in line if not any(w is o for o in over)]
            if not over or any(b["x0"] < a["x1"] - 1 for a, b in zip(rest, rest[1:])):
                raise ReadError("words printed on top of each other: " + " ".join(w["text"] for w in line))
            out.append(over)
            line = rest
        out.append(line)
    return out


def text_of(line):
    return tidy(" ".join(w["text"] for w in line))


def read_page(lines, where, notes, year):
    """One page's lines -> (heading, [(name, values or None)]). (None, []) if
    the page holds no table. values is None for a line with no numbers."""
    head = [i for i, line in enumerate(lines) if text_of(line).startswith("Foreign State")]
    if not head:
        table_like = sum(1 for line in lines if sum(bool(NUMBER.match(w["text"])) for w in line) >= 7)
        if table_like > 3:
            raise ReadError(f"{where}: rows of numbers but no 'Foreign State' heading row")
        return None, []
    heading = text_of(lines[head[0]])[len("Foreign State"):].strip()
    if heading not in LAYOUTS:
        raise ReadError(f"{where}: unknown column heading {heading!r}")
    columns = LAYOUTS[heading]
    n = len(columns)
    body = lines[head[0] + 1:]

    # Where the columns are: from this page's rows that end in exactly n numbers.
    full = []
    for line in body:
        nums = [w for w in line if NUMBER.match(w["text"])]
        if len(nums) == n and all(NUMBER.match(w["text"]) for w in line[-n:]):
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

    out = []
    for line in body:
        text = text_of(line)
        if re.match(r"^(Table V\b|Note:|NOTE:|\(NOTE:)", text):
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
        if not name:
            if any(cells.values()):
                raise ReadError(f"{where}: numbers with no name: {text!r}")
            notes["stray_zeros"].append(f"{where}: {', '.join(columns[j] for j in sorted(cells))}")
            continue
        values = None
        if cells:
            if len(cells) < n:
                missing = [columns[j] for j in range(n) if j not in cells]
                notes["blank_cells"].append(f"{where}: {name}: {', '.join(missing)}")
            values = [cells.get(j, 0) for j in range(n)]
        out.append((name, values))
        if name.lower().startswith("grand total"):
            break
    return heading, out


class Part:
    """The rows of one part of the table (one column layout), across its pages."""

    def __init__(self, columns):
        self.columns = columns
        self.rows = []          # dicts: name, level, region, values, where
        self.region = None
        self.done = False

    def add_page(self, lines, where, wrap):
        if self.done and any(v is not None for _, v in lines):
            raise ReadError(f"{where}: rows after Grand Totals")
        pending = []            # name pieces printed above the row's numbers
        last = None             # the last numbered row on this page
        heading_open = False    # a region heading was the last line: "Continued" may follow
        for name, values in lines:
            if values is None:
                m = HEADING.match(name)
                if heading_open and name.lower() == "continued":
                    heading_open = False
                    continue
                heading_open = False
                if (wrap == "below" and last is not None and last["level"] == "region"
                        and last["name"] == "" and name in REGIONS):
                    last["name"] = name                 # "Region Total For" / "Africa"
                    continue
                if m and not pending:
                    region = next(r for r in REGIONS if r.lower() == m.group(1).lower())
                    continued = bool(m.group(2)) or name.rstrip()[-1] in DASH
                    heading_open = not m.group(2)
                    if continued or region == self.region and last is None:
                        if region != self.region:
                            raise ReadError(f"{where}: '{name}' but the region is {self.region}")
                    else:
                        expected = REGIONS[REGIONS.index(self.region) + 1] if self.region else REGIONS[0]
                        if region != expected:
                            raise ReadError(f"{where}: heading '{name}' where {expected} was expected")
                        if self.region and (not self.rows or self.rows[-1]["level"] != "region"):
                            raise ReadError(f"{where}: {self.region} has no region total before '{name}'")
                        self.region = region
                    last = None
                    continue
                if len(name) > 45:
                    raise ReadError(f"{where}: unexpected text in the table: {name!r}")
                if wrap == "above":
                    pending.append(name)
                elif wrap == "below" and last is not None:
                    last["name"] = tidy(last["name"] + " " + name)
                else:
                    raise ReadError(f"{where}: a line with no numbers: {name!r}")
                continue
            heading_open = False
            name = tidy(" ".join(pending + [name]))
            pending = []
            row = {"name": name, "values": dict(zip(self.columns, values)), "region": self.region, "where": where}
            m = REGION_TOTAL.match(name)
            if name.lower().startswith("grand total"):
                row["level"], row["name"], row["region"] = "worldwide", "Worldwide", None
                self.done = True
            elif m:
                row["level"], row["name"] = "region", tidy(m.group(1))
            elif name.lower() == "total":
                row["level"] = "group_total"
            else:
                row["level"] = "country"
            if self.region is None and row["level"] != "worldwide":
                raise ReadError(f"{where}: row '{name}' before any region heading")
            self.rows.append(row)
            last = row
        if pending:
            raise ReadError(f"{where}: name pieces with no numbers after them: {pending}")

    def finish(self, where):
        if not self.done:
            raise ReadError(f"{where}: no Grand Totals line")
        for row in self.rows:
            if row["level"] == "region":
                region = next((r for r in REGIONS if r.lower() == row["name"].lower()), None)
                if region is None or region != row["region"]:
                    raise ReadError(f"{row['where']}: region total '{row['name']}' inside {row['region']}")
                row["name"] = region
        seen = [r["name"] for r in self.rows if r["level"] == "region"]
        if seen != REGIONS:
            raise ReadError(f"{where}: region totals found: {seen}")
        # Rows printed as a continuation of China: "-Taiwan born", "- PRC nationals ...".
        previous = ""
        for row in self.rows:
            if row["level"] != "country":
                continue
            m = re.match(r"^China\s*-\s*(.+)$", row["name"])
            if m:
                row["name"] = "China - " + m.group(1)
            elif row["name"].startswith("-"):
                if not previous.startswith("China"):
                    raise ReadError(f"{row['where']}: '{row['name']}' does not follow a China row")
                row["name"] = "China - " + row["name"].lstrip("- ")
            previous = row["name"]


def wrap_mode(pages):
    """Where this file prints the numbers of a row whose name takes more than
    one line. FY2000-FY2003 put them beside the name's last line ('above': the
    start of the name is above the numbers); those files always wrap a
    "Region Total for ..." line, which is how they are recognised. Every later
    file that wraps puts the numbers beside the first line ('below').

    A file read the wrong way would keep its numbers and get wrong names, so
    main() lists the names seen in only one or two years for a person to read."""
    above = below = False
    for lines in pages:
        for name, values in lines:
            if re.match(r"^Region Total\b", name, re.I):
                if values is None:
                    above = True
                elif REGION_TOTAL.match(name).group(1) == "":
                    below = True
    if above and below:
        raise ReadError("names wrap both above and below their numbers")
    return "above" if above else "below"


def read_pdf(path, label):
    """One PDF -> (fiscal year, [Part], notes)."""
    import pdfplumber
    notes = collections.defaultdict(list)
    years, pages = set(), []
    with pdfplumber.open(path) as pdf:
        for k, page in enumerate(pdf.pages):
            where = f"{label} p{k + 1}"
            try:
                lines = page_lines(page)
            except ReadError as e:
                raise ReadError(f"{where}: {e}")
            year = None
            for line in lines[:12]:
                m = re.match(r"^Fiscal Year (\d{4})\b", text_of(line))
                if m:
                    year = int(m.group(1))
                    years.add(year)
            heading, lines = read_page(lines, where, notes, year)
            if heading is None:
                notes["pages_without_table"].append(where)
                continue
            pages.append((where, heading, lines))
    wrap = wrap_mode([lines for _, _, lines in pages])
    parts = {}
    for where, heading, lines in pages:
        columns = tuple(LAYOUTS[heading])
        if columns not in parts:
            parts[columns] = Part(list(columns))
        parts[columns].add_page(lines, where, wrap)
    for part in parts.values():
        part.finish(label)
    return years, list(parts.values()), notes


def merge(parts, label):
    """The parts of one table side by side: one row per printed line."""
    first = parts[0]
    keys = [(r["level"], r["name"]) for r in first.rows]
    rows = [{"name": r["name"], "level": r["level"], "region": r["region"], "values": dict(r["values"])}
            for r in first.rows]
    for part in parts[1:]:
        other = [(r["level"], r["name"]) for r in part.rows]
        if other != keys:
            diff = [(a, b) for a, b in zip(keys, other) if a != b][:3]
            raise ReadError(f"{label}: the parts list different rows ({len(keys)} against {len(other)}); "
                            f"first differences {diff}")
        for row, r in zip(rows, part.rows):
            for col, v in r["values"].items():
                if col in row["values"] and row["values"][col] != v:
                    raise ReadError(f"{label}: {row['name']} {col} printed twice with different values")
                row["values"][col] = v
    return rows


def find_files():
    manifests = sorted(CATALOG.glob("state_visas_manifest_*.csv"))
    if not manifests:
        sys.exit(f"No state_visas_manifest_*.csv in {CATALOG}")
    whole, pieces = [], []
    with open(manifests[-1], encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            path = r["local_path"] or ""
            if not TABLE_V_PATH.search(path.rsplit("/", 1)[-1]):
                if (r["title"] or "").startswith(TITLE):
                    sys.exit(f"Titled as Table V but the file name is not: {path}")
                continue
            if r["status"] != "ok" or not (RAW / path).is_file():
                sys.exit(f"Listed in the manifest but not on disk: {path}")
            if r["title"].startswith(TITLE):
                whole.append(path)
            elif r["title"].startswith("Part "):
                pieces.append(path)
            else:
                sys.exit(f"Unexpected Table V row in the manifest: {r['title']!r} {path}")
    return manifests[-1], list(dict.fromkeys(whole)), list(dict.fromkeys(pieces))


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
            tables[year] = {"path": path, "rows": merge(parts, label), "parts": len(parts)}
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

    # 3. every year, once
    missing = [y for y in range(FIRST_YEAR, LAST_YEAR + 1) if y not in tables]
    extra = [y for y in tables if not FIRST_YEAR <= y <= LAST_YEAR]
    print(f"\nCheck 3. Fiscal years read: {len(tables)} ({min(tables)}-{max(tables)})"
          + (f"; MISSING {missing}" if missing else "; none missing")
          + (f"; UNEXPECTED {extra}" if extra else ""))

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
                years, parts, _ = read_pdf(RAW / path, label)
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
    print(f"Lone zeros printed on a line with no name, ignored: {len(notes['stray_zeros'])}")
    for f in notes["stray_zeros"]:
        print("  " + f)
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

    # 3. the matrix
    cats = [c for c in CATEGORIES if any(c in t["rows"][0]["values"] for t in tables.values())]
    print("\nWorldwide totals as printed (the Grand Totals line), and rows read per year:")
    print("  FY   " + "".join(f"{short(c):>8}" for c in cats) + "  countries  TOTAL-lines  parts")
    remarks = []
    for year, table in sorted(tables.items()):
        world = next(r["values"] for r in table["rows"] if r["level"] == "worldwide")
        print(f"  {year} " + "".join(f"{world[c]:>8,}" if c in world else f"{'':>8}" for c in cats)
              + f"  {counts[(year, 'country')]:>9}  {counts[(year, 'group_total')]:>11}  {table['parts']:>5}")
        if not 190_000 <= world["FAMILY_TOTAL"] <= 230_000:
            remarks.append(f"FY{year} family total {world['FAMILY_TOTAL']:,} is outside 190,000-230,000")
        if not 120_000 <= world["EMPLOYMENT_TOTAL"] <= 280_000:
            remarks.append(f"FY{year} employment total {world['EMPLOYMENT_TOTAL']:,} is outside 120,000-280,000")
    for r in remarks:
        print("  note: " + r)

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
