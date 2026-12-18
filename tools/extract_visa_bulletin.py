"""Extract Visa Bulletin cut-off dates and the chart USCIS accepted each month.

Usage:  python tools/extract_visa_bulletin.py

A one-time extraction, like the other tools/extract_* scripts: not part of the
daily pipeline. It reads the pages held verbatim in
data/raw/state_visas/pages (every monthly Visa Bulletin) and
data/raw/uscis_filing_charts/pages (USCIS "When to File" pages) and writes
three files to data/history/:

visa_bulletin_dates.csv
    One row per bulletin month, chart, preference category and chargeability
    area. chart is final_action or dates_for_filing (the second chart exists
    from the October 2015 bulletin). value is the cell as printed: a date such
    as 22JAN21, C (current) or U (unavailable); a few cells are blank in the
    bulletin itself. cutoff_date is the date in ISO form, empty for C and U.

uscis_filing_chart_choice.csv
    One row per month, category and chargeability area: which chart USCIS
    said applicants must use to file for adjustment of status. USCIS usually
    names one chart for all family categories and one for all employment
    categories, but some months it names another for a single category (F2A)
    or for single cells, so the choice is kept cell by cell. uscis_value is
    the cell as USCIS reprinted it.

adjustment_filing_dates.csv
    The two joined: for each month, category and chargeability area, the
    final action value, the dates-for-filing value, the chart USCIS accepted,
    and filing_value / filing_cutoff_date, the cut-off that governed filing
    an adjustment application that month. An applicant could file if their
    priority date was EARLIER than filing_cutoff_date, or the value was C.
    Before October 2015 there was one chart, so it governs. USCIS's page
    list starts in January 2016; for October to December 2015 the choice is
    the one USCIS announced at the time, as AILA reprinted it (EARLY_CHOICE
    below). Months before December 2001, which State's site no longer
    carries as bulletins, come from State's final action date histories
    (visa_final_action_history.csv, written by extract_visa_history.py;
    those files have no plain fifth-preference column). In the few cells where USCIS printed a different
    value than the bulletin's chart, uscis_differs is "yes" and the filing
    cut-off is the USCIS value, since USCIS decides when it accepts a filing.

The script stops if a bulletin yields no family or employment chart, if a
cell is not a date, C or U, or if the charts USCIS reprints disagree with
the bulletins in more than 1% of cells. Each disagreement is listed.
"""
import csv, re, sys, html, pathlib, datetime, collections
from html.parser import HTMLParser

ROOT = pathlib.Path(__file__).resolve().parent.parent
BULLETINS = (ROOT / "data" / "raw" / "state_visas" / "pages" / "content" / "travel" / "en" / "legal"
             / "visa-law0" / "visa-bulletin")
USCIS = ROOT / "data" / "raw" / "uscis_filing_charts" / "pages"
OUT = ROOT / "data" / "history"
MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august",
          "september", "october", "november", "december"]
MON3 = {m[:3].upper(): i + 1 for i, m in enumerate(MONTHS)}
DATE = re.compile(r"^(\d{1,2})\s*([A-Z]{3})[A-Z]*\s*(\d{2}|\d{4})$")
BOTH = ("final_action", "dates_for_filing")


class Tables(HTMLParser):
    """Every table in a page as rows of cell text, with the text around it.

    Tables nested inside a cell are returned as tables of their own and their
    text is left out of the outer cell: recent bulletins carry hidden one-cell
    tables (copy-and-paste debris) inside the real charts. "before" is the
    page text that precedes a table, "gap" only the text since the previous
    table ended, and "caption" any text inside the table ahead of its rows.
    """

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tables, self.stack, self.text, self.skip, self.mark = [], [], [], 0, 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.skip += 1
        elif tag == "table":
            t = {"rows": [], "cell": None, "caption": [],
                 "before": " ".join("".join(self.text[-400:]).split())[-600:],
                 "gap": " ".join("".join(self.text[self.mark:]).split())[-400:]}
            self.stack.append(t)
            self.tables.append(t)
        elif self.stack and tag == "tr":
            self.stack[-1]["rows"].append([])
        elif self.stack and tag in ("td", "th"):
            t = self.stack[-1]
            if not t["rows"]:
                t["rows"].append([])
            t["rows"][-1].append([])
            t["cell"] = t["rows"][-1][-1]
        elif tag in ("br", "p", "div"):
            self.handle_data(" ")

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.skip = max(0, self.skip - 1)
        elif tag == "table" and self.stack:
            self.stack.pop()
            if not self.stack:
                self.mark = len(self.text)
        elif self.stack and tag in ("td", "th"):
            self.stack[-1]["cell"] = None

    def handle_data(self, data):
        if self.skip:
            return
        if self.stack:
            if self.stack[-1]["cell"] is not None:
                self.stack[-1]["cell"].append(data)
            elif not self.stack[-1]["rows"]:
                self.stack[-1]["caption"].append(data)
        else:
            self.text.append(data)


def tables(source, heading="before"):
    """[(text introducing the table, rows)] for the tables in a page's HTML."""
    p = Tables()
    p.feed(source)
    out = []
    for t in p.tables:
        rows = [[" ".join("".join(c).replace("\xa0", " ").split()) for c in r] for r in t["rows"]]
        intro = t[heading] + " " + " ".join("".join(t["caption"]).split())
        out.append((intro, [r for r in rows if any(r)]))
    return out


def area(header):
    """A chargeability column heading in one fixed spelling."""
    h = " ".join(re.sub(r"[^A-Z ]", " ", header.upper()).split())
    if h.startswith("ALL CHARG"):
        return "ALL OTHER"
    if "CHINA" in h or h == "CH":
        return "CHINA"
    if h.replace(" ", "").startswith(("PHILIP", "PHILLIP")) or h == "PH":     # several misspellings
        return "PHILIPPINES"
    return {"IN": "INDIA", "ME": "MEXICO"}.get(h, h.replace(" MAINLAND BORN", ""))


def category(label, pref):
    """(code, label as printed). Codes are stable across the years' spellings."""
    raw = " ".join(label.split())
    s = " ".join(re.sub(r"[^a-z0-9 ]", " ", raw.lower()).split())
    for typo, right in (("progams", "programs"), ("employ ment", "employment"), ("employmentareas", "employment areas")):
        s = s.replace(typo, right)
    if pref == "family":
        m = re.match(r"^f?\s?(1|2a|2b|3|4)(st|nd|rd|th)?$", s)
        return ("F" + m[1].upper() if m else "", raw)
    if s.startswith("other worker"):
        return "EB3_OTHER_WORKERS", raw
    if "religi" in s:
        return "EB4_RELIGIOUS_WORKERS", raw
    if "schedule a" in s:
        return "SCHEDULE_A", raw
    if "translator" in s:
        return "IRAQI_AFGHAN_TRANSLATORS", raw
    if "iraqi" in s:
        return "IRAQIS_EMPLOYED_BY_US", raw
    # The fifth preference has been subdivided several ways, and the two charts
    # of one bulletin (and USCIS) word a subdivision differently, so each gets
    # one code whatever the wording.
    if s.startswith("5th") or "targeted" in s or "pilot" in s or "regional center" in s:
        if "unreserved" in s:
            if "including" in s:
                return "EB5_UNRESERVED", raw
            return ("EB5_UNRESERVED_I5_R5" if "i5" in s else "EB5_UNRESERVED_C5_T5"), raw
        for word, code in (("rural", "EB5_SET_ASIDE_RURAL"), ("high unemployment", "EB5_SET_ASIDE_HIGH_UNEMPLOYMENT"),
                           ("infrastructure", "EB5_SET_ASIDE_INFRASTRUCTURE"), ("non regional", "EB5_NON_REGIONAL_CENTER"),
                           ("targeted", "EB5_TARGETED_AREAS_REGIONAL_CENTERS"), ("regional center", "EB5_REGIONAL_CENTER"),
                           ("pilot", "EB5_PILOT_PROGRAMS")):
            if word in s:
                return code, raw
        return ("EB5" if s == "5th" else ""), raw
    m = re.match(r"^(1|2|3|4)(st|nd|rd|th)$", s)
    return ("EB" + m[1] if m else ""), raw


def cell(value, year):
    """(value as printed, ISO date or '') for a chart cell; None if it is neither."""
    v = " ".join(value.upper().replace(".", "").split())
    if v in ("C", "CURRENT"):
        return "C", ""
    if v in ("U", "UNAVAILABLE", "UNAVAILABE"):
        return "U", ""
    m = DATE.match(v)
    if not m or m[2] not in MON3:
        return None
    yy = int(m[3])
    if yy < 100:            # a priority date is never later than the bulletin itself
        yy += 2000 if 2000 + yy <= year + 1 else 1900
    try:
        d = datetime.date(yy, MON3[m[2]], int(m[1]))
    except ValueError:
        return None
    return f"{int(m[1]):02d}{m[2]}{str(yy)[2:]}", d.isoformat()


def charts(tabs, year, where, lenient=False):
    """[(preference, [areas], [(category label, [cells])], intro)] for each chart, in page order.

    lenient keeps a cell that is not a date, C or U as "?" + its text: USCIS
    writes notes such as "Use Dates for Filing Chart below" in cells.
    """
    out = []
    for intro, rows in tabs:
        hi = next((i for i, r in enumerate(rows) if any(c.upper().startswith("ALL CHARG") for c in r)), None)
        if hi is None:
            continue
        head = rows[hi]
        while head and not head[-1]:
            head = head[:-1]
        if any("DV" in c.upper() for c in head):
            continue            # the diversity visa table
        first = next(i for i, c in enumerate(head) if c.upper().startswith("ALL CHARG"))
        areas = [area(c) for c in head[first:]]
        label = " ".join(head[:first] + [r[0] for r in rows[hi + 1:hi + 2] if r]).lower()
        body = []
        for r in rows[hi + 1:]:
            while len(r) > len(areas) + 1 and not r[-1]:    # an extra empty cell at the end
                r = r[:-1]
            vals = r[-len(areas):] if len(r) > len(areas) else r[1:]
            if len(r) < 2 or not r[0] or not any(vals):
                continue
            if re.sub(r"[^a-z]", "", r[0].lower()) in ("family", "familysponsored", "employmentbased"):
                continue        # a section heading; April 2003 prints values beside it
            if len(vals) != len(areas):
                if any(cell(v, year) for v in vals if v):
                    sys.exit(f"FAIL: {where}: row has {len(vals)} values for {len(areas)} areas: {r}")
                continue
            parsed = [cell(v, year) if v else ("", "") for v in vals]     # a few cells are blank in the bulletin
            if any(p is None for p in parsed):
                if not lenient:
                    sys.exit(f"FAIL: {where}: unreadable cell in row {r}")
                parsed = [p or ("?" + v, "") for p, v in zip(parsed, vals)]
            body.append((" ".join(r[:len(r) - len(areas)]), parsed))
        if not body:
            continue
        labels = " ".join(b[0].lower() for b in body)
        pref = "family" if "famil" in label or re.search(r"\bf?2a\b", labels) else "employment"
        out.append((pref, areas, body, intro))
    return out


def bulletin_rows():
    rows, months = [], {}
    # Five bulletins are named visa-bulletin-<month>-<year>, without "for-". The two
    # other pages in these folders are notices about July 2007, not monthly bulletins.
    for path in sorted(BULLETINS.glob("*/visa-bulletin-*.html")):
        m = re.search(r"^visa-bulletin-(?:for-)?([a-z]+)-(\d{4})\.html$", path.name)
        if not m or m[1] not in MONTHS:
            sys.exit(f"FAIL: {path.name}: not a monthly bulletin name")
        month = f"{m[2]}-{MONTHS.index(m[1]) + 1:02d}"
        if month in months:
            sys.exit(f"FAIL: two bulletins for {month}: {months[month]} and {path.name}")
        months[month] = path.name
        found = charts(tables(path.read_text(encoding="utf-8", errors="replace")), int(m[2]), path.name)
        seen = collections.Counter()
        for pref, areas, body, intro in found:
            codes = [category(label, pref)[0] for label, _ in body]
            if len(set(codes)) != len(codes):
                sys.exit(f"FAIL: {path.name}: two rows of one chart share a category code: {codes}")
            seen[pref] += 1
            if seen[pref] > 2:
                sys.exit(f"FAIL: {path.name}: more than two {pref} charts")
            chart = BOTH[seen[pref] - 1]
            if chart == "dates_for_filing" and "filing" not in intro.lower() and "adjustment" not in intro.lower():
                sys.exit(f"FAIL: {path.name}: second {pref} chart is not introduced as a filing chart")
            for label, cells in body:
                code, raw = category(label, pref)
                for a, (value, iso) in zip(areas, cells):
                    rows.append({"bulletin_month": month, "preference": pref, "chart": chart, "category": code,
                                 "category_label": raw, "chargeability": a, "value": value, "cutoff_date": iso})
        if not seen["family"] or not seen["employment"]:
            sys.exit(f"FAIL: {path.name}: charts found {dict(seen)}")
        if month >= "2015-10" and (seen["family"] != 2 or seen["employment"] != 2):
            sys.exit(f"FAIL: {path.name}: expected two charts each from October 2015, found {dict(seen)}")
    return rows


def chart_named(text):
    """final_action or dates_for_filing for the last chart a heading or note names, else None."""
    found = re.findall(r"dates\s+for\s+filing|final\s+action\s+dates", text, flags=re.I)
    if not found:
        return None
    return "dates_for_filing" if found[-1].lower().startswith("dates") else "final_action"


def uscis_rows(bulletin):
    """The chart USCIS accepted for each month, category and area.

    Each USCIS page reprints the chart applicants must use, under a heading
    that names it. Some months it prints a separate chart for one category
    (F2A), or writes "Use Dates for Filing Chart below" in single cells, so
    the choice is recorded cell by cell. Every date USCIS reprints is checked
    against the bulletin's own chart.
    """
    lookup = {(r["bulletin_month"], r["chart"], r["preference"], r["category"], r["chargeability"]): r["value"]
              for r in bulletin}
    out, checked, differ, notes = [], 0, [], []
    for path in sorted(USCIS.glob("when-to-file-*.html")):
        text = path.read_text(encoding="utf-8", errors="replace")
        main = text[text.find("<main"):] if "<main" in text else text
        plain = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style).*?</\1>", " ", main))).split())
        m = re.search(r"Preference Visas:?\s*([A-Z][a-z]+)\s+(20\d\d)", plain)
        if not m:
            sys.exit(f"FAIL: {path.name}: no month in the page title")
        month = f"{m[2]}-{MONTHS.index(m[1].lower()) + 1:02d}"
        decided = {}
        for pref, areas, body, heading in charts(tables(main, "gap"), int(m[2]), path.name, lenient=True):
            chart = chart_named(heading)
            cats = [category(label, pref)[0] for label, _ in body]
            if chart is None:       # a heading that names no chart: see which bulletin chart it reprints
                score = {c: sum(lookup.get((month, c, pref, code, a)) == v for (_, cells), code in zip(body, cats)
                                for a, (v, _) in zip(areas, cells) if not v.startswith("?")) for c in BOTH}
                total = sum(not v.startswith("?") for _, cells in body for v, _ in cells)
                best = max(score.values())
                if best < 0.8 * total:
                    sys.exit(f"FAIL: {path.name} ({month}): {pref} chart matches neither bulletin chart "
                             f"({score} of {total}); heading: {heading[-120:]!r}")
                chart = "either" if score[BOTH[0]] == score[BOTH[1]] else max(BOTH, key=score.get)
                notes.append(f"{month} {pref}: heading names no chart; it reprints {chart} "
                             f"({best} of {total} cells agree)")
            for (label, cells), code in zip(body, cats):
                if not code:
                    sys.exit(f"FAIL: {path.name}: USCIS category with no code: {label!r}")
                for a, (value, _) in zip(areas, cells):
                    if value.startswith("?"):
                        use, shown = chart_named(value), ""
                        if use is None:
                            sys.exit(f"FAIL: {path.name}: cell note not understood: {value!r}")
                    else:
                        use, shown = chart, value
                        want = lookup.get((month, BOTH[0] if chart == "either" else chart, pref, code, a))
                        if want is not None:
                            checked += 1
                            if want != value:
                                differ.append(f"{month} {pref} {code} {a} ({chart}): USCIS {value}, bulletin {want}")
                    key = (pref, code, a)
                    if key not in decided or (not decided[key][1] and shown and decided[key][0] == use):
                        decided[key] = (use, shown)
        if not any(k[0] == "family" for k in decided) or not any(k[0] == "employment" for k in decided):
            sys.exit(f"FAIL: {path.name} ({month}): no chart found for both preferences")
        for (pref, code, a), (use, shown) in sorted(decided.items()):
            out.append({"month": month, "preference": pref, "category": code, "chargeability": a,
                        "chart": use, "uscis_value": shown, "source_page": path.name})
    for n in notes:
        print("  note:", n)
    return out, checked, differ


# USCIS announcements for the three months before its page list starts, as
# reprinted by AILA: Doc. No. 15101668 (October 2015, all filings), 15101670
# (November 2015, all filings), 15111331 (December 2015: family may use the
# filing chart, employment must use final action dates).
EARLY_CHOICE = {("2015-10", "family"): "dates_for_filing", ("2015-10", "employment"): "dates_for_filing",
                ("2015-11", "family"): "dates_for_filing", ("2015-11", "employment"): "dates_for_filing",
                ("2015-12", "family"): "dates_for_filing", ("2015-12", "employment"): "final_action"}


def history_rows(first_bulletin):
    """Months before the first bulletin held, from State's final action date histories."""
    path = OUT / "visa_final_action_history.csv"
    if not path.exists():
        print("visa_final_action_history.csv not found: run tools/extract_visa_history.py for the months before", first_bulletin)
        return []
    out = []
    with open(path, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r["month"] < first_bulletin:
                out.append({"month": r["month"], "preference": r["preference"], "category": r["category"],
                            "category_label": r["category_label"], "chargeability": r["chargeability"],
                            "final_action_value": r["value"], "final_action_date": r["cutoff_date"],
                            "dates_for_filing_value": "", "dates_for_filing_date": "",
                            "uscis_chart": "final_action", "basis": "only chart published (State's history file)",
                            "uscis_value": "", "uscis_differs": "",
                            "filing_value": r["value"], "filing_cutoff_date": r["cutoff_date"]})
    return out


def joined(bulletin, choices):
    pick = {(c["month"], c["preference"], c["category"], c["chargeability"]): (c["chart"], c["uscis_value"])
            for c in choices}
    held = {c["month"] for c in choices}
    general = collections.defaultdict(set)
    for c in choices:
        general[(c["month"], c["preference"])].add(c["chart"])
    cells, labels = collections.defaultdict(dict), {}
    for r in bulletin:      # the two charts sometimes spell one category differently: join on its code
        key = (r["bulletin_month"], r["preference"], r["category"], r["chargeability"])
        if r["chart"] in cells[key]:
            sys.exit(f"FAIL: {key}: two rows of the {r['chart']} chart share a category code")
        cells[key][r["chart"]] = (r["value"], r["cutoff_date"])
        labels.setdefault(key, r["category_label"])
    out = []
    for (month, pref, code, a), v in sorted(cells.items()):
        label = labels[(month, pref, code, a)]
        fa, df = v.get("final_action", ("", "")), v.get("dates_for_filing", ("", ""))
        chart, shown = pick.get((month, pref, code, a), ("", ""))
        if month < "2015-10":
            chart, basis = "final_action", "only chart published"
        elif chart:
            basis = "USCIS page"
        elif len(general.get((month, pref), ())) == 1:
            # USCIS leaves some categories out of its reprint; it names one chart for the preference
            chart, basis = next(iter(general[(month, pref)])), "USCIS chart for the other categories that month"
        elif month in held:
            basis = "not shown on the USCIS page"
        elif (month, pref) in EARLY_CHOICE:
            chart, basis = EARLY_CHOICE[(month, pref)], "USCIS announcement as reprinted by AILA"
        else:
            basis = "no USCIS page held"
        if chart == "either":       # USCIS reprinted a chart that is identical in both
            use = fa if fa == df else ("", "")
        else:
            use = fa if chart == "final_action" else df if chart == "dates_for_filing" else ("", "")
        differs = ""
        if shown and shown != use[0]:       # USCIS printed another value than the bulletin: USCIS governs filing
            differs, use = "yes", cell(shown, int(month[:4]))
        out.append({"month": month, "preference": pref, "category": code, "category_label": label, "chargeability": a,
                    "final_action_value": fa[0], "final_action_date": fa[1],
                    "dates_for_filing_value": df[0], "dates_for_filing_date": df[1],
                    "uscis_chart": chart, "basis": basis, "uscis_value": shown, "uscis_differs": differs,
                    "filing_value": use[0], "filing_cutoff_date": use[1]})
    return history_rows(min(r["bulletin_month"] for r in bulletin)) + out


def write(name, rows):
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / name, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"{name}: {len(rows)} rows")


def main():
    bulletin = bulletin_rows()
    unnamed = sorted({(r["preference"], r["category_label"]) for r in bulletin if not r["category"]})
    if unnamed:
        sys.exit(f"FAIL: category labels with no code: {unnamed}")
    choices, checked, differ = uscis_rows(bulletin)
    print(f"USCIS charts compared with the bulletins: {checked} cells, {len(differ)} differ")
    for d in differ:
        print("  ", d)
    if len(differ) > 0.01 * checked:
        sys.exit("FAIL: USCIS and the bulletins disagree in more than 1% of cells; the reading is probably wrong")
    write("visa_bulletin_dates.csv", bulletin)
    write("uscis_filing_chart_choice.csv", choices)
    write("adjustment_filing_dates.csv", joined(bulletin, choices))


if __name__ == "__main__":
    main()
