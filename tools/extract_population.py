"""U.S. population on July 1 of every year since 1820, from Census Bureau files.

One-time reader (rerun when a newer vintage of the national estimates is added
to the archive). It reads files already held, byte for byte, under
data/raw/census_migration and listed in data/catalog/census_population_manifest_*.csv
and census_migration_manifest_*.csv, and writes data/history/us_population.csv:

    year, population, basis, source_file

Nothing is downloaded. The file is written only if every check passes.

Where each year comes from
    1820-1899  Historical Statistics of the United States, Colonial Times to
               1970 (Census Bureau, 1975), chapter A, series A 7, "Annual
               Population Estimates for the United States: 1790 to 1970", total
               resident population in thousands as of July 1. The PDF is a scan
               whose text layer drops digits, so the 80 figures were read from
               the page image (page 8 of the PDF) and are typed in below.
               Between censuses the Bureau's series rises by an almost constant
               amount each year; check 1 uses that to catch a misread digit.
    1900-1989  "Historical National Population Estimates: July 1, 1900 to July
               1, 1999" (popclockest.txt).
    1990-1999  Intercensal estimates, the "All Age" row for July 1 of each year
               in us-est90int-07.csv. (popclockest.txt also prints the 1990s,
               but as estimates carried forward from the 1990 census; the 2000
               census counted about 6.8 million more people than those implied,
               so they would put a false 3.5% jump at 2000.)
    2000-2009  Intercensal estimates, the July row of us-est00int-tot.csv.
    2010-2019  Intercensal estimates, nst-est2020int-pop.xlsx, United States row.
    2020 on    The newest NST-EST20nn-ALLDATA.csv held (United States row).
Intercensal estimates are the Bureau's revision of a decade once the census at
its end is known, so the series does not jump at a census year.

What "population" means changes, as the Bureau's own notes say (column basis):
    1820-1949  resident population of the states of the time; Alaska and Hawaii
               are not included before 1950. 1820-1929 are rounded to thousands.
    1940-1979  resident population plus Armed Forces overseas.
    1980 on    resident population.

Usage:  python tools/extract_population.py
"""
import csv, re, sys, pathlib

import openpyxl

ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw" / "census_migration"
OUT = ROOT / "data" / "history" / "us_population.csv"

HIST_STATS = "library/publications/1975/compendia/hist_stats_colonial-1970/hist_stats_colonial-1970p1-chA.pdf"
POPCLOCK = "programs-surveys/popest/tables/1900-1980/national/totals/popclockest.txt"
INTERCENSAL = "programs-surveys/popest/datasets/2000-2010/intercensal/national/us-est00int-tot.csv"
INTERCENSAL_90 = "programs-surveys/popest/tables/1990-2000/intercensal/national/us-est90int-07.csv"
INTERCENSAL_10 = "programs-surveys/popest/tables/2010-2020/intercensal/national/nst-est2020int-pop.xlsx"

# Series A 7, thousands, as printed. Read from the page image, newest year first
# in each printed block of five.
A7 = {
    1899: 74799, 1898: 73494, 1897: 72189, 1896: 70885, 1895: 69580,
    1894: 68275, 1893: 66970, 1892: 65666, 1891: 64361, 1890: 63056,
    1889: 61775, 1888: 60496, 1887: 59217, 1886: 57938, 1885: 56658,
    1884: 55379, 1883: 54100, 1882: 52821, 1881: 51542, 1880: 50262,
    1879: 49208, 1878: 48174, 1877: 47141, 1876: 46107, 1875: 45073,
    1874: 44040, 1873: 43006, 1872: 41972, 1871: 40938, 1870: 39905,
    1869: 39051, 1868: 38213, 1867: 37376, 1866: 36538, 1865: 35701,
    1864: 34863, 1863: 34026, 1862: 33188, 1861: 32351, 1860: 31513,
    1859: 30687, 1858: 29862, 1857: 29037, 1856: 28212, 1855: 27386,
    1854: 26561, 1853: 25736, 1852: 24911, 1851: 24086, 1850: 23261,
    1849: 22631, 1848: 22018, 1847: 21406, 1846: 20794, 1845: 20182,
    1844: 19569, 1843: 18957, 1842: 18346, 1841: 17733, 1840: 17120,
    1839: 16684, 1838: 16264, 1837: 15843, 1836: 15423, 1835: 15003,
    1834: 14582, 1833: 14162, 1832: 13742, 1831: 13321, 1830: 12901,
    1829: 12565, 1828: 12237, 1827: 11909, 1826: 11580, 1825: 11252,
    1824: 10924, 1823: 10596, 1822: 10268, 1821: 9939, 1820: 9618,
}
# The decennial census counts printed on the same page (series A 2; the 1870
# figure is the one revised for the undercount in the South), used only to
# check the reading: each July 1 estimate of a census year must sit close to
# the count taken that year.
CENSUS = {1820: 9638453, 1830: 12866020, 1840: 17069453, 1850: 23191876, 1860: 31443321,
          1870: 39818449, 1880: 50155783, 1890: 62947714}


def fail(msg):
    sys.exit("FAIL: " + msg)


def need(rel):
    p = RAW / rel
    if not p.is_file():
        fail(f"{rel} is not in data/raw/census_migration")
    return p


def basis(year):
    if year < 1940:
        return "resident, without Alaska and Hawaii" + (", rounded to thousands" if year < 1930 else "")
    if year < 1950:
        return "resident plus Armed Forces overseas, without Alaska and Hawaii"
    if year < 1980:
        return "resident plus Armed Forces overseas"
    return "resident"


def read_popclock():
    out = {}
    for line in need(POPCLOCK).read_text(encoding="latin-1").splitlines():
        m = re.match(r"\s*July 1, (\d{4})\s+([\d,]+)\s", line)
        if m:
            out[int(m.group(1))] = int(m.group(2).replace(",", ""))
    if sorted(out) != list(range(1900, 2000)):
        fail(f"popclockest.txt: expected every year 1900-1999, found {len(out)} years")
    return out


def read_intercensal():
    out = {}
    with open(need(INTERCENSAL), encoding="latin-1", newline="") as f:
        for r in csv.DictReader(f):
            if r["MONTH"].strip() == "7":
                out[int(r["YEAR"])] = int(r["TOT_POP"])
    if sorted(out) != list(range(2000, 2011)):
        fail(f"us-est00int-tot.csv: expected a July row for 2000-2010, found {sorted(out)}")
    return out


def read_intercensal_90():
    out = {}
    with open(need(INTERCENSAL_90), encoding="latin-1", newline="") as f:
        for r in csv.reader(f):
            m = re.fullmatch(r"July 1, (\d{4})", r[0].strip()) if len(r) >= 3 else None
            if m and r[1].strip() == "All Age":
                out[int(m.group(1))] = int(r[2])
    if sorted(out) != list(range(1990, 2000)):
        fail(f"us-est90int-07.csv: expected an All Age row for July 1 of 1990-1999, found {sorted(out)}")
    return out


def read_intercensal_10():
    ws = openpyxl.load_workbook(need(INTERCENSAL_10), read_only=True).worksheets[0]
    rows = [list(r) for r in ws.iter_rows(values_only=True)]
    us = [r for r in rows if r and r[0] == "United States"]
    head = [r for r in rows if r and 2010 in r and 2019 in r]
    if len(us) != 1 or len(head) != 1:
        fail("nst-est2020int-pop.xlsx: expected one United States row and one row of years")
    out = {int(y): int(us[0][i]) for i, y in enumerate(head[0]) if isinstance(y, (int, float)) and 2010 <= y <= 2019}
    if sorted(out) != list(range(2010, 2020)):
        fail(f"nst-est2020int-pop.xlsx: expected July 1 estimates for 2010-2019, found {sorted(out)}")
    return out


def read_nst(path):
    """The United States row of a national/state totals file: {year: estimate}."""
    with open(path, encoding="latin-1", newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["NAME"].strip() == "United States"]
    if len(rows) != 1:
        fail(f"{path.name}: expected one United States row, found {len(rows)}")
    return {int(k[-4:]): int(v) for k, v in rows[0].items() if re.fullmatch(r"POPESTIMATE\d{4}", k)}


def newest_vintage():
    files = {}
    for p in (RAW / "programs-surveys" / "popest" / "datasets").glob("2020-20*/state/totals/NST-EST20*-ALLDATA.csv"):
        files[int(re.search(r"NST-EST(20\d\d)", p.name, re.I).group(1))] = p
    if not files:
        fail("no NST-EST20nn-ALLDATA.csv under popest/datasets/2020-20nn/state/totals")
    return files[max(files)]


def main():
    need(HIST_STATS)        # the source of A7 must be in the archive it is cited from
    rows = {y: (v * 1000, HIST_STATS) for y, v in A7.items()}
    clock = read_popclock()
    rows.update({y: (v, POPCLOCK) for y, v in clock.items() if y < 1990})
    rows.update({y: (v, INTERCENSAL_90) for y, v in read_intercensal_90().items()})
    inter = read_intercensal()
    rows.update({y: (inter[y], INTERCENSAL) for y in range(2000, 2010)})
    inter10 = read_intercensal_10()
    rows.update({y: (v, INTERCENSAL_10) for y, v in inter10.items()})
    newest = newest_vintage()
    rel = newest.relative_to(RAW).as_posix()
    latest = read_nst(newest)
    rows.update({y: (v, rel) for y, v in latest.items() if y >= 2020})
    years = sorted(rows)

    problems = []
    if years != list(range(1820, years[-1] + 1)):
        problems.append("years are not consecutive from 1820")
    # 1. The typed figures: within a decade the Bureau's estimates rise by an
    #    almost constant step, so a misread digit shows as a jump in the step.
    #    The step changes at each census (years ending in 0 and 1), and once
    #    more at 1822 because the 1820 census was taken in August, after July 1.
    for y in range(1822, 1900):
        step, before = A7[y] - A7[y - 1], A7[y - 1] - A7[y - 2]
        if y % 10 not in (0, 1) and y != 1822 and abs(step - before) > 2:
            problems.append(f"series A 7: the yearly step changes from {before} to {step} thousand at {y}")
    for y, count in CENSUS.items():
        if abs(A7[y] * 1000 - count) / count > 0.006:
            problems.append(f"series A 7 for {y} ({A7[y]:,} thousand) is not near that year's census count {count:,}")
    # 2. Where two sources overlap they must tell the same story.
    if abs(rows[1900][0] - (A7[1899] + (A7[1899] - A7[1898])) * 1000) > 25_000:
        problems.append("1899 (series A 7) to 1900 (popclockest) is not a normal year's growth")
    for a, b, what in ((clock[1990], rows[1990][0], "1990: popclockest and the 1990s intercensal file"),
                       (inter[2010], inter10[2010], "2010: the 2000s and 2010s intercensal files")):
        if abs(a - b) / b > 0.002:
            problems.append(f"{what} differ by more than 0.2%: {a:,} and {b:,}")
    # 3. No year may move by more than 3.7% (the largest real moves are 3.6%,
    #    in the first year after the 1840 and 1850 censuses), and none may fall
    #    by more than 0.5% (the only fall is 1918).
    for y in years[1:]:
        change = rows[y][0] / rows[y - 1][0] - 1
        if not -0.005 < change < 0.037:
            problems.append(f"{y - 1} to {y}: population changes by {change:+.2%}")
    if problems:
        for p in problems:
            print("FAIL:", p)
        sys.exit(1)

    with open(OUT, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["year", "population", "basis", "source_file"])
        for y in years:
            w.writerow([y, rows[y][0], basis(y), rows[y][1]])
    print(f"wrote {OUT.relative_to(ROOT).as_posix()}: {years[0]}-{years[-1]}, {len(years)} rows; "
          f"{rows[years[0]][0]:,} to {rows[years[-1]][0]:,}; all checks passed")


if __name__ == "__main__":
    main()
