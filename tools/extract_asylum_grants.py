"""People granted asylum each fiscal year, by the route they took and by nationality.

One-time reader (rerun when a new yearbook edition is added to the archive). It
reads the Yearbook of Immigration Statistics tables held verbatim in
data/raw/ohss_yearbook and writes two files to data/history. Nothing is
downloaded. The spreadsheet readers are the ones in
tools/extract_lpr_classes_history.py.

Run:  python tools/extract_asylum_grants.py        (about ten seconds)
The files are written only if every check passes; otherwise the exit code is 1.


Two routes

  affirmative   the person applied to USCIS (before 2003, INS) and an asylum
                officer granted asylum.
  defensive     the person asked for asylum as a defense against removal and an
                immigration judge (Department of Justice, EOIR) granted it.
  The counts are individuals: the applicant and the spouse and children granted
  asylum with him or her. They are not applications or cases; for those see
  uscis_affirmative_asylum.csv and eoir_asylum.csv.


What is read

  Table 16  "Individuals granted asylum affirmatively or defensively: fiscal
            years 1990 to <edition>", in every edition from 2005 to 2024.
  Table 17  affirmative grants by region and country of nationality, and
  Table 19  defensive grants by region and country of nationality. Each edition
            prints ten years; the 2024 edition is read for FY2015-2024, the 2014
            edition for FY2005-2014 and the 2005 edition for FY1996-2004.


What is written

  asylum_grants_by_year.csv            one row per fiscal year, 1990 on
    fiscal_year, affirmative, defensive, total, rounding, edition, source_file,
    affirmative_2022_edition, defensive_2022_edition, total_2022_edition,
    editions_printing, total_lowest_printed, total_highest_printed, note
      The first three figures are those of the newest edition (2024), which
      rounds every cell to the nearest 10. The *_2022_edition columns are the
      same years as the 2022 edition printed them, the last one without
      rounding; they are an older count, not a more exact version of the same
      one. total_lowest_printed / total_highest_printed span every edition held.

  asylum_grants_by_nationality.csv
    route, fiscal_year, level, name, name_printed, granted, mark, rounding,
    edition, source_file
      level   total, region or country. "All other countries" and "Unknown" are
              country-level lines of the table. Do not add levels together.
      mark    D (withheld to limit disclosure), X (not applicable) or NA (not
              available): the count is then empty, never 0. "-" in the yearbook
              means zero.


Things to know

  - DHS keeps revising. Every edition restates earlier years, and recent years
    move most: FY2023 affirmative grants were 22,300 in the 2023 edition and
    19,420 in the 2024 edition; FY2010-2012 defensive grants fell by about 1,400
    in the 2014 edition. The note column gives the range for each year.
  - The 2023 and 2024 editions round to the nearest 10, so total can differ from
    affirmative + defensive by up to 10.
  - The by-nationality rows come from three editions, so a year's total there is
    the one of its own edition and can differ from asylum_grants_by_year.csv.
  - In the 2024 edition "All other countries" includes every country with fewer
    than 10 grants; older editions list the countries they print and withhold
    small cells (D).
  - Nothing before FY1990. Cases (not people) approved by INS from FY1973 are in
    uscis_affirmative_asylum.csv; immigration-court grants from FY1996 are in
    eoir_asylum.csv.
  - A grant of asylum is not a green card. An asylee may apply for one after a
    year; those are in data/legal_classes.csv.
"""
from __future__ import annotations

import csv
import re
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from extract_lpr_classes_history import squash, xls_sheets, xlsx_sheets  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "ohss_yearbook"
OUT = ROOT / "data" / "history"

EDITIONS = {     # edition -> file(s) holding its refugee and asylee tables
    2024: ["2024/2026_0805_ohss_yearbook_asylees_fy2024.xlsx"],
    2023: ["2023/2024_1002_ohss_yearbook_asylees_fy2023.xlsx"],
    2022: ["2022/2023_0818_plcy_yearbook_refugees_and_asylees_fy2022_0.xlsx"],
    2021: ["2021/2022_0920_plcy_refugees_and_asylees_fy2021_tables_0.zip"],
    2020: ["2020/22_0308_plcy_2020_yrbk_rfa_excel_final_v2.zip"],
    2019: ["2019/yrbk_2019_rfa_excel_final.zip"],
    2018: ["2018/yrbk_2018_rfa_excel_final.zip"],
    2017: ["2017/YRBK_2017_RFA_Excel_Final_0.zip"],
    2016: ["2016/YRBK_2016_RFA_Excel_Final_1.zip"],
    2015: ["2015/YRBK_2015_RFA_Excel_Final.zip"],
    2014: ["2014/YRBK_2014_RFA_Excel_Final_0.zip"],
    2013: ["2013/RFA_2013_0.zip"],
    2012: ["2012/RFA_2012_0.zip"],
    2011: ["2011/RFA2011_0.zip"],
    2010: ["2010/RFA2010_0.zip"],
    2009: ["2009/RFA2009_0.zip"],
    2008: ["2008/RFA2008_0.zip"],
    2007: ["2007/RFA2007_0.zip"],
    2006: ["2006/RFA2006_0.zip"],
    2005: ["2005/RFA2005_0.zip"],
}
ROUNDED_FROM = 2023                 # editions that round every cell to the nearest 10
LAST_EXACT = 2022
NATIONALITY_EDITIONS = [(2024, range(2015, 2025)), (2014, range(2005, 2015)), (2005, range(1996, 2005))]
ROUTES = {"affirmative": "GRANTED ASYLUM AFFIRMATIVELY BY REGION AND COUNTRY",
          "defensive": "GRANTED ASYLUM DEFENSIVELY BY REGION AND COUNTRY"}

failures: list[str] = []


def fail(msg):
    failures.append(msg)
    print("  FAIL: " + msg)


def text(v):
    if isinstance(v, float) and v == int(v):
        v = int(v)
    return "" if v is None else squash(v)


def edition_tables(edition):
    """Every (source name, rows) of an edition's refugee and asylee spreadsheets."""
    for local_path in EDITIONS[edition]:
        path = RAW / local_path
        if path.suffix.lower() == ".zip":
            with zipfile.ZipFile(path) as zf:
                for n in zf.namelist():
                    if n.lower().endswith((".xls", ".xlsx")):
                        data = zf.read(n)
                        sheets = xlsx_sheets(data) if n.lower().endswith(".xlsx") else xls_sheets(data)
                        for _, rows in sheets:
                            if rows:
                                yield f"ohss_yearbook/{local_path}/{n.rsplit('/', 1)[-1]}", rows
        else:
            for name, rows in xlsx_sheets(path.read_bytes()):
                if rows and name.strip().upper() != "TOC":           # the contents sheet repeats every title
                    yield f"ohss_yearbook/{local_path} (sheet {name})", rows


def find_table(edition, words):
    hits = []
    for source, rows in edition_tables(edition):
        title = " ".join(text(v) for r in rows[:6] for v in r if v is not None).upper()
        if words in title:
            hits.append((source, rows, title))
    if len(hits) != 1:
        raise SystemExit(f"FAIL: {edition} edition: {len(hits)} tables titled {words!r}")
    return hits[0]


def year_columns(header):
    out = {}
    for c, v in enumerate(header):
        s = re.sub(r"\D+$", "", text(v))
        if re.fullmatch(r"(19|20)\d\d", s):
            out[int(s)] = c
    return out


def count(v, where):
    """(number or None, mark)."""
    if isinstance(v, (int, float)):
        if v != int(v):
            raise SystemExit(f"FAIL: fractional count {v!r} at {where}")
        return int(v), ""
    s = text(v)
    if s in ("-", "–", "—"):
        return 0, ""
    if s in ("D", "X", "NA"):
        return None, s
    if re.fullmatch(r"\d[\d,]*", s):
        return int(s.replace(",", "")), ""
    raise SystemExit(f"FAIL: unreadable cell {v!r} at {where}")


def read_table16(edition):
    source, rows, title = find_table(edition, "GRANTED ASYLUM AFFIRMATIVELY OR DEFENSIVELY")
    if f"1990 TO {edition}" not in title:
        fail(f"{source}: title does not say 1990 to {edition}: {title[:110]!r}")
    head = next(i for i, r in enumerate(rows) if text(r[0]) == "Year")
    cols = {text(v): c for c, v in enumerate(rows[head]) if text(v) in ("Total", "Affirmative", "Defensive")}
    if len(cols) != 3:
        fail(f"{source}: columns are {rows[head]}")
    out = {}
    for r in rows[head + 1:]:
        y = re.sub(r"\D+$", "", text(r[0]))
        if re.fullmatch(r"(19|20)\d\d", y):
            vals = {k: count(r[c], f"{source} {y}")[0] for k, c in cols.items()}
            out[int(y)] = (vals["Affirmative"], vals["Defensive"], vals["Total"])
    return source, out


def read_nationality(edition, route):
    source, rows, title = find_table(edition, ROUTES[route])
    head = next(i for i, r in enumerate(rows) if text(r[0]).lower().startswith("region and country of"))
    cols = year_columns(rows[head])
    if sorted(cols) != list(range(edition - 9, edition + 1)):
        fail(f"{source}: years are {sorted(cols)}")
    out, section = [], None
    for r in rows[head + 1:]:
        printed = text(r[0])
        if printed in ("REGION", "COUNTRY"):
            section = printed
            continue
        if not printed or section is None:
            continue
        if not any(v is not None and text(v) != "" for v in r[1:]):
            continue                                  # a footnote line
        name = re.sub(r"(?<=[a-z)])\d$", "", printed).strip()
        level = "total" if name == "Total" else ("region" if section == "REGION" else "country")
        for fy, c in cols.items():
            n, mark = count(r[c], f"{source} {printed} {fy}")
            out.append({"fy": fy, "section": section, "level": level, "name": name, "printed": printed,
                        "value": n, "mark": mark})
    return source, out


def main():
    print("READING")
    t16, src16 = {}, {}
    for edition in sorted(EDITIONS):
        src16[edition], t16[edition] = read_table16(edition)
    print(f"  Table 16 in {len(t16)} editions, {min(t16)} to {max(t16)}")
    nat = {}
    for edition, _ in NATIONALITY_EDITIONS:
        for route in ROUTES:
            nat[edition, route] = read_nationality(edition, route)
    print(f"  Tables 17 and 19 in the {', '.join(str(e) for e, _ in NATIONALITY_EDITIONS)} editions")

    print("\nCHECK 1  Table 16, edition by edition")
    for edition, table in sorted(t16.items()):
        if sorted(table) != list(range(1990, edition + 1)):
            fail(f"{edition} edition: years are {min(table)}-{max(table)} ({len(table)})")
        tolerance = 10 if edition >= ROUNDED_FROM else 0
        off = [fy for fy, (a, d, t) in table.items() if abs(a + d - t) > tolerance]
        if off:
            fail(f"{edition} edition: affirmative + defensive is not the total in {off}")
        if edition >= ROUNDED_FROM and any(v % 10 for row in table.values() for v in row):
            fail(f"{edition} edition: a cell is not a multiple of 10")
    exact = sum(len(t) for e, t in t16.items() if e < ROUNDED_FROM)
    print(f"  every edition runs from 1990 to its own year; affirmative + defensive = total exactly in all {exact} "
          f"year-rows of the editions to {LAST_EXACT}, and within 10 in the rounded 2023 and 2024 editions")
    newest, last_exact = t16[max(t16)], t16[LAST_EXACT]
    not_sum = [fy for fy, (a, d, t) in newest.items() if a + d != t]
    print(f"  2024 edition: total differs from affirmative + defensive (rounding) in {len(not_sum)} years: {not_sum}")

    print("\nCHECK 2  how far editions disagree (reported, not a failure)")
    spans = {}
    for fy in sorted(newest):
        printed = {e: t[fy] for e, t in t16.items() if fy in t}
        totals = [v[2] for v in printed.values()]
        spans[fy] = (len(printed), min(totals), max(totals), printed)
    moved = [(fy, s) for fy, s in spans.items() if s[2] - s[1] > 10]
    print(f"  years whose total differs by more than 10 between editions: {len(moved)} of {len(spans)}")
    worst = sorted(moved, key=lambda m: -(m[1][2] - m[1][1]))[:6]
    for fy, (n, lo, hi, printed) in worst:
        first = min(printed)
        print(f"    FY{fy}: {lo:,} to {hi:,} across {n} editions (first printed {printed[first][2]:,} in {first}; "
              f"newest {newest[fy][2]:,})")
    diff = [(fy, newest[fy][2] - last_exact[fy][2]) for fy in sorted(last_exact) if abs(newest[fy][2] - last_exact[fy][2]) > 5]
    print(f"  2024 edition against 2022 edition, beyond rounding: {len(diff)} years - "
          + ", ".join(f"FY{fy} {d:+,}" for fy, d in diff))

    print("\nCHECK 3  by nationality")
    for (edition, route), (source, rows) in sorted(nat.items()):
        rounded = edition >= ROUNDED_FROM
        years = sorted({r["fy"] for r in rows})
        problems, marks = [], sum(1 for r in rows if r["mark"])
        for fy in years:
            for section in ("REGION", "COUNTRY"):
                block = [r for r in rows if r["fy"] == fy and r["section"] == section]
                total = [r for r in block if r["level"] == "total"]
                if len(total) != 1 or total[0]["value"] is None:
                    problems.append(f"FY{fy} {section}: no total")
                    continue
                parts = [r for r in block if r["level"] != "total"]
                s = sum(r["value"] for r in parts if r["value"] is not None)
                withheld = sum(1 for r in parts if r["value"] is None and r["mark"] in ("D", "NA"))
                gap = total[0]["value"] - s
                allowed = 5 * (len(parts) + 1) if rounded else 0
                if withheld:
                    if gap < -allowed:
                        problems.append(f"FY{fy} {section}: parts exceed the total by {-gap}")
                elif abs(gap) > allowed:
                    problems.append(f"FY{fy} {section}: parts {s:,}, total {total[0]['value']:,}")
            a = [r["value"] for r in rows if r["fy"] == fy and r["level"] == "total"]
            if len(set(a)) != 1:
                problems.append(f"FY{fy}: the two Total lines differ: {a}")
            same_edition = t16[edition][fy][0 if route == "affirmative" else 1]
            if a and a[0] != same_edition:
                problems.append(f"FY{fy}: total {a[0]:,}, Table 16 of the same edition {same_edition:,}")
        print(f"  {edition} edition, {route}: FY{years[0]}-{years[-1]}, {len(rows):,} cells, {marks} withheld or not applicable; "
              + ("regions and countries add to the total and the total equals Table 16 of the same edition"
                 if not problems else f"{len(problems)} difference(s)"))
        for p in problems[:12]:
            print("      " + p)
        hard = [p for p in problems if "Table 16" not in p]
        if hard:
            fail(f"{edition} edition {route}: {len(hard)} lines do not add up")

    # ------------------------------------------------------------------ rows
    yearly = []
    for fy in sorted(newest):
        a, d, t = newest[fy]
        n, lo, hi, printed = spans[fy]
        row = {"fiscal_year": fy, "affirmative": a, "defensive": d, "total": t, "rounding": "nearest 10",
               "edition": max(t16), "source_file": src16[max(t16)], "editions_printing": n,
               "total_lowest_printed": lo, "total_highest_printed": hi, "note": ""}
        if fy in last_exact:
            row["affirmative_2022_edition"], row["defensive_2022_edition"], row["total_2022_edition"] = last_exact[fy]
        if hi - lo > 10:
            first = min(printed)
            row["note"] = (f"Editions print totals from {lo:,} to {hi:,}; first printed as {printed[first][2]:,} "
                           f"({first} edition).")
        yearly.append(row)

    nationality = []
    for edition, wanted in NATIONALITY_EDITIONS:
        for route in ROUTES:
            source, rows = nat[edition, route]
            for r in rows:
                if r["fy"] not in wanted:
                    continue
                if r["level"] == "total" and r["section"] == "COUNTRY":
                    continue                           # the same total is printed over both blocks
                nationality.append({"route": route, "fiscal_year": r["fy"], "level": r["level"],
                                    "name": "All nationalities" if r["level"] == "total" else r["name"],
                                    "name_printed": r["printed"], "granted": "" if r["value"] is None else r["value"],
                                    "mark": r["mark"], "rounding": "nearest 10" if edition >= ROUNDED_FROM else "none",
                                    "edition": edition, "source_file": source})
    nationality.sort(key=lambda r: (r["route"], r["fiscal_year"], {"total": 0, "region": 1, "country": 2}[r["level"]]))

    print("\nCHECK 4  what is about to be written")
    if [r["fiscal_year"] for r in yearly] != list(range(1990, max(t16) + 1)):
        fail("yearly rows are not continuous from 1990")
    keys = [(r["route"], r["fiscal_year"], r["level"], r["name_printed"]) for r in nationality]
    if len(keys) != len(set(keys)):
        fail("nationality rows are not unique")
    for route in ROUTES:
        years = sorted({r["fiscal_year"] for r in nationality if r["route"] == route})
        if years != list(range(1996, max(t16) + 1)):
            fail(f"nationality years for {route} are not continuous from 1996: {years}")
    if any(isinstance(r["granted"], int) and r["granted"] < 0 for r in nationality):
        fail("a negative count")
    if any(r["granted"] == "" and not r["mark"] for r in nationality):
        fail("an empty count without a mark")
    print(f"  yearly rows continuous FY1990-FY{max(t16)}; nationality rows unique, continuous FY1996-FY{max(t16)} for both "
          f"routes, every empty count carries a mark")
    drift = []
    for r in nationality:
        if r["level"] == "total":
            now = newest[r["fiscal_year"]][0 if r["route"] == "affirmative" else 1]
            if abs(now - r["granted"]) > 5:
                drift.append((abs(now - r["granted"]), f"FY{r['fiscal_year']} {r['route']}: {r['granted']:,} in the "
                              f"{r['edition']} edition's nationality table, {now:,} in the newest yearly table"))
    print(f"  totals of the nationality file that differ from the yearly file (older edition): {len(drift)}; largest:")
    for _, d in sorted(drift, reverse=True)[:4]:
        print("    " + d)

    if failures:
        print(f"\nFAILED: {len(failures)} problem(s); nothing written")
        return 1
    print("\nall checks passed")
    files = [
        ("asylum_grants_by_year.csv", yearly,
         ["fiscal_year", "affirmative", "defensive", "total", "rounding", "edition", "source_file",
          "affirmative_2022_edition", "defensive_2022_edition", "total_2022_edition", "editions_printing",
          "total_lowest_printed", "total_highest_printed", "note"]),
        ("asylum_grants_by_nationality.csv", nationality,
         ["route", "fiscal_year", "level", "name", "name_printed", "granted", "mark", "rounding", "edition",
          "source_file"]),
    ]
    for name, rows, columns in files:
        with open(OUT / name, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=columns, lineterminator="\n", extrasaction="ignore", restval="")
            w.writeheader()
            w.writerows(rows)
        print(f"wrote data/history/{name}: {len(rows)} rows")

    print("\nHEADLINES (2024 edition)")
    for r in yearly[-3:]:
        print(f"  FY{r['fiscal_year']}: {r['affirmative']:,} affirmative + {r['defensive']:,} defensive = {r['total']:,}")
    peak = max(yearly, key=lambda r: r["total"])
    print(f"  highest year: FY{peak['fiscal_year']} ({peak['total']:,})")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
