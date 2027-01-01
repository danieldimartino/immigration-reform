"""Green cards by detailed class of admission outside the family and employment lines,
and the Cuban Adjustment Act counted apart from refugees.

One-time reader (rerun when a new yearbook edition is added to the archive). It
reads the Yearbook of Immigration Statistics tables already held, exactly as INS
and DHS published them, in data/raw/ohss_yearbook, and writes two files to
data/history. Nothing is downloaded and nothing is unpacked to disk. The file
readers (zip members, the old binary .xls format, cell values) are the ones in
tools/extract_lpr_classes_history.py, imported from there.

Run:  python tools/extract_lpr_detailed_classes.py                (under a minute)
      python tools/extract_lpr_detailed_classes.py --classes      (also lists every class with its
                                                                    codes and suggested group)
      python tools/extract_lpr_detailed_classes.py --print-check  (also looks every line up in the
                                                                    printed yearbooks; ten minutes)
The files are written only if every check passes; otherwise the exit code is 1.

See the long comment above each part for what is read and how. In short:

    green_cards_detailed_classes.csv   one row per printed line (and per printed subtotal) of the
                                       detailed class-of-admission table that is not an immediate
                                       relative, family preference or EB-1/2/3/5 line, FY1996-2024
    green_cards_cuban_adjustment.csv   one row per fiscal year, FY1991-2024: the Cuban Adjustment
                                       Act lines, and the refugee and asylee totals printed beside them
"""
from __future__ import annotations

import csv
import re
import sys
from pathlib import Path

import pdfplumber

sys.path.insert(0, str(Path(__file__).resolve().parent))
from extract_lpr_classes_history import (DETAILED, OUT, RAW, ROOT, ROUNDED_FROM, WITHHELD,  # noqa: E402
                                         cell, file_bytes, source_name, squash, table_rows, xls_sheets)
from extract_sij_green_cards import OLDER, shape  # noqa: E402

# Fiscal year -> (file, zip member) of that year's detailed table. FY1994 and FY1995 are
# listed in OLDER too, but they are scans whose machine-read text drops digits and dashes;
# this tool does not read them (see NOT_READ).
SOURCES = {fy: src for fy, src in {**DETAILED, **OLDER}.items() if fy >= 1996}
NOT_READ = {
    1994: "the 1994 yearbook is a scan; its machine-read text is not reliable enough for a table of 300 lines",
    1995: "the 1995 yearbook is a scan; its machine-read text is not reliable enough for a table of 300 lines",
}

CODE = r"[A-Z][A-Z0-9]\d"
# A line ends in its class code(s): "(CU6)", "( SD1)", "DV6)" (FY2003 lost a bracket), "(Z13)4" (a footnote mark).
CODES_AT_END = re.compile(rf"(?:\(|\s)\s*({CODE}(?:\s*,\s*{CODE})*)\s*\)\s*\d?$")
FOOTNOTE = re.compile(r"^(D |- |X |Notes?:|NOTE:|Source:|\d/? [A-Z])")
GENERIC = re.compile(r"(New arrivals|Adjustments?)\b", re.I)     # "New arrivals (AM1)", "Adjustments (SL6)"


class Node:
    """One printed row: its wording, its figures, and the rows printed beneath it that add up to it."""

    def __init__(self, label, values, blank=False):
        self.label, self.values, self.blank = label, values, blank
        m = CODES_AT_END.search(label)
        self.codes = re.findall(CODE, m.group(1)) if m else []
        self.children, self.parent = [], None

    def nums(self):
        return [0 if v in (None, WITHHELD) else v for v in self.values]

    def headings(self):
        out, n = [], self.parent
        while n is not None:
            out.append(n.label)
            n = n.parent
        return out[::-1]

    def walk(self):
        yield self
        for c in self.children:
            yield from c.walk()


# --------------------------------------------------------------------------
# Reading a table into rows, top to bottom
# --------------------------------------------------------------------------

def layout(fy):
    """How the edition prints the table: figure columns and how headings are told from lines."""
    if fy >= 2005:
        return {"columns": ("total", "adjustments", "new_arrivals"), "headings": "wording", "width": (3,)}
    if fy >= 2002:
        return {"columns": ("total", "adjustments", "new_arrivals"), "headings": "wording", "width": (3,)}
    if fy >= 1999:      # all immigrants, new arrivals, adjustments; each total, principals, derivatives
        return {"columns": ("total", None, None, "new_arrivals", None, None, "adjustments", None, None),
                "headings": "sums", "width": (9,)}
    return {"columns": ("total",), "headings": "sums", "width": (7, 8)}      # total, then regions of birth


# A label cell that holds a number in the spreadsheet: (fiscal year, the cell) -> the wording of the
# same row in the printed yearbook. FY2000: the row after "Spouses of HK1, HK6 (HK2)" has 35 where its
# label should be; the PDF of the 2000 yearbook prints "Children of HK1, HK6 (HK3) 5 - 5 5 - 5 - - -".
LABEL_REPAIRS = {(2000, 35.0): "Children of HK1, HK6 (HK3)"}


def sheet_nodes(fy):
    s = shape(fy)
    rows = table_rows(*SOURCES[fy], s["sheets"], s["title"])
    where = source_name(*SOURCES[fy])
    start = next((i for i, r in enumerate(rows) if r and isinstance(r[0], str)
                  and re.match(r"Total,\s+all immigrants", squash(r[0]), re.I)), None)
    if start is None:
        raise SystemExit(f"FAIL: {where}: no 'Total, all immigrants' row")
    columns = [c for c in range(1, len(rows[start])) if rows[start][c] is not None and squash(rows[start][c]) != ""]
    if len(columns) not in layout(fy)["width"]:
        raise SystemExit(f"FAIL: {where}: {len(columns)} figure columns, expected {layout(fy)['width']}")
    head = " ".join(squash(v) for r in rows[max(0, start - 8):start] for v in r if v is not None).lower()
    wanted = (["total", "adjustments", "new arrivals"] if fy >= 2002 else
              ["total", "principals", "derivatives", "new arrivals", "adjustments"] if fy >= 1999 else
              ["total", "europe", "asia", "africa", "oceania", "america"])
    if any(w not in head for w in wanted) or (fy >= 2002 and head.index("adjustments") > head.index("new arrivals")) \
            or (1999 <= fy <= 2001 and head.index("new arrivals") > head.index("adjustments")):
        raise SystemExit(f"FAIL: {where}: unexpected column headings {head[:200]!r}")
    out, prefix = [], ""
    for r in rows[start:]:
        # The label is the row's first cell (FY2002 indents by moving it one or two columns right).
        first = next((c for c in range(min(len(r), columns[0])) if r[c] is not None and squash(r[c]) != ""), None)
        if first is None:
            if any(v is not None and squash(v) != "" for v in r):
                raise SystemExit(f"FAIL: {where}: figures with no label: {r[:10]}")
            continue
        if not isinstance(r[first], str):
            if (fy, r[first]) not in LABEL_REPAIRS:
                raise SystemExit(f"FAIL: {where}: a figure where a label should be: {r[:4]}")
            label = LABEL_REPAIRS[fy, r[first]]
        else:
            label = squash(r[first])
        cells = [r[c] if c < len(r) and r[c] is not None and squash(r[c]) != "" else None for c in columns]
        if cells[0] is None:
            if any(v is not None and squash(v) != "-" for v in cells):
                raise SystemExit(f"FAIL: {where}: row with figures but no total: {label!r} {cells}")
            if FOOTNOTE.match(label) and not prefix:
                break
            if CODES_AT_END.search(label):                  # FY2002 prints a few lines with no figures at all
                out.append(Node((prefix + " " + label).strip(), [], blank=True))
                prefix = ""
            else:                                           # a label printed on two or three lines
                prefix = (prefix + " " + label).strip()
            continue
        out.append(Node((prefix + " " + label).strip(), [cell(v) for v in cells]))
        prefix = ""
    return out


PAGE_FURNITURE = re.compile(r"(TABLE 5\.|Table 7\.|FISCAL YEAR \d{4}|PERSONS OBTAINING|North South$|Type and class of "
                            r"admission|America America$|Adjustments New$|See footnotes|Office of Immigration "
                            r"Statistics|\d+$|\d+ Office of)")
FIGURE = r"(?:\d[\d,]*|-|D|X)"


def pdf_nodes(fy):
    """The same rows from a typeset yearbook PDF (FY1997, FY2012): 'label ....... 1,234 56 -'."""
    s = shape(fy)
    local_path = SOURCES[fy][0]
    width = max(layout(fy)["width"])
    out, prefix, found, done = [], "", False, False
    with pdfplumber.open(RAW / local_path) as pdf:
        for page in pdf.pages[15:60]:
            text = page.extract_text() or ""
            head = squash(text[:500]).upper()
            if not all(w.upper() in head for w in s["title"]):
                if found:
                    break
                continue
            found = True
            for raw in text.splitlines():
                line = squash(re.sub(r"\.(\s?\.)+", " ", re.sub(r"\(cid:\d+\)", " ", raw)))
                line = re.sub(r"[‐-―−�]", "-", line)
                if not line or PAGE_FURNITURE.match(line):
                    continue
                m = re.match(rf"(.+?)((?:\s+{FIGURE})+)$", line)
                figures = m.group(2).split() if m else []
                if len(figures) < width:
                    if FOOTNOTE.match(line) and not prefix:
                        done = True
                        break
                    prefix = (prefix + " " + line).strip()
                    continue
                extra = figures[:len(figures) - width]        # a footnote mark printed after the label
                label = (prefix + " " + m.group(1) + " " + " ".join(extra)).strip()
                out.append(Node(label, [cell(v) for v in figures[-width:]]))
                prefix = ""
            if done:
                break
    if not out or not re.match(r"Total,\s+all immigrants", out[0].label, re.I):
        raise SystemExit(f"FAIL: {local_path}: the table's first row is not 'Total, all immigrants'")
    return out


def nodes(fy):
    return pdf_nodes(fy) if SOURCES[fy][0].lower().endswith(".pdf") else sheet_nodes(fy)


# --------------------------------------------------------------------------
# From rows to blocks. FY2002 on: headings are known by their wording.
# --------------------------------------------------------------------------

ORDINAL = re.compile(r"^(First|Second|Third|Fourth|Fifth): ")
B_SECOND = re.compile(r"^Total, (\d(st|nd|rd|th) preference|refugees|asylees)$")
STANDALONE = {"NA3"}        # "Children born abroad to alien residents": a line of its own, under no heading


def blocks_by_wording(fy, rows, where):
    """(root, [top-level nodes]). Each line hangs under the heading printed above it."""
    root, body = rows[0], rows[1:]
    if fy <= 2004:              # Table 5 opens with a summary; the detail starts at "Total, family preferences"
        start = [i for i, n in enumerate(body) if re.match(r"Total, family preferences$", n.label)]
        if len(start) != 1:
            raise SystemExit(f"FAIL: {where}: no single 'Total, family preferences' row")
        body = body[start[0]:]
    top = second = None
    for n in body:
        if n.codes:
            if set(n.codes) & STANDALONE:
                n.parent = root
                root.children.append(n)
                top = second = None
                continue
            holder = second or top
            if holder is None:
                raise SystemExit(f"FAIL: {where}: line with no heading above it: {n.label!r}")
            n.parent = holder
            holder.children.append(n)
            continue
        if fy <= 2004 and not n.label.startswith("Total,"):
            raise SystemExit(f"FAIL: {where}: neither a 'Total, ...' heading nor a line with a class code: {n.label!r}")
        if fy >= 2005:
            is_second = ORDINAL.match(n.label) is not None or (
                n.label in ("Refugees", "Asylees") and top is not None and top.label == "Refugees and asylees")
        else:
            is_second = B_SECOND.match(n.label) is not None
        if is_second:
            if top is None:
                raise SystemExit(f"FAIL: {where}: {n.label!r} has no heading above it")
            n.parent = top
            top.children.append(n)
            second = n
        else:
            n.parent = root
            root.children.append(n)
            top, second = n, None
    return root, list(root.children)


# --------------------------------------------------------------------------
# To FY2001: headings are found by arithmetic. No cell is withheld in these
# editions, so a heading is a row whose following rows add up to it in every
# column (seven to nine columns, so a chance match is not a worry).
# --------------------------------------------------------------------------

# Headings whose printed lines fall short of the printed heading: (fiscal year, wording) -> people.
# Each was looked at by hand; the note is carried into the file.
UNPRINTED = {
    (1996, "Total, refugee and asylee adjustments"): (
        5, "the lines printed add up to 5 fewer (all born in Asia); Table 31 of the same edition shows 5 people "
           "under the Indochinese Refugee Act in FY1996, a line this table does not print"),
}


def forest_by_sums(rows, fy=None, loose=None):
    """
    Rows -> the rows that stand alone, each with the rows beneath it hung on it. A heading must add
    up in every column. Where the table itself is off in one region column (a misprint: the Total
    column still adds up), the heading is accepted on its Total column alone and reported in `loose`.
    """
    memo = {}

    def attempt(i, columns):
        node, target = rows[i], rows[i].nums()
        acc, j, kids = [0] * len(target), i + 1, []
        while j < len(rows):
            kid = rows[j]
            if kid.blank or len(kid.values) != len(target) or (node.codes and not GENERIC.match(kid.label)):
                break
            nxt = [a + b for a, b in zip(acc, kid.nums())]
            if any(nxt[c] > target[c] for c in columns):
                break
            _, j2 = parse(j)
            acc, j = nxt, j2
            kids.append(kid)
            if all(acc[c] == target[c] for c in columns):
                return kids, j, acc
        if (fy, node.label) in UNPRINTED and kids and target[0] - acc[0] == UNPRINTED[fy, node.label][0]:
            return kids, j, target
        return None

    def parse(i):
        if i in memo:
            return memo[i]
        node, target = rows[i], rows[i].nums()
        result = (None, i + 1)                                          # a line
        # "New arrivals (SM2)" followed by "Adjustments (SM7)" with the same figures is two lines, not a
        # heading and its line. The FY2000 table prints codes on a few headings ("Employees of U.S.
        # government abroad (SE1)" over "New arrivals (SE1)", "Adjustments (SE6)"): those are headings.
        if any(target) and not node.blank and not (node.codes and GENERIC.match(node.label)):
            memo[i] = result                    # while this row is being tried it is not its own child
            hit = attempt(i, range(len(target)))
            if hit is None and not node.codes:
                hit = attempt(i, [0])
                if hit is not None and loose is not None:
                    loose.append((node.label, target, hit[2]))
            if hit is not None and node.codes and not set(node.codes) & {c for k in hit[0] for c in k.codes}:
                hit = None
            if hit is not None:
                result = (hit[0], hit[1])
        memo[i] = result
        return result

    index = {id(n): i for i, n in enumerate(rows)}

    def build(i):
        kids, nxt = parse(i)
        for kid in kids or []:
            build(index[id(kid)])
            kid.parent = rows[i]
            rows[i].children.append(kid)
        if kids:
            rows[i].codes = []
        return rows[i], nxt

    roots, i = [], 0
    while i < len(rows):
        node, i = build(i)
        roots.append(node)
    return roots


GROUP = re.compile(r"^Total,? (not )?subject to (the numerical cap|world-?wide numerical limits)", re.I)


def blocks_by_summary(fy, rows, where, loose=None):
    """
    (root, [top-level nodes]). The table prints its own list of blocks: under "Total, subject to
    world-wide numerical limits" and "Total, not subject to ..." come one line per block, and the
    blocks follow in the same order, each headed by a row with the same figures. A block that is
    not family or employment must then parse into one heading whose lines add up to it.
    """
    root = rows[0]
    groups, i = [], 1
    while i < len(rows):
        n = rows[i]
        if not GROUP.match(n.label):
            i += 1
            continue
        target, acc, j = n.nums(), [0] * len(n.values), i + 1
        while j < len(rows) and acc != target and not any(a > t for a, t in zip(acc, target)):
            acc = [a + b for a, b in zip(acc, rows[j].nums())]
            j += 1
        if acc != target:               # no list of blocks under this heading (FY1996, second half)
            groups.append((i, None))
            i += 1
            continue
        if not all(GENERIC.match(line.label) for line in rows[i + 1:j]):     # not the arrivals/adjustments split
            groups.append((i, j))
        i = j
    if len(groups) != 2:
        raise SystemExit(f"FAIL: {where}: {len(groups)} summaries of blocks, expected 2")
    if [a + b for a, b in zip(rows[groups[0][0]].nums(), rows[groups[1][0]].nums())] != root.nums():
        raise SystemExit(f"FAIL: {where}: the two summaries do not add up to 'Total, all immigrants'")
    blocks = []
    for g, (gi, gj) in enumerate(groups):
        limit = groups[g + 1][0] if g + 1 < len(groups) else len(rows)
        if gj is None:                  # the blocks follow the heading directly and must add up to it
            roots = forest_by_sums(rows[gi:limit], fy, loose)
            if len(roots) != 1:
                raise SystemExit(f"FAIL: {where}: the blocks under {rows[gi].label!r} do not add up to it: "
                                 f"{[r.label for r in roots][:6]}")
            blocks += roots[0].children
            continue
        starts, pos = [], gj
        for line in rows[gi + 1:gj]:
            hit = next((k for k in range(pos, limit) if not rows[k].blank and rows[k].nums() == line.nums()), None)
            if hit is None:
                raise SystemExit(f"FAIL: {where}: no block for the summary line {line.label!r}")
            starts.append(hit)
            pos = hit + 1
        if starts[0] != gj:
            raise SystemExit(f"FAIL: {where}: rows after the summary under {rows[gi].label!r} belong to no block")
        for k, line in enumerate(rows[gi + 1:gj]):
            end = starts[k + 1] if k + 1 < len(starts) else limit
            head = rows[starts[k]]
            if KIND_FAMILY.search(head.label) or KIND_IMMEDIATE.search(head.label):
                blocks.append(head)                         # only its total is used
                continue
            roots = forest_by_sums(rows[starts[k]:end], fy, loose)
            if len(roots) != 1:
                raise SystemExit(f"FAIL: {where}: the block {head.label!r} does not add up to its heading: "
                                 f"{[r.label for r in roots][:6]}")
            blocks.append(roots[0])
    for b in blocks:
        b.parent = root
    root.children = blocks
    return root, blocks


KIND_IMMEDIATE = re.compile(r"immediate relatives of U\.S\. citizens", re.I)
KIND_FAMILY = re.compile(r"family(-sponsored)? preferences", re.I)
KIND_EMPLOYMENT = re.compile(r"employment(-based)? preferences", re.I)
EB4_HEADING = re.compile(r"^(Fourth: |Total, 4th preference$|Total, employment 4th preference)")


def read_year(fy, loose=None):
    """(root, top-level blocks, EB-4 heading) of one fiscal year's table."""
    where = source_name(*SOURCES[fy])
    rows = nodes(fy)
    if layout(fy)["headings"] == "wording":
        root, blocks = blocks_by_wording(fy, rows, where)
    else:
        root, blocks = blocks_by_summary(fy, rows, where, loose)
    kinds = [("immediate" if KIND_IMMEDIATE.search(b.label) else "family" if KIND_FAMILY.search(b.label)
              else "employment" if KIND_EMPLOYMENT.search(b.label) else "outside") for b in blocks]
    for kind in ("immediate", "family", "employment"):
        if kinds.count(kind) != 1:
            raise SystemExit(f"FAIL: {where}: {kinds.count(kind)} blocks of kind {kind}")
    employment = blocks[kinds.index("employment")]
    eb4 = [n for n in employment.children if EB4_HEADING.match(n.label)]
    if len(eb4) != 1:
        raise SystemExit(f"FAIL: {where}: {len(eb4)} fourth-preference headings under {employment.label!r}")
    return root, list(zip(kinds, blocks)), eb4[0]


# --------------------------------------------------------------------------
# What each class code is, in plain words, and a suggested group for the site.
# The group is this tool's suggestion only (the yearbook has no such grouping):
#   humanitarian  people admitted or allowed to stay for protection or hardship
#   other         the diversity lottery, the 1986 legalization, and classes that are none of the rest
#   employment    people admitted because of a job: the lines of the fourth employment preference
#                 (EB-4) that are about work, and two small work laws outside the preferences
# A code not listed here stops the run, so a new class cannot slip in unnamed.
# --------------------------------------------------------------------------

HUMANITARIAN, OTHER_GROUP, WORK = "humanitarian", "other", "employment"
CLASSES = [     # (codes as a regular expression, plain name, suggested group, why)
    (r"CU\d", "Cuban Adjustment Act", HUMANITARIAN,
     "Cubans admitted or paroled who adjust after a year; DHS prints them inside Refugees"),
    (r"RE\d", "Refugees (Refugee Act of 1980)", HUMANITARIAN, "refugees adjusting after a year"),
    (r"IC\d", "Indochinese refugees (1977 act)", HUMANITARIAN, "refugee law"),
    (r"R86", "Refugee parolees (1978 act)", HUMANITARIAN, "refugee law"),
    (r"M93", "Hungarian refugees (1958 act)", HUMANITARIAN, "refugee law"),
    (r"LR\d", "Liberian Refugee Immigration Fairness", HUMANITARIAN,
     "Liberians long in the country under temporary protection; DHS prints them inside Refugees"),
    (r"AS\d", "Asylees", HUMANITARIAN, "asylees adjusting after a year"),
    (r"GA\d", "Iraqi asylees processed in Guam", HUMANITARIAN, "asylee law"),
    (r"SY\d", "Syrian asylees", HUMANITARIAN, "asylee law"),
    (r"LA6", "Parolees, Soviet and Indochinese", HUMANITARIAN, "paroled in after being denied refugee status"),
    (r"ID6", "Parolees, Indochinese", HUMANITARIAN, "paroled in after being denied refugee status"),
    (r"PH6", "Parolees, Polish and Hungarian", HUMANITARIAN, "paroled in after being denied refugee status"),
    (r"HH6", "Haitian parolees (Help HAITI Act of 2010)", HUMANITARIAN, "orphans paroled in after the 2010 earthquake"),
    (r"NC\d", "NACARA section 202 (Nicaraguans and Cubans)", HUMANITARIAN,
     "relief for people who fled Nicaragua and Cuba"),
    (r"H[A-E]\d", "Haitian Refugee Immigration Fairness Act (HRIFA)", HUMANITARIAN,
     "relief for Haitian asylum applicants and parolees"),
    (r"Z13", "Cancellation of removal or suspension of deportation", HUMANITARIAN,
     "relief from deportation granted for hardship"),
    (r"Z14", "Cancellation of removal, battered spouses and children (VAWA)", HUMANITARIAN,
     "relief from deportation for victims of abuse"),
    (r"Z15", "Cancellation of removal, NACARA section 203", HUMANITARIAN,
     "relief from deportation for Salvadorans, Guatemalans and former Soviet bloc nationals"),
    (r"Z56", "Suspension of deportation, crewmen", HUMANITARIAN, "printed under cancellation of removal"),
    (r"CH6", "Cuban and Haitian entrants (1986 act)", HUMANITARIAN, "the 1980 boatlift arrivals"),
    (r"AM\d", "Amerasians born in Vietnam", HUMANITARIAN, "children of U.S. servicemen and their families"),
    (r"DT\d", "Displaced Tibetans", HUMANITARIAN, "Tibetans living in exile in India or Nepal"),
    (r"ST\d", "Victims of human trafficking (T visa)", HUMANITARIAN, "protection for victims"),
    (r"SU\d", "Victims of crimes (U visa)", HUMANITARIAN, "protection for victims"),
    (r"S[IQ]\d|CQ\d", "Iraqi and Afghan special immigrants", HUMANITARIAN,
     "people endangered by their work for the United States; printed inside EB-4 in FY2007-2009 and outside "
     "the employment preferences since (could also be called employment)"),
    (r"SL\d", "Special immigrant juveniles", HUMANITARIAN,
     "children a court found abused, abandoned or neglected; counted inside EB-4 by law"),
    (r"DV\d", "Diversity lottery", OTHER_GROUP, "the lottery"),
    (r"AA\d", "Diversity transition (1990 Act)", OTHER_GROUP, "the lottery that came before the diversity program"),
    (r"W[123]6|S[12]6", "1986 legalization (IRCA)", OTHER_GROUP, "amnesty of 1986, residents and farm workers"),
    (r"W46", "1986 legalization, late applicants", OTHER_GROUP, "amnesty of 1986"),
    (r"LB\d|CB\d", "1986 legalization, spouses and children", OTHER_GROUP,
     "family of people legalized in 1986 (could also be called family)"),
    (r"Z33|Z03|Z66", "Registry (residents since before 1972)", OTHER_GROUP, "long residence"),
    (r"NA3", "Children born abroad to permanent residents", OTHER_GROUP,
     "printed outside every category (could also be called family)"),
    (r"X[AEFNR]3", "Children born after the parent's visa was issued", OTHER_GROUP,
     "follow whatever the parent's visa was; DHS prints them under Other"),
    (r"XB3", "Presumed lawfully admitted", OTHER_GROUP, "a records class"),
    (r"S13", "American Indians born in Canada", OTHER_GROUP, "a right under an old treaty"),
    (r"DS1", "Born in the United States to foreign diplomats", OTHER_GROUP, "neither family, work nor protection"),
    (r"Z43", "Private bills", OTHER_GROUP, "acts of Congress for one person"),
    (r"Z83", "Foreign government officials (section 13)", OTHER_GROUP, "diplomats who cannot go home"),
    (r"HK\d", "Employees of U.S. businesses in Hong Kong (1990 Act)", WORK,
     "admitted for a job under a special law, printed outside the preferences (could also be called other)"),
    (r"RN\d", "Former H-1 nurses (1989 act)", WORK,
     "admitted for a job under a special law, printed outside the preferences (could also be called other)"),
    (r"SD\d", "Ministers of religion", WORK, "EB-4, a job"),
    (r"SR\d", "Religious workers", WORK, "EB-4, a job"),
    (r"SE\d", "U.S. government employees abroad", WORK, "EB-4, a job"),
    (r"GV\d", "U.S. government employees abroad (GRATEFUL Act)", WORK, "EB-4, a job"),
    (r"S[FGH]\d", "Panama Canal employees", WORK, "EB-4, a job"),
    (r"SK\d", "Retired employees of international organizations", WORK, "EB-4, a job"),
    (r"SN\d", "Retired NATO civilian employees", WORK, "EB-4, a job"),
    (r"SM\d", "U.S. Armed Forces members", WORK, "EB-4, service"),
    (r"BC\d", "International broadcasters", WORK, "EB-4, a job"),
    (r"SJ\d", "Foreign medical graduates", WORK, "EB-4, a job"),
    (r"SC\d", "Former U.S. citizens (special immigrants)", WORK,
     "inside EB-4 and never more than 2 people a year: left where DHS counts it"),
]
# Lines printed without a code: (wording, wording of the heading above it) -> the code to file it with.
UNCODED_LINES = [
    (r"Children born abroad to alien residents$", r"", "NA3"),
    (r"Unknown$", r"asylees", "AS6"),
    (r"Unknown$", r"Cancellation of removal", "Z13"),
]


def class_of(code):
    found = [(name, group) for pattern, name, group, _ in CLASSES if re.fullmatch(pattern, code)]
    if len(found) != 1:
        raise SystemExit(f"FAIL: class code {code} matches {len(found)} entries of CLASSES")
    return found[0]


def classify(node):
    """(plain name, suggested group) of a line."""
    if node.codes:
        found = {class_of(c) for c in node.codes}
        if len(found) != 1:
            raise SystemExit(f"FAIL: the codes {node.codes} of {node.label!r} belong to {len(found)} classes")
        return found.pop()
    above = node.parent.label if node.parent is not None else ""
    for wording, heading, code in UNCODED_LINES:
        if re.search(wording, node.label, re.I) and re.search(heading, above, re.I):
            return class_of(code)
    raise SystemExit(f"FAIL: line without a class code that this tool does not know: {node.label!r} under {above!r}")


# --------------------------------------------------------------------------
# Part 1. green_cards_detailed_classes.csv
#
#   fiscal_year
#   level            line       a printed line, normally ending in its class code
#                    subtotal   a printed heading with the total of the lines beneath it
#                    reference  the table's total of all green cards, immediate relatives, family
#                               preferences and employment preferences, so the file can be checked alone
#   counted_in       outside_family_and_employment, or employment_preferences for the rows of the
#                    fourth employment preference (EB-4), which are ALREADY INSIDE the employment
#                    reference row: do not add them to it
#   heading_printed  the headings the row sits under, outermost first, joined by " > "
#   label_printed    the row's wording as printed, class code included
#   codes            the class-of-admission code(s) at the end of the wording
#   class_name       this tool's plain name for the code (see CLASSES); blank on a subtotal that mixes names
#   suggested_group  humanitarian / other / employment: a suggestion, not the yearbook's
#   total, adjustments, new_arrivals
#                    as printed. Blank where DHS withheld the cell (then withheld = D), where the
#                    edition prints "X" (not applicable) or nothing, and, for the two split columns,
#                    where the edition has no such columns and the wording does not say (see split_basis)
#   withheld         D when DHS withheld a cell of the row ("D Data withheld to limit disclosure"); never a zero
#   not_in_printed_lines
#                    on a subtotal: its total minus the totals of the rows printed directly beneath it,
#                    that is, the people in lines DHS withheld. It is not always small: to protect a
#                    cell of 1 or 2, DHS withholds a second line of the same heading, and in FY2009,
#                    2011, 2013, 2016 and 2020 that second line is "Spouses of AS6 (AS7)", several
#                    thousand asylees. Use the subtotal, not the sum of its lines. From FY2023 a few
#                    tens either way are rounding. Blank on lines
#   split_basis      columns          the table has columns for adjustments and new arrivals (FY1999 on)
#                    line wording     FY1996-1998: the line itself says "New arrivals" or "Adjustments"
#                    heading wording  FY1996-1998: a heading above it does ("Total, other adjustments")
#                    blank            FY1996-1998 and neither says so
#   table, edition, source_file, note
#
# Sum only level = line (or only the subtotals of one depth): a subtotal repeats its lines.
# --------------------------------------------------------------------------

DETAIL_COLUMNS = ["fiscal_year", "level", "counted_in", "heading_printed", "label_printed", "codes", "class_name",
                  "suggested_group", "total", "adjustments", "new_arrivals", "withheld", "not_in_printed_lines",
                  "split_basis", "table", "edition", "source_file", "note"]
OUTSIDE, INSIDE = "outside_family_and_employment", "employment_preferences"
ARRIVALS = re.compile(r"\bnew arrivals?\b", re.I)
ADJUSTMENTS = re.compile(r"\badjust(ments?|ing)\b", re.I)


def figures(fy, node):
    """(total, adjustments, new arrivals, withheld, split basis) of a row, as printed."""
    if node.blank:
        return None, None, None, "", ""
    columns = layout(fy)["columns"]
    by_name = {name: node.values[i] for i, name in enumerate(columns) if name}
    total = by_name["total"]
    withheld = "D" if WITHHELD in by_name.values() else ""
    total = None if total == WITHHELD else total
    if "adjustments" in by_name:
        adjustments, arrivals = (None if by_name[k] == WITHHELD else by_name[k] for k in ("adjustments", "new_arrivals"))
        return total, adjustments, arrivals, withheld, "columns"
    wording = [(re.sub(rf"\(\s*{CODE}(\s*,\s*{CODE})*\s*\)\s*\d?$", "", node.label), "line wording")]
    wording += [(h, "heading wording") for h in reversed(node.headings())]
    for text, basis in wording:                     # nearest wording first
        arrivals, adjustments = ARRIVALS.search(text), ADJUSTMENTS.search(text)
        if arrivals and not adjustments:
            return total, 0, total, withheld, basis
        if adjustments and not arrivals:
            return total, total, 0, withheld, basis
        if arrivals and adjustments:
            break
    return total, None, None, withheld, ""


def detail_rows(fy, root, blocks, eb4, loose):
    table, edition, source = shape(fy)["table"], fy, source_name(*SOURCES[fy])
    loose_labels = {label for label, _, _ in loose}
    repaired = {label for (year, _), label in LABEL_REPAIRS.items() if year == fy}

    def row(node, level, counted_in, name=None, group=None):
        total, adjustments, arrivals, withheld, basis = figures(fy, node)
        if level == "line":
            name, group = classify(node)
        elif level == "subtotal":
            below = {classify(n) for n in node.walk() if not n.children}
            names, groups = {n for n, _ in below}, {g for _, g in below}
            name = names.pop() if len(names) == 1 else ""
            group = groups.pop() if len(groups) == 1 else ""
        notes = []
        if node.blank:
            notes.append("printed with no figures")
        if (fy, node.label) in UNPRINTED:
            notes.append(UNPRINTED[fy, node.label][1])
        if node.label in loose_labels:
            notes.append("one region column of this row is misprinted in the edition; the Total column adds up")
        if node.label in repaired:
            notes.append("the spreadsheet has a number in place of this wording; the wording is the printed yearbook's")
        if level == "reference" and basis != "columns":
            basis, adjustments, arrivals = "", None, None
        short = None
        if level == "subtotal" and total is not None:
            short = total - sum(figures(fy, c)[0] or 0 for c in node.children)
        return {"fiscal_year": fy, "level": level, "counted_in": counted_in,
                "heading_printed": " > ".join(node.headings()[1:]), "label_printed": node.label,
                "codes": " ".join(node.codes), "class_name": name, "suggested_group": group, "total": total,
                "adjustments": adjustments, "new_arrivals": arrivals, "withheld": withheld,
                "not_in_printed_lines": short, "split_basis": basis, "table": table, "edition": edition, "source_file": source,
                "note": "; ".join(notes)}

    reference = {"immediate": "Immediate relatives of U.S. citizens", "family": "Family-sponsored preferences",
                 "employment": "Employment-based preferences"}
    rows = [row(root, "reference", "", "All green cards", "")]
    rows += [row(block, "reference", "", reference[kind], "") for kind, block in blocks if kind != "outside"]
    for kind, block in blocks:
        top = eb4 if kind == "employment" else block if kind == "outside" else None
        if top is None:
            continue
        counted_in = INSIDE if kind == "employment" else OUTSIDE
        for node in top.walk():
            rows.append(row(node, "subtotal" if node.children else "line", counted_in))
    return rows


def tolerance(fy, cells):
    return 5 * cells if fy >= ROUNDED_FROM else 0


def check_year(fy, root, blocks, eb4, failures):
    """
    The arithmetic of one table. Returns what the run reports: the gap between the printed total
    and its blocks, and the people in withheld or unprinted lines of the captured blocks.
    """
    def total_of(node):
        return figures(fy, node)[0]

    # (a) the blocks against "Total, all immigrants"
    tops = [total_of(b) for _, b in blocks]
    block_gap = total_of(root) - sum(tops)
    if abs(block_gap) > tolerance(fy, len(tops) + 1):
        failures.append(f"FY{fy}: the blocks add to {sum(tops):,}, 'Total, all immigrants' is {total_of(root):,}")
    # (b) every captured heading against the rows directly beneath it, in each printed column
    withheld_lines = 0
    for top in [b for kind, b in blocks if kind == "outside"] + [eb4]:
        for node in top.walk():
            if not node.children:
                continue
            for column in (0, 1, 2):
                if column and figures(fy, node)[4] != "columns":
                    continue
                whole = figures(fy, node)[column]
                parts = [figures(fy, c)[column] for c in node.children]
                hidden = sum(1 for c in node.children if not c.blank and WITHHELD in c.values)
                known = sum(v or 0 for v in parts)
                if whole is None:           # the heading itself is withheld, or the column does not apply ("X")
                    if WITHHELD not in node.values and (known or column == 0):
                        failures.append(f"FY{fy}: the heading {node.label!r} has no figure but its lines do")
                    continue
                short = whole - known
                allowed = tolerance(fy, len(parts) + 1)
                unprinted = UNPRINTED.get((fy, node.label), (0,))[0] if column == 0 else 0
                if hidden:
                    if short < -allowed:
                        failures.append(f"FY{fy}: {node.label!r}: the lines add to more than the heading")
                elif abs(short - unprinted) > allowed and not (column and (fy, node.label) in UNPRINTED):
                    failures.append(f"FY{fy}: {node.label!r} is {whole:,} in column {column}, its lines add to {known:,}")
            withheld_lines += sum(1 for c in node.children if not c.children and not c.blank and WITHHELD in c.values)
    # (c) the lines captured outside family and employment + the three reference blocks against the total
    outside_lines = sum(total_of(n) or 0 for kind, b in blocks if kind == "outside" for n in b.walk() if not n.children)
    reference = {kind: total_of(b) for kind, b in blocks if kind != "outside"}
    eb4_lines = sum(total_of(n) or 0 for n in eb4.walk() if not n.children)
    return {"fy": fy, "total": total_of(root), **reference, "block_gap": block_gap,
            "outside": sum(total_of(b) for kind, b in blocks if kind == "outside"), "outside_lines": outside_lines,
            "line_gap": total_of(root) - sum(reference.values()) - outside_lines,
            "withheld_lines": withheld_lines, "eb4": total_of(eb4), "eb4_gap": total_of(eb4) - eb4_lines}


def check_split_wording(detail, failures, log):
    """FY1996-1998 have no columns for the split. A split read from wording must agree with what the
    same code shows in the editions that print the columns."""
    seen = {}
    for r in detail:
        if r["level"] == "line" and r["split_basis"] == "columns" and r["total"] and len(r["codes"]) == 3:
            kind = "adjustments" if r["adjustments"] == r["total"] else \
                "new_arrivals" if r["new_arrivals"] == r["total"] else "both"
            seen.setdefault(r["codes"], set()).add(kind)
    counts = {"line wording": 0, "heading wording": 0, "": 0}
    for r in detail:
        if r["level"] != "line" or r["split_basis"] == "columns" or r["note"].startswith("printed with no"):
            continue
        counts[r["split_basis"]] += 1
        if r["split_basis"] and r["total"] and seen.get(r["codes"]):
            kind = "adjustments" if r["adjustments"] else "new_arrivals"
            if seen[r["codes"]] in ({"adjustments"}, {"new_arrivals"}) and seen[r["codes"]] != {kind}:
                failures.append(f"FY{r['fiscal_year']} {r['codes']}: read as {kind} from the wording, but later "
                                f"editions print it only under {seen[r['codes']]}")
    log.append(f"  FY1996-1998 lines: split from the line's wording {counts['line wording']}, from a heading's "
               f"wording {counts['heading wording']}, not stated {counts['']}; none contradicts the columns of "
               f"later editions for the same code")


def check_split_columns(detail, failures, log):
    """Where the table has the two columns and withholds nothing, they add up to the row's total."""
    checked = 0
    for r in detail:
        if r["split_basis"] != "columns" or r["withheld"] or r["total"] is None:
            continue
        checked += 1
        if abs((r["adjustments"] or 0) + (r["new_arrivals"] or 0) - r["total"]) > tolerance(r["fiscal_year"], 2):
            failures.append(f"FY{r['fiscal_year']} {r['label_printed']!r}: adjustments + new arrivals is not the total")
    log.append(f"  adjustments + new arrivals = total on all {checked} rows that print both columns and withhold nothing")


# --------------------------------------------------------------------------
# Part 2. green_cards_cuban_adjustment.csv
#
# The Cuban Adjustment Act of November 2, 1966 (P.L. 89-732) lets Cubans who were admitted or
# paroled adjust to permanent residence after a year. They are not refugees in the legal sense
# (no refugee interview abroad, no finding of persecution), but the yearbook files them under
# "Refugees": class CU6 "Cuban refugees (P.L. 89-732 of 1966)" and CU7 "Non-Cuban spouses or
# children of Cuban refugees", both adjustments. No other code belongs to the Act: CH6 is the
# Cuban/Haitian entrant program of the 1986 law, NC6-NC9 the 1997 NACARA law, and neither is
# printed under Refugees.
#
#   FY1996-2024  the detailed class table of each year's own edition (CU6 + CU7), with the
#                refugee and asylee totals printed in the same table
#   FY1991-1995  "Refugees and Asylees Granted Lawful Permanent Resident Status by Enactment"
#                (Table 20 of the 2003 edition), row "Cuban Adjustment Act of 11/2/66"; the
#                editions before 2001 word it "Cuban Refugee Act of 11/2/66". That table prints
#                one figure, with no split between Cubans and their non-Cuban family
#   before 1991  no edition held prints single years. The same table gives decade totals only:
#                1961-70 135,947 (the Act dates from November 1966), 1971-80 252,119, 1981-90 105,898
#
#   cuban_adjustment_act        CU6 + CU7 (or the by-enactment figure)
#   cubans_cu6, family_not_cuban_cu7
#   refugees_printed            the "Refugees" subtotal of the same table, which INCLUDES the Cuban
#                               lines; blank where the edition prints none (to FY2001)
#   asylees_printed, refugees_and_asylees_printed
#   refugees_without_cuban_adjustment
#                               refugees_and_asylees_printed - asylees_printed - cuban_adjustment_act
#                               (equal to refugees_printed - cuban_adjustment_act where that is printed)
# --------------------------------------------------------------------------

CUBAN_COLUMNS = ["fiscal_year", "cuban_adjustment_act", "cubans_cu6", "family_not_cuban_cu7", "label_printed",
                 "codes_printed", "refugees_printed", "asylees_printed", "refugees_and_asylees_printed",
                 "refugees_without_cuban_adjustment", "table", "edition", "source_file", "note"]
ENACTMENT = [   # (edition, file, zip member) of the by-enactment table, newest first
    (2004, "2004/RFA_2004.zip", "Table20.xls"),
    (2003, "2003/RFA2003.zip", "Table20D.xls"),
    (2002, "2002/RFA2002.zip", "Table22.xls"),
    (2001, "2001/RFA2001.zip", "Table29.xls"),
    (2000, "2000/RFA2000.zip", "Table29.xls"),
    (1999, "1996-1999/ois_1999yb_4_0.zip", "Table_29.xls"),
]
ENACTMENT_FROM = 2003           # the edition FY1991-1995 are taken from: the newest that prints them singly
DECADES = {"1961-70": 135_947, "1971-80": 252_119, "1981-90": 105_898}
CUBAN_ACT = re.compile(r"Cuban (Refugee|Adjustment) Act of 11/2/66$")


def read_enactment(local_path, member):
    """(table number, {row wording: {fiscal year: figure}}, source name) of one edition's by-enactment table."""
    where = source_name(local_path, member)
    sheets = [rows for _name, rows in xls_sheets(file_bytes(local_path, member)) if rows]
    title = " ".join(squash(v) for r in sheets[0][:4] for v in r if v is not None)
    m = re.search(r"TABLE (\d+)\.", title, re.I)
    if len(sheets) != 1 or m is None or "BY ENACTMENT" not in title.upper():
        raise SystemExit(f"FAIL: {where}: not the by-enactment table: {title[:120]!r}")
    rows = sheets[0]
    h = next(i for i, r in enumerate(rows) if r and r[0] is not None and squash(r[0]) == "Enactment")
    years, decades = {}, {}
    for c, v in enumerate(rows[h]):
        text = re.sub(r"\s", "", squash(v)) if v is not None else ""
        if re.fullmatch(r"(19|20)\d\d(\.0)?", text):
            years[int(float(text))] = c
        text = {"1961-1970": "1961-70", "1971-1980": "1971-80", "1981-1990": "1981-90"}.get(text, text)
        if text in DECADES:
            decades[text] = c
    if len(years) != len(set(years)) or len(decades) != 3:
        raise SystemExit(f"FAIL: {where}: year or decade columns not found as expected")
    out = {}
    for r in rows[h + 1:]:
        if r[0] is None or not isinstance(r[0], str):
            continue
        label = squash(r[0])
        out[label] = {fy: cell(r[c]) for fy, c in years.items() if c < len(r)}
        if CUBAN_ACT.match(label) and any(cell(r[c]) != DECADES[k] for k, c in decades.items()):
            raise SystemExit(f"FAIL: {where}: the Cuban row's decade totals are not {DECADES}")
    if sum(1 for k in out if CUBAN_ACT.match(k)) != 1 or "Total" not in out or "Asylee" not in out:
        raise SystemExit(f"FAIL: {where}: rows of the by-enactment table not found as expected")
    return f"Table {m.group(1)}", out, where


def find(top, pattern):
    hits = [n for n in top.walk() if n.children and re.match(pattern, n.label, re.I)]
    return hits[0] if len(hits) == 1 else None


def cuban_rows(years, failures, log):
    rows = []
    for fy, (root, blocks, _eb4) in sorted(years.items()):
        outside = [b for kind, b in blocks if kind == "outside"]
        lines = [n for b in outside for n in b.walk() if not n.children and any(c.startswith("CU") for c in n.codes)]
        codes = sorted(c for n in lines for c in n.codes)
        if codes != ["CU6", "CU7"]:
            failures.append(f"FY{fy}: Cuban lines found: {codes}")
            continue
        parts = {n.codes[0]: figures(fy, n)[0] for n in lines}
        both = find(root, r"(Total, )?refugees? and asylees?( \(?adjustments\)?)?$")
        refugees = find(root, r"(Total, )?refugees$")
        asylees = find(root, r"(Total, )?asylees( \(P\.L\. 96-212\))?$")
        if None in parts.values() or both is None or asylees is None or (refugees is None) != (fy <= 2001):
            failures.append(f"FY{fy}: Cuban lines or refugee and asylee headings not as expected: {parts}")
            continue
        holder = lines[0].parent
        if lines[1].parent is not holder or (holder is not refugees and holder.parent is not both):
            failures.append(f"FY{fy}: the Cuban lines are not printed together under the refugee heading")
        cuban = parts["CU6"] + parts["CU7"]
        heading = holder if re.search(r"Cuban refugees", holder.label) else None
        if heading is not None and figures(fy, heading)[0] != cuban:
            failures.append(f"FY{fy}: {heading.label!r} is not CU6 + CU7")
        if any(figures(fy, n)[4] == "columns" and figures(fy, n)[2] not in (0, None) for n in lines):
            failures.append(f"FY{fy}: a Cuban line has new arrivals")
        r_a, a = figures(fy, both)[0], figures(fy, asylees)[0]
        r = figures(fy, refugees)[0] if refugees is not None else None
        rest = r_a - a - cuban
        notes = []
        if r is not None and abs(r - cuban - rest) > tolerance(fy, 3):
            failures.append(f"FY{fy}: refugees {r:,} + asylees {a:,} is not refugees and asylees {r_a:,}")
        if r is None:
            notes.append("this edition prints no subtotal for refugees; the remainder is refugees and asylees "
                         "minus asylees minus the Cuban lines")
        if fy >= ROUNDED_FROM:
            notes.append("DHS rounded every cell to the nearest 10")
        if (fy, both.label) in UNPRINTED:
            notes.append("refugees and asylees: " + UNPRINTED[fy, both.label][1])
        rows.append({"fiscal_year": fy, "cuban_adjustment_act": cuban, "cubans_cu6": parts["CU6"],
                     "family_not_cuban_cu7": parts["CU7"],
                     "label_printed": "; ".join(([heading.label] if heading is not None else [])
                                                + [n.label for n in lines]),
                     "codes_printed": "CU6 CU7", "refugees_printed": r, "asylees_printed": a,
                     "refugees_and_asylees_printed": r_a, "refugees_without_cuban_adjustment": rest,
                     "table": shape(fy)["table"], "edition": fy, "source_file": source_name(*SOURCES[fy]),
                     "note": "; ".join(notes)})

    # The by-enactment table: FY1991-1995, and a second source for FY1996-2004.
    editions = {e: read_enactment(path, member) for e, path, member in ENACTMENT}
    series = {e: next(v for k, v in data.items() if CUBAN_ACT.match(k)) for e, (_, data, _) in editions.items()}
    log.append("  by-enactment table, single years printed for the Cuban row: " + "; ".join(
        f"{e} edition FY{min(s)}-{max(s)}" for e, s in sorted(series.items())))
    apart = [f"FY{fy} {e1}:{s1[fy]:,} vs {e2}:{s2[fy]:,}" for e1, s1 in series.items() for e2, s2 in series.items()
             if e1 < e2 for fy in s1 if fy in s2 and s1[fy] != s2[fy]]
    if apart:
        failures.append("the Cuban row differs between editions of the by-enactment table: " + "; ".join(apart))
    log.append(f"  the {len(series)} editions print the same Cuban figure for every year they share")
    table, data, where = editions[ENACTMENT_FROM]
    label = next(k for k in data if CUBAN_ACT.match(k))
    mine = {r["fiscal_year"]: r for r in rows}
    for fy in sorted(series[ENACTMENT_FROM]):
        if fy in mine:
            continue
        asylees, total, cuban = data["Asylee"][fy], data["Total"][fy], series[ENACTMENT_FROM][fy]
        why = "a scan this tool does not read" if fy in NOT_READ else "not held"
        rows.append({"fiscal_year": fy, "cuban_adjustment_act": cuban, "cubans_cu6": None,
                     "family_not_cuban_cu7": None, "label_printed": label, "codes_printed": "",
                     "refugees_printed": None, "asylees_printed": asylees, "refugees_and_asylees_printed": total,
                     "refugees_without_cuban_adjustment": total - asylees - cuban,
                     "table": f"{table} (by enactment)", "edition": ENACTMENT_FROM, "source_file": where,
                     "note": "from the table of refugees and asylees by enactment, which prints one figure for "
                             "the Act (Cubans and their non-Cuban family together) and no subtotal for refugees; "
                             f"the detailed class table of this year is {why}"})
    compared = []
    for fy, r in sorted(mine.items()):
        printed = {e: s[fy] for e, s in series.items() if fy in s}
        if printed:
            compared.append(fy)
            if set(printed.values()) != {r["cuban_adjustment_act"]}:
                failures.append(f"FY{fy}: CU6 + CU7 = {r['cuban_adjustment_act']:,}, by-enactment table {printed}")
    log.append(f"  CU6 + CU7 of the class table equals the by-enactment figure in every year both print: "
               f"FY{min(compared)}-{max(compared)} ({len(compared)} years)")
    rows.sort(key=lambda r: r["fiscal_year"])
    if [r["fiscal_year"] for r in rows] != list(range(rows[0]["fiscal_year"], rows[-1]["fiscal_year"] + 1)):
        failures.append("the Cuban series has a missing or repeated year")
    return rows


def compare_with_country_table(rows, log):
    """Cuba's row of yearbook Table 10 (refugees and asylees born in Cuba) beside the Cuban Adjustment Act."""
    with open(OUT / "green_cards_by_country_broad_class.csv", newline="", encoding="utf-8") as f:
        cuba = {int(r["fiscal_year"]): r for r in csv.DictReader(f) if r["section"] == "COUNTRY" and r["name"] == "Cuba"}
    log.append(f"  {'FY':>4} {'CU6 + CU7':>10} {'CU6 alone':>10} {'Table 10 Cuba':>14} {'T10 - (CU6+CU7)':>16} "
               f"{'T10 - CU6':>10} {'T10 / CU6':>10}  Table 10 edition")
    for r in rows:
        fy = r["fiscal_year"]
        if fy not in cuba or cuba[fy]["refugees_and_asylees"] == "" or r["cubans_cu6"] is None:
            continue
        t10 = int(cuba[fy]["refugees_and_asylees"])
        log.append(f"  {fy:>4} {r['cuban_adjustment_act']:>10,} {r['cubans_cu6']:>10,} {t10:>14,} "
                   f"{t10 - r['cuban_adjustment_act']:>16,} {t10 - r['cubans_cu6']:>10,} "
                   f"{t10 / r['cubans_cu6']:>10.3f}  {cuba[fy]['edition']}")


# --------------------------------------------------------------------------
# Second reading (python tools/extract_lpr_detailed_classes.py --print-check, about 20 minutes):
# every line taken from a spreadsheet, looked up in the printed yearbook of the same edition
# --------------------------------------------------------------------------

PRINTED = {
    1996: "1996-1999/ins_yearbook_immigration_statistics_1996.pdf",
    1998: "1996-1999/Yearbook_Immigration_Statistics_1998.pdf",
    1999: "1996-1999/Yearbook_Immigration_Statistics_1999.pdf",
    2000: "2000/Yearbook_Immigration_Statistics_2000.pdf", 2001: "2001/Yearbook_Immigration_Statistics_2001.pdf",
    2002: "2002/Yearbook_Immigration_Statistics_2002.pdf", 2003: "2003/Yearbook_Immigration_Statistics_2003.pdf",
    2004: "2004/Yearbook2004.pdf", 2005: "2005/OIS_2005_Yearbook.pdf", 2006: "2006/OIS_2006_Yearbook.pdf",
    2007: "2007/ois_2007_yearbook.pdf", 2008: "2008/Yearbook_Immigration_Statistics_2008.pdf",
    2009: "2009/ois_yb_2009.pdf", 2010: "2010/ois_yb_2010.pdf", 2011: "2011/ois_yb_2011.pdf",
    2013: "2013/Yearbook_Immigration_Statistics_2013_0.pdf", 2014: "2014/DHS_2014_Yearbook.pdf",
    2015: "2015/Yearbook_Immigration_Statistics_2015.pdf", 2016: "2016/2016_Yearbook_of_Immigration_Statistics.pdf",
    2017: "2017/yearbook_immigration_statistics_2017_0.pdf", 2018: "2018/yearbook_immigration_statistics_2018.pdf",
    2019: "2019/yearbook_immigration_statistics_2019_0.pdf",
    2020: "2020/2022_0308_plcy_yearbook_immigration_statistics_fy2020_v2_2.pdf",
    2021: "2021/2022_1114_plcy_yearbook_immigration_statistics_fy2021_v2_1_1.pdf",
    2022: "2022/2023_0818_plcy_yearbook_immigration_statistics_fy2022.pdf",
    2023: "2023/2026_0805_ohss_yearbook_immigration_statistics_fy2023.pdf",
}


def printed_totals(fy):
    """{class code: the first figures printed after it} from the table's pages in the yearbook PDF."""
    title, found, out = shape(fy)["title"], False, {}
    with pdfplumber.open(RAW / PRINTED[fy]) as pdf:
        for page in pdf.pages[12:75]:
            text = page.extract_text() or ""
            head = squash(text[:600]).upper()
            if not all(w.upper() in head for w in title):
                if found:
                    break
                continue
            found = True
            for raw in text.splitlines():
                line = squash(re.sub(r"\.(\s?\.)+", " ", re.sub(r"\(cid:\d+\)", " ", raw)))
                m = re.search(rf"\(\s*({CODE})\s*\)\d?\s+(\d[\d,]*|-|–|—|D)(\s|$)", line)
                if m:
                    out.setdefault(m.group(1), set()).add(m.group(2).replace(",", "").replace("–", "-").replace("—", "-"))
    return out if found else None


def second_reading(detail):
    by_year = {}
    for r in detail:
        if r["level"] == "line" and len(r["codes"]) == 3 and "printed with no figures" not in r["note"]:
            by_year.setdefault(r["fiscal_year"], []).append(r)
    print("  FY: lines found in print with the same figure / lines looked for (those not found or different)")
    skipped = []
    for fy in sorted(by_year):
        if fy not in PRINTED:
            skipped.append(str(fy))
            continue
        printed = printed_totals(fy)
        if printed is None:
            print(f"  {fy}: the table was not found in {PRINTED[fy]}", flush=True)
            continue
        same, other = 0, []
        for r in by_year[fy]:
            want = "D" if r["total"] is None else "-" if r["total"] == 0 else str(r["total"])
            got = printed.get(r["codes"])
            if got and (want in got or (want == "-" and "0" in got)):
                same += 1
            else:
                other.append(f"{r['codes']} {want} vs {sorted(got) if got else 'not found'}")
        print(f"  {fy}: {same}/{len(by_year[fy])}" + (f"  ({'; '.join(other[:10])}{' ...' if len(other) > 10 else ''})"
                                                      if other else ""), flush=True)
    print(f"  no second reading (the source is itself the PDF, or the archive has no PDF): {', '.join(skipped)}")


# --------------------------------------------------------------------------
# Checks against the files already in data/history, report, output
# --------------------------------------------------------------------------

def check_against_history(detail, summary, failures, log):
    """The juvenile lines against the juvenile file; the reference rows against the long file."""
    with open(OUT / "green_cards_special_immigrant_juveniles.csv", newline="", encoding="utf-8") as f:
        sij = {int(r["fiscal_year"]): (int(r["sij_green_cards"]), int(r["eb4_total"])) for r in csv.DictReader(f)}
    mine = {}
    for r in detail:
        if r["level"] == "line" and r["codes"] in ("SL1", "SL6"):
            mine[r["fiscal_year"]] = mine.get(r["fiscal_year"], 0) + (r["total"] or 0)
    eb4 = {s["fy"]: s["eb4"] for s in summary}
    bad = [f"FY{fy}: {mine[fy]:,}/{eb4[fy]:,} here, {sij.get(fy)} there" for fy in sorted(mine)
           if sij.get(fy) != (mine[fy], eb4[fy])]
    if bad:
        failures.append("juvenile lines or EB-4 total differ from green_cards_special_immigrant_juveniles.csv: "
                        + "; ".join(bad))
    else:
        log.append(f"  juvenile lines (SL1 + SL6) and the EB-4 total equal green_cards_special_immigrant_juveniles.csv "
                   f"in all {len(mine)} years")

    with open(OUT / "green_cards_by_class_long.csv", newline="", encoding="utf-8") as f:
        long_file = {(int(r["fiscal_year"]), r["class"]): (int(r["total"]), int(r["edition"])) for r in csv.DictReader(f)}
    names = {"All green cards": "All green cards", "Immediate relatives of U.S. citizens": "Immediate relatives of citizens",
             "Family-sponsored preferences": "Family-sponsored preferences",
             "Employment-based preferences": "Employment-based preferences"}
    same_edition, apart = 0, []
    for r in detail:
        if r["level"] != "reference":
            continue
        fy = r["fiscal_year"]
        total, edition = long_file[fy, names[r["class_name"]]]
        diff = r["total"] - total
        if edition == r["edition"]:
            same_edition += 1
            if diff:
                failures.append(f"FY{fy} {r['class_name']}: {r['total']:,} here, {total:,} in the long file, same edition")
        elif r["class_name"] == "All green cards" and abs(diff) > (5 if max(edition, r["edition"]) >= ROUNDED_FROM else 0):
            apart.append(f"FY{fy} {diff:+,} [{edition}]")
    log.append(f"  reference rows equal green_cards_by_class_long.csv wherever it uses the same edition "
               f"({same_edition} figures)")
    log.append("  all green cards, this table minus the long file where that file uses a later edition [edition]:")
    for i in range(0, len(apart), 6):
        log.append("    " + "   ".join(apart[i:i + 6]))


def write_csv(path, rows, columns):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=columns, lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {path.relative_to(ROOT).as_posix()}: {len(rows)} rows")


def list_classes(detail):
    latest, names = max(SOURCES), {}
    for r in detail:
        if r["level"] != "line":
            continue
        d = names.setdefault((r["suggested_group"], r["class_name"]), {"codes": set(), "by_year": {}, "where": set()})
        d["codes"].update(r["codes"].split())
        d["by_year"][r["fiscal_year"]] = d["by_year"].get(r["fiscal_year"], 0) + (r["total"] or 0)
        d["where"].add(r["counted_in"])
    why = {name: reason for _, name, _, reason in CLASSES}
    print(f"\nCLASSES  suggested group | plain name | codes | years printed | largest year | FY{latest} | where | why")
    for (group, name), d in sorted(names.items()):
        peak = max(d["by_year"], key=d["by_year"].get)
        where = "inside EB-4" if d["where"] == {INSIDE} else "outside" if d["where"] == {OUTSIDE} else "both"
        print(f"  {group} | {name} | {' '.join(sorted(d['codes']))} | {min(d['by_year'])}-{max(d['by_year'])} | "
              f"{d['by_year'][peak]:,} (FY{peak}) | {d['by_year'].get(latest, 0):,} | {where} | {why[name]}")


def main():
    failures, detail, summary, years, loose_all = [], [], [], {}, []
    for fy in sorted(SOURCES):
        loose = []
        root, blocks, eb4 = read_year(fy, loose)
        years[fy] = (root, blocks, eb4)
        detail += detail_rows(fy, root, blocks, eb4, loose)
        summary.append(check_year(fy, root, blocks, eb4, failures))
        loose_all += [(fy, *item) for item in loose]

    print("DETAILED CLASSES OUTSIDE FAMILY AND EMPLOYMENT, AND THE EB-4 LINES")
    print(f"  {len(SOURCES)} tables read, FY{min(SOURCES)}-{max(SOURCES)}; not read: "
          + "; ".join(f"FY{fy} ({why})" for fy, why in sorted(NOT_READ.items())))
    print("\nCHECK 1  all green cards = immediate relatives + family + employment + the blocks captured (blocks gap),")
    print("         and the same with the captured lines in place of the block totals (lines gap): that gap is the")
    print("         people in lines DHS withheld or did not print; from FY2023 it is rounding")
    print(f"  {'FY':>4} {'all':>10} {'immediate':>10} {'family':>8} {'employment':>10} {'outside':>8} {'blocks gap':>10} "
          f"{'lines':>8} {'lines gap':>9} {'withheld':>8} {'EB-4':>7} {'EB-4 gap':>8}")
    for s in summary:
        print(f"  {s['fy']:>4} {s['total']:>10,} {s['immediate']:>10,} {s['family']:>8,} {s['employment']:>10,} "
              f"{s['outside']:>8,} {s['block_gap']:>10,} {s['outside_lines']:>8,} {s['line_gap']:>9,} "
              f"{s['withheld_lines']:>8} {s['eb4']:>7,} {s['eb4_gap']:>8,}")
    print("  headings accepted on the Total column because one region column of the edition is misprinted:")
    for fy, label, printed, added in loose_all:
        print(f"    FY{fy} {label!r}: printed {printed}, lines add to {added}")
    for (fy, label), (n, why) in UNPRINTED.items():
        print(f"  FY{fy} {label!r}: {n} people in no printed line; {why}")

    log = []
    print("\nCHECK 2  against the files already in data/history, and the split read from wording")
    check_against_history(detail, summary, failures, log)
    check_split_wording(detail, failures, log)
    check_split_columns(detail, failures, log)
    print("\n".join(log))

    log = []
    cuban = cuban_rows(years, failures, log)
    print("\nCHECK 3  Cuban Adjustment Act")
    print("\n".join(log))
    print(f"  {'FY':>4} {'Act':>9} {'CU6':>9} {'CU7':>7} {'refugees':>9} {'asylees':>8} {'both':>9} {'other refugees':>14}  source")
    for r in cuban:
        show = [f"{r[k]:,}" if r[k] is not None else "" for k in (
            "cuban_adjustment_act", "cubans_cu6", "family_not_cuban_cu7", "refugees_printed", "asylees_printed",
            "refugees_and_asylees_printed", "refugees_without_cuban_adjustment")]
        print(f"  {r['fiscal_year']:>4} {show[0]:>9} {show[1]:>9} {show[2]:>7} {show[3]:>9} {show[4]:>8} {show[5]:>9} "
              f"{show[6]:>14}  {r['table']}, {r['edition']} edition")
    print("  decade totals of the by-enactment table (no single years): "
          + "; ".join(f"{k} {v:,}" for k, v in DECADES.items()))
    log = []
    compare_with_country_table(cuban, log)
    print("\nREPORT   Cuban Adjustment Act beside Cuba's row of Table 10 (green_cards_by_country_broad_class.csv)")
    print("\n".join(log))

    by_group, latest = {}, max(SOURCES)
    for r in detail:
        if r["level"] == "line" and r["fiscal_year"] == latest:
            key = (r["counted_in"], r["suggested_group"])
            got = by_group.setdefault(key, [0, 0, 0])
            for i, k in enumerate(("total", "adjustments", "new_arrivals")):
                got[i] += r[k] or 0
    print(f"\nFY{latest} LINES BY SUGGESTED GROUP (total, adjustments, new arrivals)")
    for (counted_in, group), n in sorted(by_group.items()):
        print(f"  {counted_in:<32} {group:<13} {n[0]:>9,} {n[1]:>9,} {n[2]:>9,}")

    if "--classes" in sys.argv:
        list_classes(detail)
    if "--print-check" in sys.argv:
        print("\nCHECK 4  second reading in the printed yearbooks (reported, not a failure: PDF text can drop a character)")
        second_reading(detail)

    if failures:
        print(f"\nFAILED: {len(failures)} problem(s); nothing written")
        for f in failures[:40]:
            print("  " + f)
        return 1
    print("\nall checks passed")
    write_csv(OUT / "green_cards_detailed_classes.csv", detail, DETAIL_COLUMNS)
    write_csv(OUT / "green_cards_cuban_adjustment.csv", cuban, CUBAN_COLUMNS)
    return 0


if __name__ == "__main__":
    sys.exit(main())
