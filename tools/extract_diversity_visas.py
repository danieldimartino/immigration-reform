"""The diversity visa lottery: entries, people selected, and visas issued, by year and country.

One-time reader (rerun when a new Report of the Visa Office or a new results
notice is added to the archive). Nothing is downloaded. Two official State
Department sources, both held verbatim under data/raw/state_visas and found
through the newest manifests in data/catalog:

1. Report of the Visa Office, Table VII, "Immigrant Number Use for Visa
   Issuances and Adjustments of Status in the Diversity Immigrant Category".
   One PDF per report, FY2000 to FY2024; each prints up to ten fiscal years by
   foreign state of chargeability, so every year FY1995-2024 is printed in
   several reports. A year is taken from the NEWEST report that prints it; the
   older printings are read too, and the run reports where they differ.
   The figure is visas issued abroad PLUS adjustments of status in the United
   States, by fiscal year (a lottery's visas can only be issued in its own
   fiscal year, so FY2024 is DV-2024). It is not the same count as DHS's
   "diversity" green cards, which are people admitted or adjusted during the
   fiscal year: a visa issued in September is usually an admission of the next
   fiscal year, and some visas are never used. The FY2002 and FY2003 reports
   add under the table that numbers of unused visas are recaptured and used
   again, so the total "may exceed" the year's limit.

2. The Visa Bulletin, whose summer issue carries "DIVERSITY VISA LOTTERY 20xx
   (DV-20xx) RESULTS": the number of qualified entries, the number of people
   registered (selected), the application period, the limit after the NACARA
   reduction, and the people selected by foreign state. Held as web pages for
   DV-2004 to DV-2026 (the notice for DV-2026 is in the November 2025 issue).

Writes, only if every check passes (otherwise exit code 1):

data/history/diversity_visa_program.csv   one row per lottery year (DV-1995 ... DV-2026)

    program_year            DV-2024 is the lottery whose visas had to be issued by September 30, 2024
    entries                 qualified entries, one per principal entrant. As printed: an exact count
                            from DV-2012, and "approximately 7.3 million", "over 5.9 million" before
                            (then the number is the rounded one and entries_printed says so)
    entries_printed         the wording of the figure
    entries_with_family     entries counted with the spouses and children listed on them ("with
                            derivatives"); printed for DV-2011 to DV-2022 only
    selected                "Approximately N applicants have been registered". From DV-2023 the notice
                            says in words that N counts "selectees and their spouses and children";
                            before that it says only "applicants" (selected_printed keeps the wording).
                            More people are selected than there are visas
    selected_by_state_sum   the notice's own list by foreign state, added up
    application_period      as printed
    limit_printed           the year's limit as the notice prints it: 50,000 from DV-2000 after the
                            NACARA reduction ("up to 5,000 of the 55,000"), about 54,850 for DV-2023
                            and DV-2024, and lower again from DV-2025 (NDAA 2024). Blank before DV-2004
    visas_and_adjustments   Table VII "Grand Totals" of the fiscal year; blank for years no report covers
    visas_edition           the report (fiscal year) that figure is taken from
    source_results, source_visas, note

data/history/diversity_visa_by_country.csv   one row per lottery year, measure and foreign state

    program_year
    measure                 selected               the results notice (countries only: it prints no totals)
                            visas_and_adjustments  Table VII
    region                  Africa, Asia, Europe, North America, Oceania, or South America, Central
                            America, and the Caribbean (the six regions of the lottery)
    foreign_state           as printed (capitals in the notices). Names are NOT harmonised across
                            years or between the two sources. A name wrapped over two lines is joined
    level                   country (dependent areas are rows of their own, as printed), region (the
                            "... Total" lines of Table VII) or worldwide ("Grand Totals")
    value                   blank where the table prints a dash (see mark)
    mark                    "-" as printed: Table VII uses it for a state that was not in that year's
                            lottery (Russia in FY2005 and FY2006, Venezuela in FY2023 and FY2024) or
                            did not yet exist (Serbia before FY2006); "empty" where the cell is blank
    edition                 the report's fiscal year, or the issue of the Visa Bulletin
    source_file             path under data/raw/state_visas

Table VII also prints, under a state with dependent areas, a line "TOTAL" for
the state and its areas together; those lines are checked against the rows
above them and not written, because they repeat rows already in the file.

Checks: every region's rows add to its printed total and the regions to the
"Grand Totals", in every year column of every report; each "TOTAL" line equals
the rows it covers; every lottery year FY1995-2024 is present; the notice's
list by state adds to the number selected (exactly, or within rounding where
the notice prints "approximately" a round figure).
"""
from __future__ import annotations

import csv
import html
import pathlib
import re
import sys

import pdfplumber

ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw" / "state_visas"
CATALOG = ROOT / "data" / "catalog"
OUT = ROOT / "data" / "history"

TITLE = "Immigrant Number Use for Visa Issuances and Adjustments of Status in the Diversity Immigrant Category"
REGIONS = ["Africa", "Asia", "Europe", "North America", "Oceania",
           "South America, Central America, and the Caribbean"]
DASH = "-−–—"
NUMBER = re.compile(rf"^(\d{{1,3}}(,\d{{3}})*|\d+|[{DASH}]+)$")
CONTINUED = re.compile(rf"\s*(?:[{DASH}]\s*Continued|\(Continued\))\s*$", re.I)
PROGRAM_COLUMNS = ["program_year", "entries", "entries_printed", "entries_with_family", "selected", "selected_printed",
                   "selected_by_state_sum", "application_period", "limit_printed", "visas_and_adjustments",
                   "visas_edition", "source_results", "source_visas", "note"]
COUNTRY_COLUMNS = ["program_year", "measure", "region", "foreign_state", "level", "value", "mark", "edition",
                   "source_file"]


def tidy(text):
    return re.sub(r"\s+", " ", text.replace(" ", " ").replace("’", "'")).strip()


def number(token):
    return None if set(token) <= set(DASH) else int(token.replace(",", ""))


def region_of(text):
    """(region, True) for a heading that names one of the six regions; (region, False) for the first
    lines of the long heading while it is still being read; (None, False) otherwise."""
    def plain(s):
        return re.sub(r"[^a-z ]", "", CONTINUED.sub("", s).lower()).split()
    words = plain(text)
    for name in REGIONS:
        if plain(name) == words:
            return name, True
        if len(words) >= 3 and plain(name)[:len(words)] == words:       # "South America, Central" ...
            return name, False
    return None, False


# --------------------------------------------------------------------------
# Table VII
# --------------------------------------------------------------------------

def manifest(pattern):
    found = sorted(CATALOG.glob(pattern))
    if not found:
        sys.exit(f"FAIL: no {pattern} in {CATALOG}")
    with open(found[-1], encoding="utf-8", newline="") as f:
        return found[-1].name, list(csv.DictReader(f))


def page_lines(page):
    """[words of one printed line, left to right] of one page, top to bottom."""
    lines = []
    for w in sorted(page.extract_words(), key=lambda w: (w["top"], w["x0"])):
        if lines and abs(w["top"] - lines[-1][0]) <= 2.5:
            lines[-1][1].append(w)
        else:
            lines.append((w["top"], [w]))
    return [sorted(words, key=lambda w: w["x0"]) for _top, words in lines]


def text_of(words):
    return tidy(" ".join(w["text"] for w in words))


def read_table(path):
    """
    (years, rows) of one report's Table VII. A row is a dict: region, label, level, values (None
    for a dash or an empty cell) and marks ("-" or "" per cell). Figures are put in their year
    column by where they stand on the page, because the older reports leave cells empty. The
    "TOTAL" lines under a state with dependent areas are checked and dropped.
    """
    where = path.as_posix()
    years, columns, rows, region, pending, done = None, None, [], None, "", False
    group = []                                  # the state and dependent areas a "TOTAL" line will cover
    with pdfplumber.open(RAW / path) as pdf:
        for page in pdf.pages:
            lines = page_lines(page)
            start = next((i for i, ws in enumerate(lines) if text_of(ws).startswith("Foreign State")), None)
            if start is None:                   # FY2006-FY2009 reports: later pages carry no heading
                if years is None:
                    if any(sum(1 for w in ws if NUMBER.match(w["text"])) >= 6 for ws in lines):
                        sys.exit(f"FAIL: {where}: figures before any 'Foreign State' heading")
                    continue
                body = lines
            else:
                head = [w for w in lines[start] if re.fullmatch(r"(19|20)\d\d", w["text"])]
                found = [int(w["text"]) for w in head]
                if years is None:
                    years = found
                if found != years or years != list(range(years[0], years[0] + len(years))) or not 6 <= len(years) <= 10:
                    sys.exit(f"FAIL: {where}: unexpected year columns {found}")
                columns = [w["x1"] for w in head]           # figures are set flush right under the year
                body = lines[start + 1:]
            reach = 0.45 * min(b - a for a, b in zip(columns, columns[1:]))
            parsed = []
            for words in body:
                values, marks, label = [None] * len(years), [""] * len(years), []
                for w in words:
                    c = min(range(len(columns)), key=lambda k: abs(columns[k] - w["x1"]))
                    if NUMBER.match(w["text"]) and abs(columns[c] - w["x1"]) <= reach and not label_after(words, w):
                        if values[c] is not None or marks[c]:
                            sys.exit(f"FAIL: {where}: two figures in one column: {text_of(words)!r}")
                        values[c] = number(w["text"])
                        marks[c] = "-" if values[c] is None else ""
                    else:
                        label.append(w["text"])
                parsed.append((words[0]["x0"], tidy(" ".join(label)), values, marks,
                               any(v is not None or m for v, m in zip(values, marks))))
            data_x = [x for x, _label, _v, _m, has in parsed if has]
            base = min(data_x) if data_x else 0
            for x, label, values, marks, has in parsed:
                if has and not label and sum(1 for v, m in zip(values, marks) if v is not None or m) == 1:
                    continue                                # a page number, or a footnote mark set above the line
                if not has:
                    if re.fullmatch(r"\d{1,3}", label) or not CONTINUED.sub("", label).strip():
                        continue                            # a page number, or "- Continued" on a line of its own
                    name, whole = region_of((pending + " " + label).strip())
                    if name is not None:
                        pending = "" if whole else (pending + " " + label).strip()
                        if whole:
                            region = name
                    elif rows and not pending:              # a state's name wrapped onto a second line
                        rows[-1]["label"] = tidy(rows[-1]["label"] + " " + label)
                    else:
                        sys.exit(f"FAIL: {where}: cannot place the line {label!r}")
                    continue
                if pending:                                 # FY2003: "South America, Central America and the"
                    label, pending = pending + " " + label, ""          # then "Caribbean Total 2,785 ..."
                    if not label.endswith(" Total"):
                        sys.exit(f"FAIL: {where}: figures after half a heading: {label!r}")
                if not label:
                    sys.exit(f"FAIL: {where}: figures with no name: {values}")
                label = re.sub(r"\s+\d$", "", label)        # a footnote mark after the name ("Poland 4")
                indented = x - base > 5
                if label.upper() == "TOTAL" and indented:
                    added = [sum(r["values"][c] or 0 for r in group) for c in range(len(years))]
                    if len(group) < 2 or added != [v or 0 for v in values]:
                        sys.exit(f"FAIL: {where}: the TOTAL line after {group[-1]['label'] if group else None!r} "
                                 f"is not the rows above it: {values} vs {added}")
                    group = []
                    continue
                row = {"region": region, "label": label, "level": "country", "values": values, "marks": marks}
                if re.match(r"Grand Totals?$", label, re.I):
                    row.update(level="worldwide", region="", label="Worldwide")
                    done = True
                elif not indented:
                    group = [row]
                else:
                    group.append(row)
                rows.append(row)
                if done:
                    break
            if done:
                break
    if not done:
        sys.exit(f"FAIL: {where}: no 'Grand Totals' line")
    for row in rows:                            # region totals are known once wrapped names are joined
        m = re.match(r"(.+) Total$", row["label"])
        if m and row["level"] == "country":
            name, whole = region_of(m.group(1))
            if not whole or name != row["region"]:
                sys.exit(f"FAIL: {where}: the total line {row['label']!r} stands under {row['region']!r}")
            row.update(level="region", label=name)
    return years, rows


def label_after(words, word):
    """True when a word that is not a figure stands to the right of this one: then it is part of the name."""
    return any(w["x0"] > word["x0"] and not NUMBER.match(w["text"]) for w in words)


def check_table(where, years, rows, failures):
    for c, fy in enumerate(years):
        regions = {}
        for r in rows:
            if r["level"] == "country":
                regions[r["region"]] = regions.get(r["region"], 0) + (r["values"][c] or 0)
        printed = {r["label"]: r["values"][c] for r in rows if r["level"] == "region"}
        if set(printed) != set(REGIONS) or set(regions) - set(REGIONS):
            failures.append(f"{where}: regions printed {sorted(printed)}")
            return
        for name in REGIONS:
            if regions.get(name, 0) != printed[name]:
                failures.append(f"{where} FY{fy}: {name}: rows add to {regions.get(name, 0):,}, printed {printed[name]:,}")
        world = [r["values"][c] for r in rows if r["level"] == "worldwide"]
        if len(world) != 1 or world[0] != sum(printed.values()):
            failures.append(f"{where} FY{fy}: Grand Totals {world} is not the regions' {sum(printed.values()):,}")


def read_tables(failures):
    name, listed = manifest("state_visas_manifest_*.csv")
    paths = list(dict.fromkeys(r["local_path"] for r in listed if (r["title"] or "").startswith(TITLE[:60])))
    for r in listed:
        if (r["title"] or "").startswith(TITLE[:60]) and (r["status"] != "ok" or not (RAW / r["local_path"]).is_file()):
            sys.exit(f"FAIL: listed in {name} but not on disk: {r['local_path']}")
    reports = {}
    for p in paths:
        years, rows = read_table(pathlib.Path(p))
        check_table(p, years, rows, failures)
        if years[-1] in reports:
            sys.exit(f"FAIL: two Table VII files end in FY{years[-1]}: {p} and {reports[years[-1]][0]}")
        reports[years[-1]] = (p, years, rows)
    return name, reports


# --------------------------------------------------------------------------
# The results notices in the Visa Bulletin
# --------------------------------------------------------------------------

NOTICE_REGIONS = {"AFRICA": REGIONS[0], "ASIA": REGIONS[1], "EUROPE": REGIONS[2], "NORTH AMERICA": REGIONS[3],
                  "OCEANIA": REGIONS[4], "SOUTH AMERICA, CENTRAL AMERICA, AND THE CARIBBEAN": REGIONS[5],
                  # the same heading set on two lines, or cut short (DV-2025 and DV-2026 print "SOUTH AMERICA")
                  "SOUTH AMERICA": REGIONS[5], "SOUTH AMERICA, CENTRAL AMERICA": REGIONS[5],
                  "AND THE CARIBBEAN": REGIONS[5], "CENTRAL AMERICA, AND THE CARIBBEAN": REGIONS[5]}
STATE = re.compile(r"(?P<name>[^\W\d_][^\d]*?)[\s,:]*(?P<n>\d[\d,]*)(?=\s|$)")
# A state the notice itself prints twice: lottery year -> names. Both rows are kept as printed.
PRINTED_TWICE = {2007: ["TUNISIA"]}     # under Africa (122) and again under Europe (124), where a state in T-U belongs


def page_text(raw):
    text = re.sub(r"(?is)<(script|style).*?</\1>", " ", raw)
    text = re.sub(r"(?i)</(td|th|tr|p|div|li|h\d|table)>|<br ?/?>", "\n", text)
    text = html.unescape(re.sub(r"<[^>]+>", " ", text))
    return [tidy(line) for line in text.split("\n")]


def figure(text, unit):
    """'7.3' + ' million' -> 7,300,000; '19,927,656' -> 19927656."""
    if unit:
        return int(round(float(text.replace(",", "")) * 1_000_000))
    return int(text.replace(",", ""))


def read_notice(path, failures):
    """(program row, [country rows]) of one issue, or None when it carries no results notice."""
    raw = (RAW / path).read_text(encoding="utf-8", errors="replace")
    if "qualified entries" not in raw:
        return None
    lines = [line for line in page_text(raw) if line]
    text = " ".join(lines)
    issue = re.search(r"visa-bulletin-for-([a-z]+)-(\d{4})", path)
    edition = f"Visa Bulletin, {issue.group(1).capitalize()} {issue.group(2)}"
    heading = re.search(r"DIVERSITY VISA LOTTERY (\d{4}) \(DV-(\d{4})\) RESULTS", text)
    entries = re.search(r"selected at random from ((?:the )?(?:approximately |over )?([\d.,]+)( million)? qualified "
                        r"entries)(?: \(\s*([\d.,]+)( million)? with derivatives\s*\))?", text)
    selected = re.search(r"(Approximately ([\d,]+) (?:prospective )?applicants (?:\([^)]*\) )?have been registered)", text)
    period = entries and re.match(r"\s*received during the (.+?\d{4})\s*\.\s", text[entries.end():entries.end() + 500])
    if not (heading and entries and period and selected):
        failures.append(f"{path}: the results notice is not worded as expected")
        return None
    year, notes = int(heading.group(2)), []
    if int(re.search(r"\d{4}", period.group(1)).group(0)) + 2 != year:
        failures.append(f"{path}: DV-{year} but the application period is {period.group(1)!r}")
    if heading.group(1) != heading.group(2):
        notes.append(f"the heading reads {heading.group(0)!r}; the year is DV-{year}, as the list by state and the "
                     f"application period show")
    said = re.search(r"registered for the DV-(\d{4}) program were selected", text)
    if said and int(said.group(1)) != year:
        notes.append(f"the sentence on entries says DV-{said.group(1)}, a misprint: the heading, the list by state "
                     f"and the application period are DV-{year}'s")
    # the limit, from the notice's own footnote (after the notice's heading, not the bulletin's other sections)
    limits = re.findall(r"(?:limit of available visas to|annual limit to approximately) ([\d,]+)", text[heading.start():])
    if not limits:
        notes.append("the notice prints no limit")

    # the list by foreign state: "ALGERIA 5,526" cells under the six region headings
    first = next(i for i, line in enumerate(lines) if "statistical breakdown" in line)
    last = next(i for i, line in enumerate(lines) if i > first and re.match(r"Natives of the following", line))
    region, pending, states = None, "", []
    for line in lines[first + 1:last]:
        line = (pending + " " + line).strip()
        pending = ""
        if line.strip(" :,").upper() in NOTICE_REGIONS:
            region = NOTICE_REGIONS[line.strip(" :,").upper()]
            continue
        end = 0
        for m in STATE.finditer(line):
            if line[end:m.start()].strip():
                failures.append(f"{path}: cannot read {line!r} in the list by state")
            end = m.end()
            if region is None:
                failures.append(f"{path}: {line!r} stands under no region")
            states.append({"program_year": year, "measure": "selected", "region": region,
                           "foreign_state": tidy(m.group("name")), "level": "country",
                           "value": int(m.group("n").replace(",", "")), "mark": "", "edition": edition,
                           "source_file": path})
        pending = line[end:].strip()            # a name wrapped onto the next line, or a heading in two parts
    if pending:
        failures.append(f"{path}: text left over in the list by state: {pending!r}")
    names = [s["foreign_state"] for s in states]
    twice = sorted({n for n in names if names.count(n) > 1})
    if twice != PRINTED_TWICE.get(year, []) or {s["region"] for s in states} != set(REGIONS):
        failures.append(f"{path}: DV-{year}: states printed twice {twice}, or a region missing, in the list by state")
    if twice:
        notes.append(f"the list by state prints {', '.join(twice)} twice; both rows are kept")
    total, added = int(selected.group(2).replace(",", "")), sum(s["value"] for s in states)
    # "Approximately 90,000" is a round figure; "Approximately 131,060" is a count
    allowed = 0.03 * total if total % 1000 == 0 else 250 if total % 100 == 0 else 1
    if abs(added - total) > allowed:
        failures.append(f"{path}: DV-{year}: the list by state adds to {added:,}, the notice says {total:,}")
    if added != total:
        notes.append(f"the list by state adds to {added:,}, the notice says approximately {total:,}")
    row = {"program_year": year, "entries": figure(entries.group(2), entries.group(3)),
           "entries_printed": entries.group(1), "selected": total, "selected_printed": selected.group(1),
           "entries_with_family": figure(entries.group(4), entries.group(5)) if entries.group(4) else None,
           "selected_by_state_sum": added, "application_period": period.group(1),
           "limit_printed": int(limits[-1].replace(",", "")) if limits else None, "source_results": path,
           "note": "; ".join(notes)}
    return row, states


def read_notices(failures):
    name, listed = manifest("state_visas_bulletin_manifest_*.csv")
    programs, states = {}, []
    for r in listed:
        path = r["local_path"] or ""
        if not re.search(r"/visa-bulletin-for-[a-z]+-\d{4}\.html$", path) or r["status"] != "ok":
            continue
        got = read_notice(path, failures)
        if got is None:
            continue
        if got[0]["program_year"] in programs:
            failures.append(f"two results notices for DV-{got[0]['program_year']}")
        programs[got[0]["program_year"]] = got[0]
        states += got[1]
    return name, programs, states


# --------------------------------------------------------------------------

def write_csv(path, rows, columns):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=columns, lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {path.relative_to(ROOT).as_posix()}: {len(rows)} rows")


def main():
    failures = []
    files, reports = read_tables(failures)
    print(f"TABLE VII  {len(reports)} reports listed in {files}: FY{min(reports)} to FY{max(reports)}")
    newest = {}                                 # fiscal year -> the newest report that prints it
    for edition in sorted(reports):
        for fy in reports[edition][1]:
            newest[fy] = edition
    if sorted(newest) != list(range(min(newest), max(newest) + 1)):
        failures.append(f"Table VII: fiscal years missing between {min(newest)} and {max(newest)}")
    countries, totals = [], {}
    for fy, edition in sorted(newest.items()):
        path, years, rows = reports[edition]
        c = years.index(fy)
        for r in rows:
            countries.append({"program_year": fy, "measure": "visas_and_adjustments", "region": r["region"],
                              "foreign_state": r["label"], "level": r["level"], "value": r["values"][c],
                              "mark": r["marks"][c] or ("empty" if r["values"][c] is None else ""), "edition": f"FY{edition} report",
                              "source_file": path})
            if r["level"] == "worldwide":
                totals[fy] = (r["values"][c], edition, path)
    print("  every region adds to its printed total and the regions to 'Grand Totals' in each report" if not failures
          else "  SEE FAILURES")
    # the same year in older reports
    print("  the same fiscal year in older reports (Grand Totals): differences from the newest printing")
    revised = {}
    for edition in sorted(reports):
        _path, years, rows = reports[edition]
        world = next(r for r in rows if r["level"] == "worldwide")
        for c, fy in enumerate(years):
            if world["values"][c] != totals[fy][0]:
                revised.setdefault((fy, world["values"][c]), []).append(edition)
    for (fy, value), editions in sorted(revised.items()):
        print(f"    FY{fy}: {value:,} in the FY{min(editions)}-FY{max(editions)} reports, "
              f"{totals[fy][0]:,} in the newest (FY{totals[fy][1]})")
    if not revised:
        print("    none")

    files, programs, states = read_notices(failures)
    print(f"\nRESULTS NOTICES  {len(programs)} found through {files}: DV-{min(programs)} to DV-{max(programs)}")
    missing = sorted(set(range(min(programs), max(programs) + 1)) - set(programs))
    if missing:
        failures.append(f"no results notice for DV-{missing}")

    rows = []
    for year in sorted(set(totals) | set(programs)):
        row = dict(programs.get(year, {"program_year": year, "note": "no results notice held for this year"}))
        if year in totals:
            row.update(visas_and_adjustments=totals[year][0], visas_edition=f"FY{totals[year][1]} report",
                       source_visas=totals[year][2])
        else:
            row["note"] = "; ".join(filter(None, [row.get("note"), "no Report of the Visa Office covers this year yet"]))
        rows.append(row)
    print(f"  {'DV':>4} {'entries':>11} {'with family':>11} {'selected':>9} {'by-state sum':>12} {'limit':>7} {'visas+adj':>9}  entries as printed")
    for r in rows:
        show = [f"{r[k]:,}" if r.get(k) is not None else "" for k in (
            "entries", "entries_with_family", "selected", "selected_by_state_sum", "limit_printed", "visas_and_adjustments")]
        print(f"  {r['program_year']:>4} {show[0]:>11} {show[1]:>11} {show[2]:>9} {show[3]:>12} {show[4]:>7} {show[5]:>9}  "
              f"{r.get('entries_printed', '')}")

    latest = max(totals)
    by_region = {(r["measure"], r["program_year"], r["region"]): 0 for r in states}
    for r in states:
        by_region[r["measure"], r["program_year"], r["region"]] += r["value"]
    print(f"\nBY REGION, DV-{latest}: selected (notice, added up by region) and visas plus adjustments (Table VII)")
    for name in REGIONS:
        visas = next(r["value"] for r in countries if r["program_year"] == latest and r["level"] == "region"
                     and r["foreign_state"] == name)
        print(f"  {name:<50} {by_region.get(('selected', latest, name), 0):>8,} {visas:>8,}")

    if failures:
        print(f"\nFAILED: {len(failures)} problem(s); nothing written")
        for f in failures[:40]:
            print("  " + f)
        return 1
    print("\nall checks passed")
    write_csv(OUT / "diversity_visa_program.csv", rows, PROGRAM_COLUMNS)
    order = {"country": 0, "region": 1, "worldwide": 2}
    countries = states + countries
    countries.sort(key=lambda r: (r["program_year"], r["measure"], order[r["level"]]))
    write_csv(OUT / "diversity_visa_by_country.csv", countries, COUNTRY_COLUMNS)
    return 0


if __name__ == "__main__":
    sys.exit(main())
