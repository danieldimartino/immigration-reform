"""Green cards by country of birth and broad class of admission, FY2005-2024.

One-time reader (rerun when a new yearbook edition is added to the archive). It
reads Table 10 of the Yearbook of Immigration Statistics, "Persons Obtaining
Lawful Permanent Resident Status by Broad Class of Admission and Region and
Country of Birth: Fiscal Year YYYY", from every edition already held, exactly as
DHS published it, in data/raw/ohss_yearbook, and writes one file to
data/history. Nothing is downloaded and nothing is unpacked to disk. The file
readers come from tools/extract_lpr_classes_history.py.

Run:  python tools/extract_lpr_by_country_class.py          (about 20 seconds)
The file is written only if every check passes; otherwise the exit code is 1.

It exists because the site's country chart has no refugees or asylees: its
source, the DHS workbook behind data/legal_countries.csv, has one sheet per
class and none for them. Table 10 is the only place the yearbook prints
refugees and asylees, and "other", by country of birth.


WRITES  data/history/green_cards_by_country_broad_class.csv

    fiscal_year, section, name_printed, name, total, family_sponsored,
    employment_based, immediate_relatives, diversity, refugees_and_asylees,
    other, edition, source_file

One row per fiscal year and printed line, in printed order: the REGION block
(Total and seven regions) and the COUNTRY block (Total and about 200 lines).
BOTH BLOCKS CARRY A "Total" ROW, and COUNTRY also carries "All other
countries" and "Unknown": leave the Total rows out of any sum.

Each edition prints one fiscal year, so `edition` equals `fiscal_year`, and
every figure is the one DHS first published for that year; nothing is restated.
The workbook behind data/legal_countries.csv was compiled later, with every
cell rounded to 10. The run's comparisons show how little moved in between: of
13,287 country-and-class figures printed in both files, 13,007 are within the
rounding of the site's cells, and the only ones more than 50 apart are the
Iraq and Afghanistan cells and the France cells described under CAVEATS.

The numbers are as printed. What the symbols mean is taken from each table's
own footnotes, never assumed, and a cell holding anything a footnote does not
explain stops the run:

    FY2005-2021   "D Data withheld to limit disclosure."  -> empty cell
                  "- Represents zero."                    -> 0
                  No cell in these editions prints a 0; zero is always the dash.
    FY2022        only the D footnote. Zero is printed as the number 0 and no
                  dash appears.
    FY2023-2024   no D and no dash. The note reads "To protect privacy, table
                  cells are rounded to the nearest ten" (2024: "we round table
                  cells to the nearest 10. Totals may not sum due to
                  rounding"). Nothing is withheld, every figure is a multiple
                  of 10, and 0 means 0 to 4 people.

Withheld cells are not filled in, even where arithmetic would recover one
(Malta, FY2017: the total is 75, five classes add to 74, and the sixth is
"D"). In each column the Total row minus the printed country rows is the
number of people in withheld cells; CHECK 1 prints it. It is never smaller
than the number of withheld cells.

`name_printed` is the label as printed, less any footnote mark ("Korea1",
"Serbia and Montenegro 1", "All other countries1"; each mark must have its
footnote). `name` is the join key: the spelling of data/legal_countries.csv
(column `country`) or data/legal_regions.csv (column `region`), through the
dict NAMES below. A label that is in neither file and not listed in NOT_IN_SITE
stops the run, so a new spelling cannot slip past the join.


CAVEATS

  - FY2012 comes from a PDF. The archive holds no spreadsheet of the 2012
    edition's tables (only its supplementary tables), so Table 10 and Table 1
    are read from the text layer of Yearbook_Immigration_Statistics_2012.pdf
    (pages 27-30 of the book). Every line of those pages must be a table line
    or a known heading, footer or footnote. As a second reading, every figure
    is compared with adjustments of status + new arrivals in the 2012 "Table 10
    NewAdj" workbook, which the archive does hold (CHECK 5). The PDF prints a
    curly apostrophe in "China, People's Republic" and "Cote d'Ivoire";
    `name_printed` keeps it.

  - Three rows of the 2023 edition are printed against the wrong country. The
    rows labelled Mali, Malta and Marshall Islands carry the figures of
    Maldives, Mali and Malta: the same workbook's Table 3 gives FY2023 totals
    of 40, 540 and 40 for Maldives, Mali and Malta (and 10 for the Marshall
    Islands), while Table 10 prints 40, 540 and 40 against Mali, Malta and
    Marshall Islands and has no Maldives row. `name_printed` keeps the label
    DHS printed and `name` gives the country the figures belong to (dict
    MISLABELLED); the numbers are untouched. The Marshall Islands has no FY2023
    row as a result. CHECK 4 compares every row of every edition with Table 3
    and finds no other case. Checked once by hand and not by this tool: the
    2023 edition's Table 10 split into new arrivals and adjustments
    (2025_0828_ohss_tables8-11newadj_fy2023_v2.xlsx), which labels these rows
    correctly, adds up to the three rows in every column, give or take rounding.

  - Employment-based in FY2007-2009 includes Iraqi and Afghan special
    immigrants (translators and U.S. government employees). Those three
    editions counted them under the fourth employment preference; DHS later
    moved them out of the preferences, and the site's file and
    data/history/green_cards_by_class_long.csv follow the later count. Table
    10's employment-based total is 443, 1,770 and 3,131 above the long file in
    FY2007-2009 and its `other` lower by the same people. By country: 481,
    1,361 and 2,347 employment-based green cards for Iraq where the site's file
    has 90, 220 and 160, and 631 and 934 for Afghanistan in FY2008-2009 where
    it has 30 and 30. Nothing is moved here.

  - The FY2005 and FY2006 totals were later revised down by 116 and 135, all of
    it in immediate relatives (and 12 and 6 people moved from employment-based
    to other). Apart from these and the special immigrants above, the Total row
    agrees with the long file exactly through FY2014 and within rounding after.

  - Guadeloupe, Martinique and French Guiana are rows of their own through
    FY2010 (French Guiana in FY2006 and FY2009 only), 49 to 98 people a year
    between them, and are not in the site's file. Its France runs 85 to 105
    above Table 10's in FY2005-2010 across the four shared classes and 10 above
    in FY2011, so the later workbook probably counts French overseas
    departments under France. That is an inference from the sizes, which do not
    match exactly; DHS does not say so anywhere this tool reads.

  - The column order changes. Through the 2016 edition the classes run
    family-sponsored, employment-based, immediate relatives; from the 2017
    edition immediate relatives come first. Columns are identified by their
    headings (the 2005 edition spreads them over three rows), never by position.

  - "Korea" (FY2005-2008) is North and South Korea together (the 2008 edition
    says so in a footnote); the two are separate rows from FY2009. The site's
    file has them separately in every year, so "Korea" is left unmatched.

  - "All other countries" is not the same remainder as the site's (49 to 115
    people a year here, 510 to 880 there). From the 2015 edition its footnote
    reads "Includes countries with less than 10 lawful permanent residents"
    ("fewer than" from 2017); earlier editions give no definition. Table 3
    lists some of those small countries by name, so the two tables differ on
    this row.

  - Former countries are rows of their own, as printed: "Soviet Union (former)",
    "Czechoslovakia (former)", "Serbia and Montenegro" (footnote through the
    2012 edition: "Yugoslavia (unknown republic) prior to February 7, 2003"),
    "Netherlands Antilles". "United States" is a printed row too.

  - From FY2023 the parts do not add to the totals: each cell is rounded on its
    own. The checks allow 5 per cell.

  - "Other" is the yearbook's own column: every class outside the five named
    ones (parolees, cancellation of removal, NACARA, HRIFA, Iraqi and Afghan
    special immigrants, T and U visas and smaller ones).


CHECKS (any failure: nothing is written)

  1  REGION rows and COUNTRY rows each add up to their printed Total row, column
     by column: exactly where no cell is withheld; where cells are withheld the
     printed rows must not exceed the Total; from FY2023, within 5 per cell.
     The two Total rows of a year must be identical.
  2  In every row with no withheld cell the six classes add up to `total`
     (FY2023 on: within 35); where cells are withheld they must not exceed it.
  3  The Total row's `total` equals Table 1 of the same edition for that year.
  4  Every row's `total` equals the same edition's Table 3 ("... by Region and
     Country of Birth: Fiscal Years ...") for the country in `name`. This is
     what catches a row printed against the wrong label. "All other countries"
     is left out (see above), and FY2012, which has no Table 3 spreadsheet.
  5  FY2012 only: second reading of the PDF against the "Table 10 NewAdj"
     workbook, wherever all three figures are printed.

The run also prints three comparisons with data/legal_countries.csv. They are
information, not checks:
  A  the site's "Not broken out by country" row next to Table 10's refugees and
     asylees + other. The site's row is 202 to 929 lower in every year except
     FY2008 and FY2009, where it is 1,080 and 2,298 higher. The run splits the
     gap in two: how far the yearly total moved (134 at most), and how far the
     site's cells for the four classes it breaks out are from Table 10's Total
     row for the same four. Nearly all of it is the second: the site's country
     cells, each rounded to 10, add up to more than the class totals, and in
     FY2007-2009 the special immigrants above pull the other way.
  B  how much of the two columns sits in printed country rows and how much in
     withheld cells.
  C  the four classes both files have, for Mexico, India, China, Cuba and the
     Philippines, and a count over every country.
"""
from __future__ import annotations

import csv
import re
import sys
from pathlib import Path

import pdfplumber

sys.path.insert(0, str(Path(__file__).resolve().parent))      # the other tool, also under `python -I`
from extract_lpr_classes_history import OUT, RAW, ROOT, WITHHELD, source_name, squash, table_rows  # noqa: E402

FIRST, LAST = 2005, 2024
ROUNDED_FROM = 2023                 # editions from 2023 on round every cell to the nearest 10

# fiscal year -> (file, zip members holding Table 10, Table 1 and Table 3 of that edition).
# From the 2022 edition one workbook holds every table, so there are no members.
EDITIONS = {
    2005: ("2005/LPR2005_0.zip", "table10.xls", "table01.xls", "table03.xls"),
    2006: ("2006/LPR2006_0.zip", "Table 10d.xls", "Table 01.xls", "Table 03D.xls"),
    2007: ("2007/LPR2007_0.zip", "Table 10D.xls", "Table 01.xls", "Table 03D.xls"),
    2008: ("2008/LPR2008_0.zip", "Table 10D.xls", "Table 01.xls", "Table 03D.xls"),
    2009: ("2009/LPR2009_0.zip", "table10d.xls", "table01.xls", "table03d.xls"),
    2010: ("2010/LPR2010_0.zip", "table10d.xlsx", "table01.xls", "table3d.xlsx"),
    2011: ("2011/LPR2011_0.zip", "table10d.xls", "table1.xls", "table3d.xls"),
    2013: ("2013/LPR_2013_0.zip", "2013_table10d.xls", "2013_table1.xls", "2013_table3d.xls"),
    2014: ("2014/YRBK_2014_LPR_Excel_Final_0.zip", "table10d.xls", "table1.xls", "table3d.xls"),
    2015: ("2015/YRBK_2015_LPR_Excel_Final_2.zip", "fy2015_table10d.xls", "fy2015_table1.xls", "fy2015_table3d.xls"),
    2016: ("2016/YRBK_2016_LPR_Excel_Final_0.zip", "fy2016_table10d.xls", "fy2016_table1.xls", "fy2016_table3d.xls"),
    2017: ("2017/YRBK_2017_LPR_Excel_Final.zip", "fy2017_table10d.xlsx", "fy2017_table1.xlsx", "fy2017_table3d.xlsx"),
    2018: ("2018/yrbk_2018_lpr_excel_final.zip", "fy2018_table10d.xlsx", "fy2018_table1.xlsx", "fy2018_table3d.xlsx"),
    2019: ("2019/yrbk_2019_lpr_excel_final.zip", "fy2019_table10d.xlsx", "fy2019_table1.xlsx", "fy2019_table3d.xlsx"),
    2020: ("2020/21_0920_plcy_2020_yrbk_lpr_excel_final.zip",
           "fy2020_table10d.xlsx", "fy2020_table1.xlsx", "fy2020_table3.xlsx"),
    2021: ("2021/2022_0405_plcy_lawful_permanent_residents_fy2021_excel_1.zip",
           "fy2021_table10d.xlsx", "fy2021_table1.xlsx", "fy2021_table3d.xlsx"),
    2022: ("2022/2023_0818_plcy_yearbook_lawful_permanent_residents_fy2022_0.xlsx", None, None, None),
    2023: ("2023/2024_0906_ohss_yearbook_lawful_permanent_residents_fy2023_0.xlsx", None, None, None),
    2024: ("2024/2026_0604_ohss_yearbook_lawful_permanent_residents_fy2024.xlsx", None, None, None),
}
# The 2012 edition: no spreadsheet of its tables in the archive. (printed yearbook, the
# workbook of Table 10 split into adjustments and new arrivals, used as a second reading)
PRINTED = {2012: ("2012/Yearbook_Immigration_Statistics_2012.pdf", "2012/fy2012_tables8-11newadj_d.xlsx")}

COLUMNS = ["total", "family_sponsored", "employment_based", "immediate_relatives", "diversity",
           "refugees_and_asylees", "other"]
CLASSES = COLUMNS[1:]
HEADINGS = {    # a column heading, letters only -> column of the CSV
    "total": "total",
    "familysponsoredpreferences": "family_sponsored",
    "employmentbasedpreferences": "employment_based",
    "immediaterelativesofuscitizens": "immediate_relatives",
    "diversity": "diversity",
    "refugeesandasylees": "refugees_and_asylees",
    "other": "other",
}
SECTIONS = ("REGION", "COUNTRY")
TOTAL, ALL_OTHER = "Total", "All other countries"
TITLE = "BY BROAD CLASS OF ADMISSION AND REGION AND COUNTRY OF BIRTH: FISCAL YEAR {}"
MARK = re.compile(r"\s*([0-9\u00b9\u00b2\u00b3])$")      # a footnote mark set against a name: "Korea1"

# A name as some edition prints it -> the spelling of data/legal_countries.csv.
# Names printed the same way in every edition and in the site's file (Burma,
# "China, People's Republic", "Korea, North", "Korea, South", ...) need no entry.
NAMES = {
    "Antigua-Barbuda": "Antigua and Barbuda",                       # to the 2015 edition
    "Bosnia-Herzegovina": "Bosnia and Herzegovina",                 # to 2015
    "British Virgin Islands": "Virgin Islands, British",            # to 2015
    "Cape Verde": "Cabo Verde",                                     # to 2015
    "Czech Republic": "Czechia",                                    # to 2015
    "Saint Kitts-Nevis": "Saint Kitts and Nevis",                   # to 2015
    "Slovak Republic": "Slovakia",                                  # to 2008
    "Swaziland": "Eswatini",                                        # to 2017
    "Eswatini (formerly Swaziland)": "Eswatini",                    # 2018, 2019
    "Macedonia": "North Macedonia",                                 # to 2018
    "North Macedonia (formerly Macedonia)": "North Macedonia",      # 2019
    "Netherlands Antilles": "Netherlands Antilles (former)",        # to 2013
    "Serbia and Montenegro": "Serbia and Montenegro (former)",      # to 2014
    "China, People\u2019s Republic": "China, People's Republic",    # the 2012 PDF's curly apostrophe
    "Cote d\u2019Ivoire": "Cote d'Ivoire",                          # the same
    "Soviet Union, former": "Soviet Union (former)",                # Table 3 of the 2006 edition only
}
# Printed in Table 10 in some year but absent from data/legal_countries.csv: kept
# under the printed name. "Korea" is North and South Korea together, FY2005-2008.
NOT_IN_SITE = {"Comoros", "French Guiana", "Guadeloupe", "Kiribati", "Korea", "Martinique", "Monaco", "Nauru",
               "Palau", "Saint Martin (French)", "Sao Tome and Principe", "Seychelles", "Solomon Islands"}
# Rows printed against the wrong label: fiscal year -> {label as printed: country
# the figures belong to}. See the docstring; CHECK 4 confirms each one.
MISLABELLED = {2023: {"Mali": "Maldives", "Malta": "Mali", "Marshall Islands": "Malta"}}

COMPARE_COUNTRIES = ["Mexico", "India", "China, People's Republic", "Cuba", "Philippines"]
NOT_BY_COUNTRY = "Not broken out by country"        # the residual row of data/legal_countries.csv
SITE_GROUPS = {     # `group` in data/legal_countries.csv -> the column here that counts the same people
    "Family-sponsored preferences": "family_sponsored",
    "Employment-based preferences": "employment_based",
    "Immediate relatives of citizens": "immediate_relatives",
    "Diversity lottery": "diversity",
}
SHARED = list(SITE_GROUPS.values())                 # the four classes both files break out by country


# --------------------------------------------------------------------------
# Reading the tables
# --------------------------------------------------------------------------

def heading_row(rows, where):
    for i, r in enumerate(rows):
        if r and r[0] is not None and squash(r[0]).lower() == "region and country of birth":
            return i
    raise SystemExit(f"FAIL: {where}: no 'Region and country of birth' heading row")


def column_keys(rows, top, bottom, first, where):
    """{column index: CSV column} for the seven columns from `first`, read from heading rows top..bottom."""
    out = {}
    for c in range(first, first + len(COLUMNS)):
        text = "".join(str(rows[i][c]) for i in range(top, bottom + 1) if rows[i][c] is not None)
        key = HEADINGS.get(re.sub(r"[^a-z]", "", text.lower()))
        if key is None or key in out.values():
            raise SystemExit(f"FAIL: {where}: unexpected column heading {text!r}")
        out[c] = key
    return out


def table_lines(rows, start, where):
    """
    The body of a region-and-country table after row `start`:
    ([(section, name without its footnote mark, mark, row)], [footnotes]).
    """
    lines, notes, section = [], [], None
    for r in rows[start + 1:]:
        if r[0] is None:
            if any(v is not None for v in r):
                raise SystemExit(f"FAIL: {where}: figures without a label: {r!r}")
            continue
        label = squash(r[0])
        if all(v is None for v in r[1:]):
            if label in SECTIONS and not notes:
                section = label
            elif section == "COUNTRY" and lines:
                notes.append(label)                     # the footnotes end the table
            else:
                raise SystemExit(f"FAIL: {where}: row without figures inside the table: {label!r}")
            continue
        if notes or section is None:
            raise SystemExit(f"FAIL: {where}: figures outside the REGION and COUNTRY blocks: {label!r}")
        m = MARK.search(label)
        lines.append((section, MARK.sub("", label), m.group(1) if m else "", r))
    return lines, notes


def symbols(notes):
    """What a table's own footnotes say its symbols mean."""
    meaning = {}
    for n in notes:
        if re.match(r"D\s+Data withheld to limit disclosure", n):
            meaning["D"] = WITHHELD
        if re.match(r"-\s+Represents zero", n):
            meaning["-"] = 0
    return meaning


def cell(v, meaning, where):
    """A printed cell: a count, or WITHHELD. Symbols mean only what the footnotes say."""
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        if v != int(v) or v < 0:
            raise SystemExit(f"FAIL: {where}: {v!r} is not a count")
        return int(v)
    s = "" if v is None else squash(v)
    if s in meaning:
        return meaning[s]
    if re.fullmatch(r"\d{1,3}(,\d{3})*", s):            # the PDF's text: "1,031,631"
        return int(s.replace(",", ""))
    raise SystemExit(f"FAIL: {where}: cell {v!r} is neither a count nor a symbol this table's footnotes explain")


def table10_sheet(fy, local_path, member):
    """Table 10 from a spreadsheet -> (source, [(section, name, mark, {column: raw cell})], footnotes)."""
    where = source_name(local_path, member)
    rows = table_rows(local_path, member, {"table10", "table10d"}, ["Table 10", TITLE.format(fy)])
    h = heading_row(rows, where)
    top = h
    while top > 0 and rows[top - 1][0] is None and any(v is not None for v in rows[top - 1]):
        top -= 1                                        # the 2005 edition's headings take three rows
    keys = column_keys(rows, top, h, 1, where)
    if any(v is not None for r in rows[h + 1:] for v in r[1 + len(COLUMNS):]):
        raise SystemExit(f"FAIL: {where}: cells to the right of the seven columns")
    lines, notes = table_lines(rows, h, where)
    return where, [(s, name, mark, {k: r[c] for c, k in keys.items()}) for s, name, mark, r in lines], notes


def table1_sheet(fy, local_path, member):
    """The fiscal year's total in Table 1 (year and number, four pairs to a row)."""
    where = source_name(local_path, member)
    rows = table_rows(local_path, member, {"table1"}, ["Table 1", f"RESIDENT STATUS: FISCAL YEARS 1820 TO {fy}"])
    found = []
    for r in rows:
        for year, number in zip(r[0::2], r[1::2]):
            if year is not None and re.fullmatch(rf"{fy}(\.0)?", squash(year)):
                found.append(number)
    if len(found) != 1 or not isinstance(found[0], (int, float)):
        raise SystemExit(f"FAIL: {where}: Table 1 has no single figure for {fy}: {found}")
    return int(found[0])


def table3_sheet(fy, local_path, member):
    """
    {(section, name): count, or None} for the fiscal year, from the same edition's Table 3.
    Table 3's footnotes are less careful than Table 10's (the 2010, 2013 and 2021
    editions print "D" without a footnote for it), and the table is only compared
    with, so a cell that is not a count or a footnoted dash is None here.
    """
    where = source_name(local_path, member)
    rows = table_rows(local_path, member, {"table3", "table3d"},
                      ["Table 3", "BY REGION AND COUNTRY OF BIRTH: FISCAL YEARS", f"TO {fy}"])
    h = heading_row(rows, where)
    cols = [c for c, v in enumerate(rows[h]) if c and v is not None and re.fullmatch(rf"{fy}(\.0)?", squash(v))]
    if len(cols) != 1:
        raise SystemExit(f"FAIL: {where}: Table 3 has no single column for {fy}")
    lines, notes = table_lines(rows, h, where)
    zero = {k for k, v in symbols(notes).items() if v == 0}
    out = {}
    for section, name, _, r in lines:
        key = (section, NAMES.get(name, name))
        if key in out:
            raise SystemExit(f"FAIL: {where}: Table 3 prints {key} twice")
        v = r[cols[0]]
        out[key] = cell(v, {}, where) if isinstance(v, (int, float)) else 0 if squash(v) in zero else None
    return out


# The printed yearbook. The four heading lines fix the order of the columns.
PDF_HEADING = ["Immediate", "Family- Employment- relatives Refugees", "sponsored based of U.S. and",
               "Region and country of birth Total preferences preferences citizens Diversity asylees Other"]
PDF_COLUMNS = ["total", "family_sponsored", "employment_based", "immediate_relatives", "diversity",
               "refugees_and_asylees", "other"]
PDF_VALUE = re.compile(r"\d{1,3}(,\d{3})*|D|-")
PDF_FURNITURE = re.compile(
    r"Table 10\.|PERSONS OBTAINING LEGAL PERMANENT RESIDENT STATUS BY BROAD CLASS OF ADMISSION AND REGION"
    r"|AND COUNTRY OF BIRTH: FISCAL YEAR \d{4}( \S Continued)?|See footnotes at end of table\."
    r"|(\d+ )?Office of Immigration Statistics( \d+)?")


def table10_pdf(fy, pdf_path):
    """Table 10 and the Table 1 total from the text of a printed yearbook -> (source, lines, footnotes, total)."""
    pages, table1 = [], None
    with pdfplumber.open(RAW / pdf_path) as pdf:
        for page in pdf.pages:
            text = page.extract_text() or ""
            flat = squash(text)
            if flat.startswith("Table 1. ") and f"FISCAL YEARS 1820 TO {fy}" in flat:
                table1 = flat
            elif flat.startswith("Table 10. ") and TITLE.format(fy) in flat:
                pages.append(text)
            elif pages:
                break
    if not pages or table1 is None:
        raise SystemExit(f"FAIL: {pdf_path}: Table 10 or Table 1 for {fy} not found in the text")
    lines, notes, section = [], [], None
    for text in pages:
        page_lines = [squash(l) for l in text.splitlines()]
        if [l for l in page_lines if l in PDF_HEADING] != PDF_HEADING:
            raise SystemExit(f"FAIL: {pdf_path}: Table 10 column headings are not the ones expected")
        for line in page_lines:
            tokens = line.split()
            if len(tokens) > len(PDF_COLUMNS) and all(PDF_VALUE.fullmatch(t) for t in tokens[-len(PDF_COLUMNS):]):
                label = re.sub(r"[ .]+$", "", " ".join(tokens[:-len(PDF_COLUMNS)]))     # dot leaders
                if notes or section is None or not label:
                    raise SystemExit(f"FAIL: {pdf_path}: table line out of place: {line!r}")
                m = MARK.search(label)
                lines.append((section, MARK.sub("", label), m.group(1) if m else "",
                              dict(zip(PDF_COLUMNS, tokens[-len(PDF_COLUMNS):]))))
            elif line in SECTIONS and not notes:
                section = line
            elif line in PDF_HEADING or PDF_FURNITURE.fullmatch(line):
                continue
            elif section == "COUNTRY" and lines:
                notes.append(line)                      # footnotes; a table line after them stops the run
            else:
                raise SystemExit(f"FAIL: {pdf_path}: unexpected line on a Table 10 page: {line!r}")
    found = re.findall(rf"\b{fy}[ .]+(\d[\d,]*)", table1)
    if len(found) != 1:
        raise SystemExit(f"FAIL: {pdf_path}: Table 1 has no single figure for {fy}: {found}")
    return pdf_path, lines, notes, int(found[0].replace(",", ""))


def new_adj_sheet(fy, local_path):
    """{(section, name): (adjustments {column: cell}, new arrivals {column: cell})} from a Table 10 NewAdj sheet."""
    rows = table_rows(local_path, None, {"table10newadj"},
                      ["BY TYPE AND BROAD CLASS OF ADMISSION AND REGION AND COUNTRY OF BIRTH", f"FISCAL YEAR {fy}"])
    h = heading_row(rows, local_path)
    n = len(COLUMNS)
    if squash(rows[h][1]) != "Adjustments of status" or squash(rows[h][1 + n]) != "New arrivals":
        raise SystemExit(f"FAIL: {local_path}: adjustments and new arrivals are not where expected")
    adjustments = column_keys(rows, h + 1, h + 1, 1, local_path)
    arrivals = column_keys(rows, h + 1, h + 1, 1 + n, local_path)
    lines, notes = table_lines(rows, h + 1, local_path)
    meaning, out = symbols(notes), {}
    for section, name, _, r in lines:
        where = f"{local_path} ({name})"
        out[section, NAMES.get(name, name)] = ({k: cell(r[c], meaning, where) for c, k in adjustments.items()},
                                               {k: cell(r[c], meaning, where) for c, k in arrivals.items()})
    return out


def site_names():
    """
    The site's files: their countries and regions, {(fiscal year, country, column
    here): (sum of the country's rows in that group, number of rows)}, and the
    residual row by fiscal year.
    """
    countries, sums, residual = set(), {}, {}
    with open(ROOT / "data" / "legal_countries.csv", newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            fy, n = int(r["fiscal_year"]), int(r["green_cards"])
            countries.add(r["country"])
            if r["country"] == NOT_BY_COUNTRY:
                residual[fy] = residual.get(fy, 0) + n
            else:
                key = (fy, r["country"], SITE_GROUPS[r["group"]])
                had = sums.get(key, (0, 0))
                sums[key] = (had[0] + n, had[1] + 1)
    with open(ROOT / "data" / "legal_regions.csv", newline="", encoding="utf-8") as f:
        regions = {r["region"] for r in csv.DictReader(f)}
    return countries, regions, sums, residual


def read_edition(fy, site_countries, site_regions):
    """One fiscal year: its rows for the CSV and what the checks need."""
    if fy in EDITIONS:
        local_path, m10, m1, m3 = EDITIONS[fy]
        source, raw, notes = table10_sheet(fy, local_path, m10)
        table1 = table1_sheet(fy, local_path, m1)
        table3 = table3_sheet(fy, local_path, m3)
    else:
        source, raw, notes, table1 = table10_pdf(fy, PRINTED[fy][0])
        table3 = None
    meaning = symbols(notes)
    rounded = any(re.search(r"round(ed)? .*nearest (ten|10)", n) for n in notes)
    if rounded != (fy >= ROUNDED_FROM):
        raise SystemExit(f"FAIL: {source}: footnotes say rounded={rounded}, expected the opposite for {fy}")
    relabel = dict(MISLABELLED.get(fy, {}))
    rows = []
    for section, printed, mark, cells in raw:
        if mark and not any(n.startswith(mark) for n in notes):
            raise SystemExit(f"FAIL: {source}: {printed!r} carries footnote mark {mark!r} but no footnote has it")
        values = {k: cell(cells[k], meaning, f"{source} ({printed})") for k in COLUMNS}
        if rounded and any(v == WITHHELD or v % 10 for v in values.values()):
            raise SystemExit(f"FAIL: {source}: {printed!r} has a cell that is not a multiple of 10")
        name = NAMES.get(printed, printed)
        if section == "COUNTRY" and printed in relabel:
            name = relabel.pop(printed)
        known = site_regions if section == "REGION" else site_countries | NOT_IN_SITE
        if name != TOTAL and name not in known:
            raise SystemExit(f"FAIL: {source}: {section} name {printed!r} is not in the site's file; "
                             f"add it to NAMES or NOT_IN_SITE")
        rows.append({"fiscal_year": fy, "section": section, "name_printed": printed, "name": name, **values,
                     "edition": fy, "source_file": source})
    if relabel:
        raise SystemExit(f"FAIL: {source}: MISLABELLED names rows that are not printed: {sorted(relabel)}")
    for section in SECTIONS:
        mine = [r["name"] for r in rows if r["section"] == section]
        if not mine or mine[0] != TOTAL or mine.count(TOTAL) != 1 or len(set(mine)) != len(mine):
            raise SystemExit(f"FAIL: {source}: {section} block must open with one Total row and name no place twice")
    return {"source": source, "rows": rows, "rounded": rounded, "table1": table1, "table3": table3,
            "symbols": sorted(meaning)}


# --------------------------------------------------------------------------
# Checks
# --------------------------------------------------------------------------

def block(edition, section):
    """(the Total row, the other rows) of one block."""
    rows = [r for r in edition["rows"] if r["section"] == section]
    return rows[0], rows[1:]


def printed_sum(rows, column):
    """(sum of the printed cells, number of withheld cells) of a column."""
    values = [r[column] for r in rows]
    return sum(v for v in values if v != WITHHELD), values.count(WITHHELD)


def check_blocks(editions, failures):
    print("\nCHECK 1  REGION rows and COUNTRY rows add up to their printed Total row, column by column")
    print("         (people in withheld cells = Total row minus printed country rows / number of withheld cells;")
    print("          FY2023 on nothing is withheld and the figure is the rounding gap, allowed 5 per cell)")
    print(f"  {'FY':<6}{'rows':>9}  " + "".join(f"{c[:13]:>15}" for c in COLUMNS))
    for fy, e in sorted(editions.items()):
        totals = {}
        for section in SECTIONS:
            total, body = block(e, section)
            totals[section] = [total[c] for c in COLUMNS]
            if WITHHELD in totals[section]:
                failures.append(f"FY{fy} {section}: the Total row has a withheld cell")
                continue
            gaps = []
            for c in COLUMNS:
                known, withheld = printed_sum(body, c)
                gap = total[c] - known
                if e["rounded"]:
                    ok = abs(gap) <= 5 * (len(body) + 1)
                else:
                    ok = gap == 0 if not withheld else gap >= 0
                if not ok:
                    failures.append(f"FY{fy} {section} {c}: Total row {total[c]:,}, printed rows add to {known:,} "
                                    f"with {withheld} withheld")
                gaps.append(f"{gap:,}/{withheld}" if withheld or e["rounded"] else ("exact" if gap == 0 else f"{gap:+,}"))
            print(f"  {fy:<6}{section[:1] + ' ' + str(len(body)):>9}  " + "".join(f"{g:>15}" for g in gaps))
        if totals["REGION"] != totals["COUNTRY"]:
            failures.append(f"FY{fy}: the REGION and COUNTRY Total rows differ")
    print("  R = REGION block, C = COUNTRY block, with the number of rows under the Total row. "
          "The two Total rows of each year are identical.")


def check_rows(editions, failures):
    print("\nCHECK 2  the six classes add up to `total` in every row with no withheld cell")
    for fy, e in sorted(editions.items()):
        complete = partial = worst = 0
        single = []
        for r in e["rows"]:
            parts = [r[c] for c in CLASSES]
            withheld = parts.count(WITHHELD)
            if r["total"] == WITHHELD:
                partial += 1
                continue
            gap = r["total"] - sum(v for v in parts if v != WITHHELD)
            if withheld:
                partial += 1
                if gap < 0:
                    failures.append(f"FY{fy} {r['name_printed']}: printed classes exceed the total by {-gap}")
                if withheld == 1:
                    single.append(f"{r['name_printed']} ({gap})")
                continue
            complete += 1
            worst = max(worst, abs(gap))
            if abs(gap) > (5 * (len(CLASSES) + 1) if e["rounded"] else 0):
                failures.append(f"FY{fy} {r['section']} {r['name_printed']}: classes add to "
                                f"{r['total'] - gap:,}, total is {r['total']:,}")
        print(f"  {fy}: {complete} rows complete, " + (f"largest gap {worst} (allowed 35)" if e["rounded"] else
              "all exact") + f"; {partial} rows with withheld cells, none over its total"
              + (f"; one withheld cell alone in its row, recoverable but left empty: {', '.join(single)}"
                 if single else ""))


def check_table1(editions, failures):
    print("\nCHECK 3  the Total row equals Table 1 of the same edition")
    line = []
    for fy, e in sorted(editions.items()):
        total = block(e, "REGION")[0]["total"]
        if total != e["table1"]:
            failures.append(f"FY{fy}: Table 10 total {total:,}, Table 1 of the same edition {e['table1']:,}")
        line.append(f"{fy}: {total:,} {'=' if total == e['table1'] else '!='} {e['table1']:,}")
    for i in range(0, len(line), 4):
        print("  " + "    ".join(line[i:i + 4]))
    print(f"  Table 1 is read from the same spreadsheet edition; for FY{', '.join(map(str, PRINTED))} "
          f"from the same PDF as Table 10.")


def check_table3(editions, failures):
    print("\nCHECK 4  every row's total against the same edition's Table 3, by the country in `name`")
    for fy, e in sorted(editions.items()):
        if e["table3"] is None:
            print(f"  {fy}: no Table 3 spreadsheet in the archive; see CHECK 5")
            continue
        same, notes = 0, []
        for r in e["rows"]:
            if r["name"] == ALL_OTHER:
                continue
            other = e["table3"].get((r["section"], r["name"]))
            if other is None or other != r["total"]:
                failures.append(f"FY{fy} {r['section']} {r['name_printed']} (as {r['name']}): Table 10 total "
                                f"{r['total']}, Table 3 {other}")
                continue
            same += 1
            if r["name"] != NAMES.get(r["name_printed"], r["name_printed"]):
                under_label = e["table3"].get((r["section"], r["name_printed"]))
                notes.append(f"printed as {r['name_printed']} {r['total']:,} = Table 3 {r['name']} {other:,} "
                             f"(Table 3 {r['name_printed']}: {under_label})")
                if under_label == r["total"]:
                    failures.append(f"FY{fy}: {r['name_printed']} matches Table 3 under its printed label too; "
                                    f"MISLABELLED is not proven")
        print(f"  {fy}: {same} rows equal" + ("; MISLABELLED rows: " + "; ".join(notes) if notes else ""))
    print(f"  '{ALL_OTHER}' is not compared: Table 3 lists by name small countries that Table 10 folds into it.")


def check_second_reading(editions, failures):
    for fy, (pdf_path, workbook) in sorted(PRINTED.items()):
        print(f"\nCHECK 5  FY{fy} second reading: {pdf_path} against adjustments + new arrivals in {workbook}")
        parts = new_adj_sheet(fy, workbook)
        same = different = unprinted = 0
        missing = []
        for r in editions[fy]["rows"]:
            if r["name"] == ALL_OTHER:
                continue                                # the split table folds a different set of small countries
            if (r["section"], r["name"]) not in parts:
                missing.append(r["name_printed"])
                continue
            adjustments, arrivals = parts[r["section"], r["name"]]
            for c in COLUMNS:
                if WITHHELD in (r[c], adjustments[c], arrivals[c]):
                    unprinted += 1
                elif r[c] == adjustments[c] + arrivals[c]:
                    same += 1
                else:
                    different += 1
                    failures.append(f"FY{fy} {r['name_printed']} {c}: PDF {r[c]:,}, workbook "
                                    f"{adjustments[c]:,} + {arrivals[c]:,}")
        print(f"  {same} figures equal, {different} different; {unprinted} not comparable (one of the three is "
              f"withheld); rows absent from the split table, which folds countries with under 10 adjustments and "
              f"under 10 new arrivals into '{ALL_OTHER}': {', '.join(missing) or 'none'}")
        if not same:
            failures.append(f"FY{fy}: no figure could be compared with {workbook}")


# --------------------------------------------------------------------------
# Reports (information, not checks)
# --------------------------------------------------------------------------

def report_names(editions, site_countries):
    print("\nNAMES    printed name -> name used (fiscal years)")
    seen, unmatched, in_table = {}, {}, set()
    for fy, e in sorted(editions.items()):
        for r in e["rows"]:
            if r["section"] != "COUNTRY":
                continue
            in_table.add(r["name"])
            if r["name"] != r["name_printed"]:
                seen.setdefault((r["name_printed"], r["name"]), []).append(fy)
            if r["name"] not in site_countries and r["name"] != TOTAL:
                unmatched.setdefault(r["name"], []).append(fy)
    for (printed, name), years in sorted(seen.items(), key=lambda kv: (kv[1][0], kv[0])):
        print(f"  {printed:<38} -> {name:<32} {span(years)}")
    print("  printed in Table 10, not in data/legal_countries.csv (kept under the printed name):")
    for name, years in sorted(unmatched.items()):
        print(f"    {name:<36} {span(years)}")
    print("  in data/legal_countries.csv, never printed in Table 10: "
          + (", ".join(sorted(site_countries - in_table)) or "none"))


def span(years):
    """2005-2008, 2012 for a list of years."""
    out, start = [], None
    for y in sorted(years):
        if start is None:
            start = last = y
        elif y == last + 1:
            last = y
        else:
            out.append(str(start) if start == last else f"{start}-{last}")
            start = last = y
    out.append(str(start) if start == last else f"{start}-{last}")
    return ", ".join(out)


def report_comparisons(editions, sums, residual):
    site_classes = {}
    for (fy, _, _), (n, _) in sums.items():
        site_classes[fy] = site_classes.get(fy, 0) + n
    print(f"\nCOMPARISON A  the site's '{NOT_BY_COUNTRY}' row (the newest Table 1 total minus every cell of the")
    print("              country workbook) next to Table 10's Total row, refugees and asylees + other.")
    print("              The gap has two parts: the yearly total as the site has it minus this edition's, and the")
    print("              site's cells for the four classes it breaks out minus Table 10's Total row for the same")
    print("              four (gap = first - second; FY2023 on, give or take the rounding of the Total row).")
    print(f"  {'FY':<6}{'site row':>10}{'T10 ref+asy':>13}{'T10 other':>11}{'T10 both':>11}{'site - T10':>12}"
          f"{'total moved':>13}{'4 classes: site - T10':>23}")
    for fy, e in sorted(editions.items()):
        total = block(e, "COUNTRY")[0]
        both = total["refugees_and_asylees"] + total["other"]
        if fy not in residual:
            print(f"  {fy:<6}{'(no such row in the site file)':>34}{both:>11,}")
            continue
        site = residual[fy]
        print(f"  {fy:<6}{site:>10,}{total['refugees_and_asylees']:>13,}{total['other']:>11,}{both:>11,}"
              f"{site - both:>+12,}{site + site_classes[fy] - total['total']:>+13,}"
              f"{site_classes[fy] - sum(total[c] for c in SHARED):>+23,}")

    print("\nCOMPARISON B  where Table 10's two columns sit in the COUNTRY block: in printed rows, or in withheld")
    print("              cells (Total row minus printed rows; FY2023 on that gap is rounding, nothing is withheld)")
    print(f"  {'':<6}{'refugees and asylees':-^60}  {'other':-^60}")
    heads = f"{'Total row':>10}{'countries':>11}{'All oth.':>9}{'Unknown':>8}{'withheld':>10}{'cells':>6}{'%':>6}"
    print(f"  {'FY':<6}{heads}  {heads}")
    for fy, e in sorted(editions.items()):
        total, body = block(e, "COUNTRY")
        line = f"  {fy:<6}"
        for c in ("refugees_and_asylees", "other"):
            known, withheld = printed_sum(body, c)
            special = {n: next((r[c] for r in body if r["name"] == n), 0) for n in (ALL_OTHER, "Unknown")}
            shown = {n: ("D" if v == WITHHELD else f"{v:,}") for n, v in special.items()}
            named = known - sum(v for v in special.values() if v != WITHHELD)
            gap = total[c] - known
            line += (f"{total[c]:>10,}{named:>11,}{shown[ALL_OTHER]:>9}{shown['Unknown']:>8}{gap:>10,}{withheld:>6}"
                     f"{100 * gap / total[c]:>6.1f}  ")
        print(line.rstrip())
    print("  countries = printed rows other than 'All other countries' and 'Unknown'; % = withheld share of the Total row")

    print("\nCOMPARISON C  Table 10 family + employment + immediate relatives + diversity (each year's own edition)")
    print("              next to the sum of the country's rows in data/legal_countries.csv (DHS's later workbook,")
    print("              every cell rounded to 10); difference = site minus Table 10")
    print(f"  {'FY':<6}" + "".join(f"{n.split(',')[0]:^27}" for n in COMPARE_COUNTRIES))
    print(f"  {'':<6}" + "".join(f"{'T10':>9}{'site':>9}{'diff':>8} " for _ in COMPARE_COUNTRIES))
    flagged = False
    for fy, e in sorted(editions.items()):
        line = f"  {fy:<6}"
        for name in COMPARE_COUNTRIES:
            row = next(r for r in e["rows"] if r["section"] == "COUNTRY" and r["name"] == name)
            parts = [row[c] for c in SHARED]
            table = sum(v for v in parts if v != WITHHELD)
            star = "*" if WITHHELD in parts else " "
            flagged = flagged or WITHHELD in parts
            site = sum(sums.get((fy, name, c), (0, 0))[0] for c in SHARED)
            line += f"{table:>8,}{star}{site:>9,}{site - table:>+8,} "
        print(line.rstrip())
    if flagged:
        print("  * one of the four Table 10 cells is withheld; the figure is the sum of the others")

    # The same comparison for every country, class by class. The site's figure is a
    # sum of workbook cells each rounded to 10, so 5 per cell is rounding and no more.
    compared = within = 0
    apart = []
    for fy, e in sorted(editions.items()):
        for r in e["rows"]:
            if r["section"] != "COUNTRY" or r["name"] in (TOTAL, ALL_OTHER):
                continue
            for c in SHARED:
                if r[c] == WITHHELD or (fy, r["name"], c) not in sums:
                    continue
                site, cells = sums[fy, r["name"], c]
                compared += 1
                if abs(site - r[c]) <= 5 * (cells + e["rounded"]):
                    within += 1
                elif abs(site - r[c]) > 50:
                    apart.append(f"FY{fy} {r['name']} {c}: Table 10 {r[c]:,}, site {site:,}")
    print(f"  every country and class printed in both files ('{ALL_OTHER}' aside): {compared:,} figures; "
          f"{within:,} within the site's rounding (5 per workbook cell); {compared - within:,} beyond it, of which "
          f"more than 50 apart: " + ("; ".join(apart) or "none"))


def write_csv(path, rows, columns):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=columns, lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: ("" if v == WITHHELD else v) for k, v in r.items()})
    print(f"wrote {path.relative_to(ROOT).as_posix()}: {len(rows)} rows")


def main():
    failures = []
    site_countries, site_regions, sums, residual = site_names()
    editions = {}
    print("EDITIONS  one fiscal year per edition; symbols are those the table's own footnotes explain")
    for fy in range(FIRST, LAST + 1):
        if fy not in EDITIONS and fy not in PRINTED:
            failures.append(f"FY{fy}: the archive has no edition with Table 10")
            continue
        e = editions[fy] = read_edition(fy, site_countries, site_regions)
        cells = [r[c] for r in e["rows"] for c in COLUMNS]
        print(f"  FY{fy}: {sum(r['section'] == 'REGION' for r in e['rows'])} region + "
              f"{sum(r['section'] == 'COUNTRY' for r in e['rows'])} country rows; "
              f"withheld {cells.count(WITHHELD)}, zero {cells.count(0)}; "
              f"symbols {' '.join(e['symbols']) or 'none'}{', rounded to 10' if e['rounded'] else ''}; {e['source']}")
    check_blocks(editions, failures)
    check_rows(editions, failures)
    check_table1(editions, failures)
    check_table3(editions, failures)
    check_second_reading(editions, failures)
    report_names(editions, site_countries)
    report_comparisons(editions, sums, residual)

    if failures:
        print(f"\nFAILED: {len(failures)} problem(s); nothing written")
        for f in failures[:40]:
            print("  " + f)
        return 1
    print("\nall checks passed")
    rows = [r for _, e in sorted(editions.items()) for r in e["rows"]]
    write_csv(OUT / "green_cards_by_country_broad_class.csv", rows,
              ["fiscal_year", "section", "name_printed", "name", *COLUMNS, "edition", "source_file"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
