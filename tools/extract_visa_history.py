"""Extract State's final action date histories, FY1992 to FY2023.

Usage:  python tools/extract_visa_history.py

A one-time extraction, like the other tools/extract_* scripts: not part of the
daily pipeline. It needs pdfplumber, which is not a pipeline dependency.

The State Department publishes eleven PDFs that list, month by month since
October 1991, the final action date of each preference category: one family
and one employment file for each of Worldwide (non-oversubscribed countries),
China, India, Mexico and the Philippines, plus one for Afghan and Iraqi
translators (SI). They are held verbatim in
data/raw/state_visas/content/dam/visas/. State's site carries no monthly
Visa Bulletin older than December 2001, so these files are the only official
source held for October 1991 to November 2001.

Writes data/history/visa_final_action_history.csv: one row per month,
category and chargeability area. value is the cell as printed (a date such as
1-Jan-89, C for current, U for unavailable); cutoff_date is the date in ISO
form. A "-" in the PDF means the category was not listed in that month's
bulletin; those cells are left out. Where a printed date would fall after the
bulletin month (a misprint), value is kept and cutoff_date is empty, unless
the cell is in CORRECTIONS below: then value is the corrected date and note
says what the PDF printed.

State's own disclaimer says the files are "for informational purposes only".
So the script compares every cell with the monthly bulletins in
data/history/visa_bulletin_dates.csv (run extract_visa_bulletin.py first) for
the months both cover, prints each disagreement, and stops if more than 2%
disagree. Run extract_visa_bulletin.py again afterwards: it uses this file
for the months before December 2001.
"""
import csv, re, sys, pathlib, datetime, collections

ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw" / "state_visas" / "content" / "dam" / "visas"
OUT = ROOT / "data" / "history"

FILES = [   # folder, file, preference, chargeability
    ("family-preference-cut-off-dates", "Cut-off_Dates_Worldwide_Online_FY23.pdf", "family", "ALL OTHER"),
    ("family-preference-cut-off-dates", "Cut-off_Dates_China_Online_FY23.pdf", "family", "CHINA"),
    ("family-preference-cut-off-dates", "Cut-off_Dates_India_Online_FY23.pdf", "family", "INDIA"),
    ("family-preference-cut-off-dates", "Cut-off_Dates_Mexico_Online_FY23.pdf", "family", "MEXICO"),
    ("family-preference-cut-off-dates", "Cut-off_Dates_Philippines_Online_FY23.pdf", "family", "PHILIPPINES"),
    ("employment-cut-off-dates", "Employment_Worldwide_Online_FY23.pdf", "employment", "ALL OTHER"),
    ("employment-cut-off-dates", "Employment_Worldwide_China_FY23_updated.pdf", "employment", "CHINA"),
    ("employment-cut-off-dates", "Employment_Worldwide_India_FY23.pdf", "employment", "INDIA"),
    ("employment-cut-off-dates", "Employment_Worldwide_Mexico_FY23.pdf", "employment", "MEXICO"),
    ("employment-cut-off-dates", "Employment_Worldwide_Philippines_FY23.pdf", "employment", "PHILIPPINES"),
    ("employment-cut-off-dates", "SIFinalActionDates_FY18.pdf", "employment", "ALL AREAS"),
]
TITLES = {"ALL OTHER": "Worldwide", "ALL AREAS": "Afghan and Iraqi Translator"}

# Column heading in the PDFs -> the category code extract_visa_bulletin.py uses.
CODES = {
    "F1": "F1", "F2A": "F2A", "F2B": "F2B", "F3": "F3", "F4": "F4",
    "1st": "EB1", "2nd": "EB2", "3rd": "EB3", "4th": "EB4",
    "Schedule A Workers": "SCHEDULE_A",
    "3rd (Other Workers)": "EB3_OTHER_WORKERS",
    "4th (Certain Religious Workers)": "EB4_RELIGIOUS_WORKERS",
    "5th (Targeted Employment Areas)": "EB5_TARGETED_AREAS_REGIONAL_CENTERS",
    "5th Pilot Programs": "EB5_PILOT_PROGRAMS",
    "5th (Non-Regional Center: C5 & T5)": "EB5_NON_REGIONAL_CENTER",
    "5th (Regional Center: I5 & R5)": "EB5_REGIONAL_CENTER",
    "5th Unreserved (including C5/T5/I5/R5)": "EB5_UNRESERVED",
    "5th Set Aside: Rural": "EB5_SET_ASIDE_RURAL",
    "5th Set Aside: High Unemp.": "EB5_SET_ASIDE_HIGH_UNEMPLOYMENT",
    "5th Set Aside: Infrastructure": "EB5_SET_ASIDE_INFRASTRUCTURE",
    "Afghan and Iraqi Translators (SI)": "IRAQI_AFGHAN_TRANSLATORS",
}
# Misprints in State's files that the author has corrected: (file, month,
# column) -> (cell as printed, corrected cell). The PDFs are never edited.
CORRECTIONS = {
    ("Employment_Worldwide_Philippines_FY23.pdf", "1992-04", "2nd"): ("1-Jul-97", "1-Jul-89"),
    # read by the author from the August 1993 bulletin itself (HathiTrust mdp.39015076202921)
    ("Cut-off_Dates_India_Online_FY23.pdf", "1993-08", "F2B"): ("22-Nov-88", "15-Oct-89"),
}
MONTHS = {"Oct.": 10, "Nov.": 11, "Dec.": 12, "Jan.": 1, "Feb.": 2, "Mar.": 3, "Apr.": 4, "May": 5,
          "June": 6, "July": 7, "Aug.": 8, "Sept.": 9, "Sep.": 9}
ABBR = {m: i + 1 for i, m in enumerate("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split())}


def flat(c):
    return re.sub(r"\s+", " ", c or "").strip()


def cutoff(value, month, where):
    """ISO date of a printed cell; the two-digit year is the latest one not after the bulletin month."""
    if value in ("C", "U"):
        return ""
    m = re.fullmatch(r"(\d{1,2})-([A-Z][a-z]{2})-(\d{2})", value)
    if not m or m.group(2) not in ABBR:
        sys.exit(f"FAIL: {where}: cannot read cell {value!r}")
    year = 2000 + int(m.group(3))
    if year > int(month[:4]):
        year -= 100
    d = datetime.date(year, ABBR[m.group(2)], int(m.group(1))).isoformat()
    if d[:7] > month:       # a misprint in State's file: keep the cell as printed, give no date
        print(f"  {where}: {value} would be after the bulletin month; no cutoff_date given")
        return ""
    return d


def read(folder, name, pref, area):
    import pdfplumber
    path = RAW / folder / name
    pdf = pdfplumber.open(path)
    title = pdf.pages[0].extract_text().split("\n")[0]
    if not title.startswith(TITLES.get(area, area.title())):
        sys.exit(f"FAIL: {name}: title {title!r} does not name {area}")
    rows, seen = [], set()
    for page in pdf.pages:
        for table in page.extract_tables():
            fy, cols = None, None
            for line in table:
                first = flat(line[0])
                if not any(flat(c) for c in line):
                    continue
                if re.fullmatch(r"FY-\d{4}", first):       # a heading row: one table can hold two years
                    fy, cols = int(first[3:]), [flat(c) for c in line[1:]]
                    unknown = [c for c in cols if c and c not in CODES]
                    if unknown:
                        sys.exit(f"FAIL: {name} FY{fy}: unknown column {unknown}")
                    continue
                if first not in MONTHS or fy is None:
                    sys.exit(f"FAIL: {name}: unexpected row {line}")
                mo = MONTHS[first]
                month = f"{fy - 1 if mo >= 10 else fy}-{mo:02d}"
                for label, raw in zip(cols, line[1:]):
                    if not label:
                        continue
                    parts = set((raw or "").split())       # one cell is printed twice over ("C" above "C")
                    if len(parts) != 1:
                        sys.exit(f"FAIL: {name} {month} {label}: cannot read cell {raw!r}")
                    value = parts.pop()
                    if value == "-":
                        continue
                    note = ""
                    if (name, month, label) in CORRECTIONS:
                        printed, right = CORRECTIONS[(name, month, label)]
                        if value != printed:
                            sys.exit(f"FAIL: {name} {month} {label}: expected the misprint {printed}, found {value}")
                        value, note = right, f"printed as {printed}; corrected by the author"
                    key = (month, CODES[label])
                    if key in seen:
                        sys.exit(f"FAIL: {name}: {key} appears twice")
                    seen.add(key)
                    rows.append({"month": month, "preference": pref, "category": CODES[label],
                                 "category_label": label, "chargeability": area, "value": value,
                                 "cutoff_date": cutoff(value, month, f"{name} {month} {label}"),
                                 "note": note, "source_file": f"{folder}/{name}"})
    months = {r["month"] for r in rows}
    first, last = min(months), max(months)
    span = (int(last[:4]) - int(first[:4])) * 12 + int(last[5:]) - int(first[5:]) + 1
    if area != "ALL AREAS" and (first != "1991-10" or last != "2023-09" or len(months) != span):
        sys.exit(f"FAIL: {name}: months {first} to {last}, {len(months)} of {span}")
    return rows


def compare(rows):
    path = OUT / "visa_bulletin_dates.csv"
    if not path.exists():
        sys.exit("FAIL: run tools/extract_visa_bulletin.py first; the histories are checked against the bulletins")
    printed = {}
    with open(path, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r["chart"] == "final_action":
                printed[(r["bulletin_month"], r["category"], r["chargeability"])] = (r["value"], r["cutoff_date"])
    checked, differ, absent = 0, [], collections.Counter()
    start = min(k[0] for k in printed)
    for r in rows:
        key = (r["month"], r["category"], r["chargeability"])
        if r["month"] < start or r["chargeability"] == "ALL AREAS":
            continue
        if key not in printed:
            absent[r["category"]] += 1
            continue
        checked += 1
        if printed[key] != (r["value"] if r["value"] in ("C", "U") else printed[key][0], r["cutoff_date"]):
            differ.append((key, r["value"], printed[key][0]))
    for key, mine, theirs in differ:
        print(f"  differs: {key[0]} {key[1]} {key[2]}: history {mine}, bulletin {theirs}")
    print(f"checked {checked} cells against the monthly bulletins: {len(differ)} differ")
    if absent:
        print(f"  in the histories but not in a bulletin chart (not compared): {dict(absent)}")
    if len(differ) > 0.02 * checked:
        sys.exit("FAIL: more than 2% of cells disagree with the bulletins")


def scans(rows):
    """Where a scanned bulletin (extract_visa_bulletin_scans.py) gives another date, the bulletin wins.

    The author chose this: the bulletin is the original, the history file a later compilation. Only
    months before the first bulletin held from State's site are touched. Family 2A is left alone where
    the scan says U: the bulletins then printed two 2A lines (exempt from and subject to the country
    limit) and the history keeps the exempt one.
    """
    path = OUT / "visa_bulletin_scan_dates.csv"
    if not path.exists():
        return
    with open(path, encoding="utf-8", newline="") as f:
        scan = {(r["month"], r["category"], r["chargeability"]): r for r in csv.DictReader(f)}
    months = "JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split()
    seen = same = 0
    for r in rows:
        s = scan.get((r["month"], r["category"], r["chargeability"]))
        if not s or r["month"] >= "2001-12":
            continue
        seen += 1
        v = s["value"]
        if v in ("C", "U"):
            agree = v == r["value"]
        else:
            agree = bool(s["cutoff_date"]) and s["cutoff_date"] == r["cutoff_date"]
        if agree:
            same += 1
            continue
        if s["conflict"] or (v not in ("C", "U") and not s["cutoff_date"]) or (r["category"] == "F2A" and v == "U"):
            print(f"  scan differs, history kept: {r['month']} {r['category']} {r['chargeability']}: "
                  f"history {r['value']}, scan {v}")
            continue
        was = r["note"].split(";")[0].replace("printed as ", "") if r["note"] else r["value"]
        new = v if v in ("C", "U") else f"{int(v[:2])}-{v[2:5].title()}-{v[5:]}"
        print(f"  scan used: {r['month']} {r['category']} {r['chargeability']}: history {was}, bulletin {new}")
        r["value"], r["cutoff_date"] = new, s["cutoff_date"]
        r["note"] = f"printed as {was} in the history file; bulletin scan ({s['volume']} page {s['page_seq']}) used"
    print(f"scanned bulletins: {seen} cells in common before December 2001, {same} agree")


def main():
    rows = []
    for spec in FILES:
        got = read(*spec)
        print(f"{spec[1]}: {len(got)} cells, {min(r['month'] for r in got)} to {max(r['month'] for r in got)}")
        rows += got
    compare(rows)
    scans(rows)
    rows.sort(key=lambda r: (r["month"], r["preference"], r["category"], r["chargeability"]))
    with open(OUT / "visa_final_action_history.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"visa_final_action_history.csv: {len(rows)} rows")


if __name__ == "__main__":
    main()
