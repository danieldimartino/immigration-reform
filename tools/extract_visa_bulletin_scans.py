"""Read 1990s Visa Bulletin cut-off dates from HathiTrust's scans.

Usage:  python tools/extract_visa_bulletin_scans.py [--debug YYYY-MM]

A one-time extraction, like the other tools/extract_* scripts: not part of the
daily pipeline; stdlib only.

State's site carries no monthly Visa Bulletin older than December 2001.
HathiTrust holds scans of the printed bulletins (public domain, digitized by
Google from library copies). Its machine-read text of every page, with the
position of each word, is held verbatim in
data/raw/state_visas/third_party_hathitrust/ as one file per volume. This
script rebuilds each cut-off date table from the word positions: a row is the
words on one line, a column is the words under one country heading.

Writes data/history/visa_bulletin_scan_dates.csv: one row per bulletin
month, category and chargeability area that could be read, with the volume
and page it came from. The text is machine-read, so a cell can be misread or
missing; extract_visa_history.py compares this file with State's own history
files cell by cell.
"""
import csv, re, sys, html, pathlib, datetime, collections

ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw" / "state_visas" / "third_party_hathitrust"
OUT = ROOT / "data" / "history"

MONTHS = "JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split()
FULL = ["JANUARY", "FEBRUARY", "MARCH", "APRIL", "MAY", "JUNE", "JULY", "AUGUST", "SEPTEMBER", "OCTOBER",
        "NOVEMBER", "DECEMBER"]
# Letters the OCR writes in Cyrillic or Greek where the page has Latin ones.
LOOK = str.maketrans("АВСЕНКМОРТХУасеортху", "ABCEHKMOPTXYaceoptxy")
AREAS = {"CHINA": "CHINA", "INDIA": "INDIA", "MEXICO": "MEXICO", "PHILIPPINES": "PHILIPPINES",
         "DOMINICAN": "DOMINICAN REPUBLIC", "KOREA": "KOREA", "TAIWAN": "TAIWAN", "POLAND": "POLAND",
         "SALVADOR": "EL SALVADOR", "HONG": "HONG KONG", "VIETNAM": "VIETNAM", "HAITI": "HAITI",
         "JAMAICA": "JAMAICA", "COLOMBIA": "COLOMBIA", "GUYANA": "GUYANA", "PAKISTAN": "PAKISTAN"}
FAMILY = ["F1", "F2A", "F2B", "F3", "F4"]
EMPLOYMENT = ["EB1", "EB2", "EB3", "EB3_OTHER_WORKERS", "EB4", "EB4_RELIGIOUS_WORKERS", "EB5",
              "EB5_TARGETED_AREAS_REGIONAL_CENTERS", "EB5_PILOT_PROGRAMS"]


def value(text):
    """A table cell as the bulletins print it (C, U or 01JUL89), or None."""
    t = text.translate(LOOK).upper().replace(" ", "").strip(".,;:*'\"|")
    if t in ("C", "U"):
        return t
    m = re.fullmatch(r"([0-9OIlSBZ]{2})([A-Z0-9]{3})([0-9OIlSBZ]{2})", t)
    if not m:
        return None
    fix = str.maketrans("OIlSBZ", "011582")
    day, yr = m.group(1).translate(fix), m.group(3).translate(fix)
    mon = m.group(2).translate(str.maketrans("0158", "OISB"))
    if mon not in MONTHS or not 1 <= int(day) <= 31:
        return None
    return day + mon + yr


def iso(v, month):
    if v in ("C", "U"):
        return ""
    year = 1900 + int(v[5:])
    if year > int(month[:4]):       # cannot be: left for the comparison to flag
        return ""
    try:
        return datetime.date(year, MONTHS.index(v[2:5]) + 1, int(v[:2])).isoformat()
    except ValueError:
        return ""


def pages(path):
    src = path.read_text(encoding="utf-8")
    for part in re.split(r"\n<!--VOL ", src)[1:]:
        head, body = part.split("-->", 1)
        vol, _, seq = head.split()
        words = [(int(a), int(b), int(c), int(d), html.unescape(w)) for a, b, c, d, w in
                 re.findall(r'<span data-coords="(\d+) (\d+) (\d+) (\d+)" class="ocrx_word">(.*?)</span>', body)]
        size = re.search(r'data-coords="0 0 (\d+) (\d+)"[^>]*class="ocr_page"', body)
        yield vol, int(seq), words, (int(size.group(1)), int(size.group(2))) if size else None


def flipped(words, size):
    """The same words as if the page were turned the right way up (some pages were scanned upside down)."""
    w, h = size
    return [(w - c, h - d, w - a, h - b, t) for a, b, c, d, t in words]


def lines(words):
    """Words grouped into printed lines by vertical position, each line left to right."""
    out, cur, cy = [], [], None
    for w in sorted(words, key=lambda w: (w[1] + w[3]) / 2):
        y = (w[1] + w[3]) / 2
        if cy is not None and abs(y - cy) > 14:
            out.append(sorted(cur))
            cur, cy = [], None
        cur.append(w)
        cy = y if cy is None else (cy * (len(cur) - 1) + y) / len(cur)
    if cur:
        out.append(sorted(cur))
    return out


def cells(line):
    """(x centre, value) for each cell on a line; a date split in two words is rejoined."""
    out, i = [], 0
    while i < len(line):
        w = line[i]
        got = None
        for n in (3, 2, 1):
            group = line[i:i + n]
            if len(group) == n and all(group[k + 1][0] - group[k][2] < 45 for k in range(n - 1)):
                v = value("".join(g[4] for g in group))
                if v and (n == 1 or v not in ("C", "U")):
                    got = ((group[0][0] + group[-1][2]) / 2, v)
                    i += n
                    break
        if got:
            out.append(got)
        else:
            i += 1
    return out


def bulletin_month(ls, known):
    """The month a page belongs to: 'IMMIGRANT NUMBERS FOR AUGUST 1993' or a running head 'August 1993'."""
    for ln in ls[:14]:
        text = " ".join(w[4] for w in ln).translate(LOOK).upper()
        m = re.search(r"(?:NUMBERS FOR|^)\s*(" + "|".join(FULL) + r")[ ,]+(19\d\d|200\d)\s*$", text)
        if m:
            return f"{m.group(2)}-{FULL.index(m.group(1)) + 1:02d}"
    return known


def label(words):
    t = " ".join(w[4] for w in words).translate(LOOK).upper()
    t = re.sub(r"[^A-Z0-9 ]", "", t)
    for key, code in (("2A", "2A"), ("2B", "2B"), ("2 A", "2A"), ("2 B", "2B"), ("1ST", "1"), ("2ND", "2"),
                      ("3RD", "3"), ("4TH", "4"), ("5TH", "5"), ("OTHER", "OW"), ("CERTAIN", "RW"),
                      ("RELIGIOUS", "RW"), ("TARGET", "TEA"), ("PILOT", "PILOT")):
        if re.search(r"(^| )" + key + r"( |$)", t) or (len(key) > 4 and key in t):
            return code
    return ""


def tables(ls):
    """Yield (preference, column names by x, rows) for each cut-off table on a page."""
    rows = [(i, cells(ln)) for i, ln in enumerate(ls)]
    rows = [(i, c) for i, c in rows if len(c) >= 3]
    if not rows:
        return
    # split into tables: a gap of many lines between value rows starts a new table
    groups, cur = [], [rows[0]]
    for r in rows[1:]:
        if r[0] - cur[-1][0] > 6:
            groups.append(cur)
            cur = []
        cur.append(r)
    groups.append(cur)
    for g in groups:
        if len(g) < 3:
            continue
        xs = sorted(x for _, c in g for x, _ in c)
        centres, bunch = [], [xs[0]]
        for x in xs[1:]:
            if x - bunch[-1] > 110:
                centres.append(sum(bunch) / len(bunch))
                bunch = []
            bunch.append(x)
        centres.append(sum(bunch) / len(bunch))
        if not 4 <= len(centres) <= 8:
            continue
        first, last = g[0][0], g[-1][0]
        names = {}
        for ln in ls[max(0, first - 9):first]:      # the heading lines above the first row
            for w in ln:
                t = re.sub(r"[^A-Z]", "", w[4].translate(LOOK).upper())
                if t in AREAS:
                    k = min(range(len(centres)), key=lambda k: abs(centres[k] - (w[0] + w[2]) / 2))
                    if k and abs(centres[k] - (w[0] + w[2]) / 2) < 200:
                        names[k] = AREAS[t]
        if len(names) < len(centres) - 1:
            continue
        names[0] = "ALL OTHER"
        left = centres[0] - 160
        near = " ".join(w[4] for ln in ls[max(0, first - 9):last + 1] for w in ln if w[2] < left).translate(LOOK).upper()
        out = []
        for i, c in g:
            lab = label([w for w in ls[i] if w[2] < left])
            vals = {}
            for x, v in c:
                k = min(range(len(centres)), key=lambda k: abs(centres[k] - x))
                vals[k] = v
            out.append([lab, vals, i])
        labs = [r[0] for r in out]
        if "2A" in labs or "2B" in labs or "FAM" in near:
            pref = "family"
        elif "EMPLOY" in near or "OW" in labs or "RW" in labs or "5" in labs:
            pref = "employment"
        else:
            continue
        yield pref, names, out


def assign(pref, rows):
    """Category code for each row: from its label, else from its place between labelled rows."""
    order = FAMILY if pref == "family" else EMPLOYMENT
    by = ({"1": "F1", "2A": "F2A", "2B": "F2B", "3": "F3", "4": "F4"} if pref == "family" else
          {"1": "EB1", "2": "EB2", "3": "EB3", "OW": "EB3_OTHER_WORKERS", "4": "EB4", "RW": "EB4_RELIGIOUS_WORKERS",
           "5": "EB5", "TEA": "EB5_TARGETED_AREAS_REGIONAL_CENTERS", "PILOT": "EB5_PILOT_PROGRAMS"})
    codes = [by.get(r[0], "") for r in rows]
    # a table read whole, top to bottom, needs no labels at all
    if len(rows) == len(order) or (pref == "employment" and len(rows) == len(order) - 1):
        want = order[:len(rows)]
        if all(not c or c == w for c, w in zip(codes, want)):
            return want
    # otherwise fill a gap only where the rows on both sides pin it down
    for i, c in enumerate(codes):
        if c:
            continue
        before = next((codes[j] for j in range(i - 1, -1, -1) if codes[j]), None)
        dist_b = next((i - j for j in range(i - 1, -1, -1) if codes[j]), None)
        after = next((codes[j] for j in range(i + 1, len(codes)) if codes[j]), None)
        dist_a = next((j - i for j in range(i + 1, len(codes)) if codes[j]), None)
        if before and after and order.index(after) - order.index(before) == dist_a + dist_b:
            codes[i] = order[order.index(before) + dist_b]
        elif before is None and after and order.index(after) == dist_a and i == 0 + (order.index(after) - dist_a):
            codes[i] = order[i]
    if len(set(c for c in codes if c)) != len([c for c in codes if c]):
        return [""] * len(rows)
    return codes


def main():
    debug = sys.argv[2] if len(sys.argv) > 2 and sys.argv[1] == "--debug" else None
    files = sorted(RAW.glob("*.txt"))
    if not files:
        sys.exit(f"FAIL: no volume text in {RAW}")
    best = {}
    for path in files:
        month = None
        for vol, seq, words, size in pages(path):
            ls = lines(words)
            found = list(tables(ls))
            if not found and size:
                turned = lines(flipped(words, size))
                found = list(tables(turned))
                if found:
                    ls = turned
            month = bulletin_month(ls, month)
            if not month:
                continue
            for pref, names, rows in found:
                codes = assign(pref, rows)
                if debug == month:
                    print(vol, seq, pref, names)
                    for (lab, vals, _), code in zip(rows, codes):
                        print("   ", lab or "-", code or "?", [vals.get(k, "") for k in sorted(names)])
                for (lab, vals, _), code in zip(rows, codes):
                    if not code:
                        continue
                    for k, area in names.items():
                        if k in vals:
                            key = (month, pref, code, area)
                            # a month can be scanned in two volumes: keep the first reading, note a conflict
                            if key in best and best[key]["value"] != vals[k]:
                                best[key]["conflict"] = "yes"
                            best.setdefault(key, {"month": month, "preference": pref, "category": code,
                                                  "chargeability": area, "value": vals[k],
                                                  "cutoff_date": iso(vals[k], month), "conflict": "",
                                                  "volume": vol, "page_seq": seq})
    rows = [best[k] for k in sorted(best)]
    if debug:
        return
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "visa_bulletin_scan_dates.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    months = sorted({r["month"] for r in rows})
    per = collections.Counter(r["month"] for r in rows)
    print(f"visa_bulletin_scan_dates.csv: {len(rows)} cells, {len(months)} months, {months[0]} to {months[-1]}")
    thin = [m for m in months if per[m] < 40]
    if thin:
        print("  months with fewer than 40 cells read:", ", ".join(f"{m} ({per[m]})" for m in thin))


if __name__ == "__main__":
    main()
