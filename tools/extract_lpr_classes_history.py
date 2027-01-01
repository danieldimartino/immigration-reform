"""Green cards by class of admission since FY1986, and family members per principal.

One-time reader (rerun when a new yearbook edition is added to the archive). It
reads the Yearbook of Immigration Statistics tables already held, exactly as DHS
and INS published them, in data/raw/ohss_yearbook, and writes two files to
data/history. Nothing is downloaded and nothing is unpacked to disk.

Run:  python tools/extract_lpr_classes_history.py            (about half a minute)
      python tools/extract_lpr_classes_history.py --lines    (also lists every Table 7
                                                               line under the role it was given)
The files are written only if every check passes; otherwise the exit code is 1.


1. green_cards_by_class_long.csv      fiscal_year, class, total, edition, source_file

Source: "Persons Obtaining Lawful Permanent Resident Status by Type and Major
Class of Admission" (Table 6, 2005 edition on; the TOTAL block) and its
predecessor "Immigrants Admitted by Type and Selected Class of Admission"
(Table 4 of the 2004 edition, which runs FY1986-2004). Each fiscal year comes
from the newest of five editions that prints it:

    FY2015-2024  2024 edition    every cell rounded to the nearest 10 (DHS rounds from the 2023 edition on)
    FY2005-2014  2014 edition    exact counts
    FY2001-2004  2010 edition    exact counts
    FY1996-2000  2005 edition    exact counts
    FY1986-1995  2004 edition    exact counts, the older "immigrants admitted" series

Five rather than three because DHS revised the figures. The 2005 edition restated
FY1996-2004 (the old series is higher by 340 to 8,805 a year in total, lower by
11,741 in FY2004), and later editions nudged FY2001-2009 again by up to a few
thousand. With these five, every year carries the last figure DHS printed for
it: the 2019 edition (read for comparison) agrees with the 2014 and 2024
editions on FY2010-2019, the 2010 edition agrees with the 2014 on FY2005-2010,
and the 1999 edition agrees with the 2004 on FY1986-1995. The run prints every
overlap. Exact counts for FY2015-2022 exist in the 2015-2022 editions; the
rounded 2024 figures are kept because they are the newest and are what the
site's data/legal_classes.csv holds.

Classes, and the printed rows behind them:

    All green cards                   "Total" / "Total, all immigrants"
    Immediate relatives of citizens   "Immediate relatives of U.S. citizens" (its printed subtotal)
    Family-sponsored preferences      "Family-sponsored preferences" / "Family-sponsored immigrants"
      F1 ... F4                       its four rows, First to Fourth
    Employment-based preferences      "Employment-based preferences" / "Employment-based immigrants"
      EB-1 ... EB-5                   its five rows, First to Fifth
      Employment-based, pre-1992      the "Pre-1992" row of Table 4: third- and sixth-preference visas
        preferences                   of the law before the Immigration Act of 1990. FY1986-1992 only
                                      (651 in FY1992). Before FY1992 the table prints "X" for EB-1,
                                      EB-2, EB-3 and EB-5, so those rows are absent; "Special
                                      immigrants" is printed for every year and is carried as EB-4.
    Diversity lottery                 "Diversity", plus in Table 4 "Diversity transition", the
                                      40,000-a-year program the 1990 Act ran in FY1992-94 before the
                                      permanent one (33,911 / 33,468 / 41,056, then 6,944 in FY1995).
                                      The two earlier lotteries on Table 4's rows "Nationals of
                                      adversely affected countries" and "Natives of underrepresented
                                      countries" (1,557 + 880 in FY1992, withheld in FY1993) are NOT
                                      included; they are in Other. Zero before FY1992.
    Refugees and asylees              "Refugees" + "Asylees" (Table 4 prints the sum itself)
    Other                             All green cards minus the five groups above. It holds parolees,
                                      cancellation of removal, Iraqi and Afghan special immigrants,
                                      T and U visas, NACARA, HRIFA and, in FY1989-1994, the IRCA
                                      legalization (1.1 million in FY1991) and its dependents.

"Children born abroad to noncitizen residents" is printed outside the
immediate-relatives subtotal and is therefore in Other here. The site's
data/legal_classes.csv counts that row under immediate relatives (30 to 710 a
year); CHECK 1 sets exactly that row aside and says so.


2. green_card_dependents.csv
   fiscal_year, class, principals, spouses, children, total, source_file, unallocated, inferred

Source: "... by Type and Detailed Class of Admission" (Table 7), one fiscal year
per edition, FY2005-2024 except FY2012 (the archive has no spreadsheet of that
edition's tables). Every line of the table ends in a class-of-admission code and
sits under a heading with a printed subtotal ("First: Priority workers", ...).
Lines are assigned by their wording, never by the code:

  spouses     lines worded "Spouses of <class codes>" or "Spouse of <code>", where the codes are
              the principals' own ("Spouses of E21 or E26"); and in F3 and F4 "Spouses of married
              sons/daughters of U.S. citizens", "Spouses of brothers/sisters of U.S. citizens".
  children    "Children of <class codes>", "Child of <code>", "Certain unmarried children of
              <codes>", "Certain unmarried sons/daughters of <codes>"; and in F3 and F4 "Children
              of married sons/daughters of U.S. citizens", "Children of brothers/sisters of U.S.
              citizens".
  principals  every other line; each must match a wording listed in PRINCIPAL_LINES or the run stops:
     EB-1  Aliens/Workers with extraordinary ability; Outstanding professors or researchers;
           Multinational executives or managers
     EB-2  Professionals holding advanced degrees; Soviet scientists
     EB-3  Skilled workers; Professionals with baccalaureate degrees; Needed unskilled workers;
           Schedule A worker; Chinese Student Protection Act (CSPA) principals
     EB-4  Ministers; Religious workers; Juvenile court dependents; Broadcast employees; Employees of
           U.S. government abroad; the Panama Canal lines; Retired employees of international
           organizations and their "Certain surviving spouses"; Retired NATO-6 civilian employees;
           Foreign medical school graduate; U.S. Armed Forces personnel; Lost citizenship lines;
           GRATEFUL Act employee; and, where an edition prints them under "Fourth", Special
           immigrant interpreters and Certain Iraqis employed by US Government
     EB-5  every "Employment creation ...", "Investor pilot program ..." and "Regional center ..." /
           "Non-regional center ..." line
     F1    Unmarried (Amerasian) sons/daughters of U.S. citizens; no spouses by definition
     F2A   "Spouses of alien residents" / "Spouses of lawful permanent residents" and "Children of
           alien residents" / "Children (or Step-children) of lawful permanent residents". These
           begin "Spouses of" and "Children of" but they ARE the people petitioned for: the
           resident is the petitioner. F2A therefore has principals and children (the lines
           "Children of F21, F22, F26, or F27", "Children of FX1, FX2, FX7, or FX8" and their
           B-, C- variants) and no spouses.
     F2B   "Unmarried sons/daughters (or children, step-children) of alien residents / lawful
           permanent residents"; children are "Children of F24 or F29" and its B-, C- variants.
     F3    Married (Amerasian) sons/daughters of U.S. citizens
     F4    Brothers/sisters of U.S. citizens
  A family-member line is put in F2A or F2B, or in an EB-3 sub-class, by looking up the codes
  it names among the principal lines of the same heading.

Rows: EB-1, EB-2, EB-3, EB-4, EB-5, F1, F2, F3, F4 carry the printed subtotal as
`total`. F2A, F2B, "EB-3 skilled workers and professionals" (skilled +
baccalaureate), "EB-3 other workers" (needed unskilled) and, when present,
"EB-3 Schedule A and Chinese Student Protection Act" are parts of F2 and EB-3
for which the yearbook prints no subtotal: their `total` is the sum of their
own lines and `unallocated` is blank.

Withheld cells. Through the 2022 edition DHS printed exact counts but withheld
("D") every count of 1 or 2, plus, where needed, one ordinary cell so the small
ones could not be recovered by subtraction; that second cell can be thousands
(new-arrival spouses in F3, children in F1). Each line is either an adjustment
or a new arrival, and the subtotal is printed for both, so for each class and
column the tool takes subtotal minus printed lines and:
  - gives the remainder to a role when every withheld line there has that role (exact);
  - leaves it in `unallocated` when the withheld lines mix roles and it is under 50 people,
    or no more than 2 per line;
  - otherwise gives it to the role of the one withheld line that is large in the nearest
    year, within three, in which DHS printed it (it must be ten times the others together),
    holds back 2 people for each withheld line of another role, and records the amount in
    `inferred`. Every such step is printed by the run. If no line stands out, everything
    stays in `unallocated`.
`unallocated` also holds the few EB-4 lines worded "Spouses or children of ...".
So principals + spouses + children + unallocated = total, exactly, to FY2022.
FY2023-2024 have no withheld cells; every cell is rounded to 10, so the parts
can miss the printed total by 5 per line.

Things to know:
  - The 2007-2009 editions print Iraqi and Afghan special-immigrant lines under "Fourth";
    later editions count them outside EB-4. EB-4 here follows each year's own Table 7, so
    FY2007-2009 EB-4 is 443, 1,770 and 3,131 above the long file.
  - Every other Table 7 subtotal equals the long file's figure for the year, or its rounding.

The archive's files for the 2004-2016 editions are old binary .xls workbooks.
xlrd is not installed here, so this file decodes them itself (ole_workbook_stream,
xls_sheets). As a second reading, every row taken from the .xls files of the
2014, 2005 and 2004 editions is looked up in the text of the printed yearbook
PDFs (CHECK 5); FY1986-1988 are in no PDF with a clean text layer.
"""
from __future__ import annotations

import csv
import io
import re
import struct
import sys
import zipfile
from pathlib import Path

import openpyxl
import pdfplumber

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "ohss_yearbook"
OUT = ROOT / "data" / "history"


# --------------------------------------------------------------------------
# Reading the files. Nothing is unpacked to disk: zip members are read into
# memory. .xlsx goes through openpyxl. The old binary .xls format needs xlrd,
# which this project does not have, so the few record types these tables use
# are decoded here with the standard library (see xls_sheets).
# --------------------------------------------------------------------------

OLE_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
END_OF_CHAIN = 0xFFFFFFFC          # anything at or above this ends a sector chain


def file_bytes(local_path, member=None):
    """Bytes of a raw file, or of one member of a raw zip (matched by its base name)."""
    path = RAW / local_path
    if member is None:
        return path.read_bytes()
    with zipfile.ZipFile(path) as zf:
        hits = [n for n in zf.namelist() if n.rsplit("/", 1)[-1].lower() == member.lower()]
        if len(hits) != 1:
            raise SystemExit(f"FAIL: {local_path} has {len(hits)} members named {member!r}")
        return zf.read(hits[0])


def ole_workbook_stream(data):
    """The Workbook (or Book) stream of an OLE2 compound file."""
    sec = 1 << struct.unpack_from("<H", data, 30)[0]
    mini = 1 << struct.unpack_from("<H", data, 32)[0]
    n_fat, dir_start = struct.unpack_from("<II", data, 44)
    cutoff, minifat_start, _n_minifat, difat_start, _n_difat = struct.unpack_from("<IIIII", data, 56)

    def sector(n):
        return data[(n + 1) * sec:(n + 2) * sec]

    difat = list(struct.unpack_from("<109I", data, 76))
    s = difat_start
    while s < END_OF_CHAIN:
        entries = struct.unpack(f"<{sec // 4}I", sector(s))
        difat += entries[:-1]
        s = entries[-1]
    fat = []
    for s in difat[:n_fat]:
        if s < END_OF_CHAIN:
            fat += struct.unpack(f"<{sec // 4}I", sector(s))

    def chain(start, table, limit=10 ** 6):
        out, s = [], start
        while s < END_OF_CHAIN:
            out.append(s)
            s = table[s]
            if len(out) > limit:
                raise SystemExit("FAIL: looping sector chain in .xls file")
        return out

    directory = b"".join(sector(s) for s in chain(dir_start, fat))
    entries = {}
    for i in range(0, len(directory), 128):
        e = directory[i:i + 128]
        name_len = struct.unpack_from("<H", e, 64)[0]
        if name_len < 2:
            continue
        name = e[:name_len - 2].decode("utf-16-le")
        entries[name] = (e[66], struct.unpack_from("<I", e, 116)[0], struct.unpack_from("<I", e, 120)[0])
    for wanted in ("Workbook", "Book"):
        if wanted in entries:
            _, start, size = entries[wanted]
            break
    else:
        raise SystemExit(f"FAIL: no Workbook stream in .xls file; streams are {sorted(entries)}")
    if size >= cutoff:
        return b"".join(sector(s) for s in chain(start, fat))[:size]
    root = next(v for v in entries.values() if v[0] == 5)
    ministream = b"".join(sector(s) for s in chain(root[1], fat))
    minifat = []
    for s in chain(minifat_start, fat):
        minifat += struct.unpack(f"<{sec // 4}I", sector(s))
    return b"".join(ministream[s * mini:(s + 1) * mini] for s in chain(start, minifat))[:size]


def _records(stream, pos=0):
    while pos + 4 <= len(stream):
        rid, size = struct.unpack_from("<HH", stream, pos)
        yield rid, stream[pos + 4:pos + 4 + size]
        pos += 4 + size


def _rk(v):
    if v & 2:
        x = struct.unpack("<i", struct.pack("<I", v))[0] >> 2
    else:
        x = struct.unpack("<d", b"\0\0\0\0" + struct.pack("<I", v & 0xFFFFFFFC))[0]
    return x / 100 if v & 1 else x


def _sst(chunks):
    """Shared strings: the SST record followed by its CONTINUE records."""
    count = struct.unpack_from("<I", chunks[0], 4)[0]
    ci, pos, out = 0, 8, []

    def skip(k):
        nonlocal ci, pos
        while k > 0:
            if pos >= len(chunks[ci]):
                ci, pos = ci + 1, 0
            step = min(k, len(chunks[ci]) - pos)
            pos, k = pos + step, k - step

    for _ in range(count):
        if pos >= len(chunks[ci]):
            ci, pos = ci + 1, 0
        cch, flags = struct.unpack_from("<HB", chunks[ci], pos)
        pos += 3
        runs = ext = 0
        if flags & 8:
            runs = struct.unpack_from("<H", chunks[ci], pos)[0]
            pos += 2
        if flags & 4:
            ext = struct.unpack_from("<I", chunks[ci], pos)[0]
            pos += 4
        wide, text = flags & 1, ""
        while cch > 0:
            if pos >= len(chunks[ci]):          # a string split across records restates its width
                ci += 1
                wide, pos = chunks[ci][0] & 1, 1
            avail = len(chunks[ci]) - pos
            take = min(cch, avail // 2 if wide else avail)
            raw = chunks[ci][pos:pos + take * (2 if wide else 1)]
            text += raw.decode("utf-16-le" if wide else "latin-1")
            pos, cch = pos + len(raw), cch - take
        skip(4 * runs + ext)
        out.append(text)
    return out


def _string(d, biff8):
    """A string stored in a cell record (16-bit length)."""
    n = struct.unpack_from("<H", d, 0)[0]
    if not biff8:
        return d[2:2 + n].decode("cp1252", "replace")
    flags, pos = d[2], 3
    if flags & 8:
        pos += 2
    if flags & 4:
        pos += 4
    return d[pos:pos + 2 * n].decode("utf-16-le") if flags & 1 else d[pos:pos + n].decode("latin-1")


def _cells(stream, start, biff8, sst):
    """{(row, col): value} for the sheet whose BOF record is at `start`."""
    cells, depth, pending = {}, 0, None
    for rid, d in _records(stream, start):
        if rid in (0x0809, 0x0409, 0x0209, 0x0009):
            depth += 1
            continue
        if rid == 0x000A:
            depth -= 1
            if depth == 0:
                break
            continue
        if depth != 1:
            continue
        if rid == 0x00FD:                                   # LABELSST
            r, c, _, i = struct.unpack_from("<HHHI", d)
            cells[r, c] = sst[i]
        elif rid in (0x0204, 0x00D6):                       # LABEL, RSTRING
            r, c = struct.unpack_from("<HH", d)
            cells[r, c] = _string(d[6:], biff8)
        elif rid == 0x0203:                                 # NUMBER
            r, c, _, v = struct.unpack_from("<HHHd", d)
            cells[r, c] = v
        elif rid == 0x027E:                                 # RK
            r, c, _, v = struct.unpack_from("<HHHI", d)
            cells[r, c] = _rk(v)
        elif rid == 0x00BD:                                 # MULRK
            r, c = struct.unpack_from("<HH", d)
            for k in range((len(d) - 6) // 6):
                cells[r, c + k] = _rk(struct.unpack_from("<I", d, 6 + 6 * k)[0])
        elif rid in (0x0006, 0x0206, 0x0406):               # FORMULA: keep the cached result
            r, c = struct.unpack_from("<HH", d)
            if d[12:14] == b"\xff\xff":
                pending = (r, c) if d[6] == 0 else None
            else:
                cells[r, c] = struct.unpack_from("<d", d, 6)[0]
        elif rid == 0x0207 and pending:                     # STRING result of the formula before it
            cells[pending] = _string(d, biff8)
            pending = None
    return cells


def xls_sheets(data):
    """[(sheet name, rows)] of an .xls file; rows are tuples, None where empty."""
    if data[:8] == OLE_MAGIC:
        stream = ole_workbook_stream(data)
    else:
        stream = data                                       # Excel 4 and earlier: a bare sheet
    rid, bof = next(_records(stream))
    if rid not in (0x0809, 0x0409, 0x0209, 0x0009):
        raise SystemExit("FAIL: not an Excel BIFF stream")
    biff8 = rid == 0x0809 and struct.unpack_from("<H", bof)[0] == 0x0600
    sheets, sst_chunks, in_sst = [], [], False
    if rid != 0x0809 or struct.unpack_from("<H", bof, 2)[0] != 0x0005:
        sheets = [("Sheet1", 0)]                            # no workbook globals: one sheet
    else:
        for rid, d in _records(stream):
            if rid == 0x000A:
                break
            if rid == 0x0085:                               # BOUNDSHEET
                offset, _state, kind = struct.unpack_from("<IBB", d)
                if biff8:
                    name = d[8:8 + 2 * d[6]].decode("utf-16-le") if d[7] & 1 else d[8:8 + d[6]].decode("latin-1")
                else:
                    name = d[7:7 + d[6]].decode("cp1252", "replace")
                if kind == 0:
                    sheets.append((name, offset))
            if rid == 0x00FC:
                sst_chunks, in_sst = [d], True
            elif rid == 0x003C and in_sst:
                sst_chunks.append(d)
            else:
                in_sst = False
    sst = _sst(sst_chunks) if sst_chunks else []
    out = []
    for name, offset in sheets:
        cells = _cells(stream, offset, biff8, sst)
        if not cells:
            out.append((name, []))
            continue
        n_rows = max(r for r, _ in cells) + 1
        n_cols = max(c for _, c in cells) + 1
        out.append((name, [tuple(cells.get((r, c)) for c in range(n_cols)) for r in range(n_rows)]))
    return out


def xlsx_sheets(data):
    wb = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    return [(ws.title, [tuple(r) for r in ws.iter_rows(values_only=True)]) for ws in wb.worksheets]


def table_rows(local_path, member, sheet_names, title_must_say):
    """Rows of the one sheet whose name is in sheet_names, after checking its title."""
    data = file_bytes(local_path, member)
    xlsx = (member or local_path).lower().endswith(".xlsx")
    sheets = xlsx_sheets(data) if xlsx else xls_sheets(data)
    hits = [rows for name, rows in sheets if re.sub(r"[^a-z0-9]", "", name.lower()) in sheet_names]
    if len(hits) != 1:
        raise SystemExit(f"FAIL: {source_name(local_path, member)}: expected one sheet named like "
                         f"{sorted(sheet_names)}, sheets are {[n for n, _ in sheets]}")
    title = " ".join(str(v) for r in hits[0][:6] for v in r if v is not None).upper()
    for words in title_must_say:
        if words.upper() not in title:
            raise SystemExit(f"FAIL: {source_name(local_path, member)}: title lacks {words!r}: {title[:160]!r}")
    return hits[0]


def source_name(local_path, member):
    return local_path if member is None else f"{local_path}/{member}"


WITHHELD = "D"                      # "Data withheld to limit disclosure" / "Disclosure standards not met"


def cell(v):
    """A table cell: int, WITHHELD, or None for empty / not applicable."""
    if v is None:
        return None
    if isinstance(v, (int, float)):
        if v != int(v):
            raise SystemExit(f"FAIL: fractional count {v!r}")
        return int(v)
    s = str(v).strip()
    if s in ("-", "–", "—"):          # "- Represents zero."
        return 0
    if s == "D":
        return WITHHELD
    if s in ("X", "NA", ""):
        return None
    if re.fullmatch(r"\d[\d,]*", s):
        return int(s.replace(",", ""))
    raise SystemExit(f"FAIL: unreadable cell {v!r}")


def squash(v):
    return re.sub(r"\s+", " ", str(v)).strip()


def header_row(rows, where):
    for i, r in enumerate(rows):
        if r and r[0] is not None and squash(r[0]).lower().startswith("type and class of admission"):
            return i
    raise SystemExit(f"FAIL: {where}: no 'Type and class of admission' header row")


# --------------------------------------------------------------------------
# Part 1. Green cards by major class, FY1986 on
# --------------------------------------------------------------------------

ALL = "All green cards"
IMMEDIATE = "Immediate relatives of citizens"
FAMILY = "Family-sponsored preferences"
EMPLOYMENT = "Employment-based preferences"
EB = ["EB-1 priority workers", "EB-2 advanced-degree professionals", "EB-3 skilled and other workers",
      "EB-4 special immigrants", "EB-5 investors"]
EB_PRE = "Employment-based, pre-1992 preferences"
FAM = ["F1 unmarried adult children of citizens", "F2 spouses and children of green-card holders",
       "F3 married children of citizens", "F4 siblings of citizens"]
DIVERSITY = "Diversity lottery"
HUMANITARIAN = "Refugees and asylees"
OTHER = "Other"
BROAD = [IMMEDIATE, FAMILY, EMPLOYMENT, DIVERSITY, HUMANITARIAN, OTHER]
CLASS_ORDER = [ALL, IMMEDIATE, FAMILY, *FAM, EMPLOYMENT, *EB, EB_PRE, DIVERSITY, HUMANITARIAN, OTHER]

NEW, OLD = "new", "old"
# (edition, file, zip member, layout). PRIMARY editions supply the figures: each
# fiscal year comes from the newest of them that prints it. COMPARE editions are
# read only to report how far another edition's figures are from the ones kept.
PRIMARY = [
    (2024, "2024/2026_0604_ohss_yearbook_lawful_permanent_residents_fy2024.xlsx", None, NEW),
    (2014, "2014/YRBK_2014_LPR_Excel_Final_0.zip", "table6.xls", NEW),
    (2010, "2010/LPR2010_0.zip", "table6.xlsx", NEW),
    (2005, "2005/LPR2005_0.zip", "table06.xls", NEW),
    (2004, "2004/LPR2004_2.zip", "Table 4D.xls", OLD),
]
COMPARE = [
    (2019, "2019/yrbk_2019_lpr_excel_final.zip", "fy2019_table6.xlsx", NEW),
    (1999, "1996-1999/ois_1999yb_4_0.zip", "Table_4.xls", OLD),
]
ROUNDED_FROM = 2023                 # editions from 2023 on round every cell to the nearest 10

# Table 6 (2005 edition on), TOTAL block. Three headings have rows beneath them:
# the two preference groups ("First:" ... "Fifth:") and immediate relatives
# (Spouses, Children, Parents). Every other row stands alone.
NEW_GROUPS = {"Family-sponsored preferences": ("FAMILY", "F"), "Employment-based preferences": ("EMPLOYMENT", "EB"),
              "Immediate relatives of U.S. citizens": ("IR", "IR")}
ORDINAL = {"First": 1, "Second": 2, "Third": 3, "Fourth": 4, "Fifth": 5}
NEW_ALONE = {"Refugees": "REFUGEES", "Asylees": "ASYLEES", "Diversity": "DV",
             "Children born abroad to alien residents": "BORN_ABROAD",
             "Children born abroad to noncitizen residents": "BORN_ABROAD"}
NEW_ALONE_UNUSED = ("Parolees", "Nicaraguan Adjustment and Central American Relief Act",
                    "Haitian Refugee Immigration Fairness Act", "Cancellation of removal",
                    "Certain Iraqis and Afghans employed by U.S. Government", "Victims of human trafficking",
                    "Victims of crimes", "Other")

# Table 4 (2004 edition and earlier): exact row label -> key.
OLD_ROWS = {
    "Total, all immigrants": "ALL",
    "New arrivals": "ARRIVALS",
    "Adjustments": "ADJUSTMENTS",
    "Spouses": "IR_SPOUSES",
    "Children": "IR_CHILDREN",
    "Parents": "IR_PARENTS",
    "Family-sponsored immigrants": "FAMILY",
    "Unmarried sons/daughters of U.S. citizens": "F1",
    "Spouses of alien residents": "F2",
    "Married sons/daughters of U.S. citizens": "F3",
    "Siblings of U.S. citizens": "F4",
    "Employment-based immigrants": "EMPLOYMENT",
    "Priority workers": "EB1",
    "Professionals with advanced degrees or aliens of exceptional ability": "EB2",
    "Skilled workers, professionals, other workers": "EB3",
    "Special immigrants": "EB4",
    "Employment creation": "EB5",
    "Pre-1992": "EBPRE",
    "Immediate relatives of U.S. citizens": "IR",
    "Refugees and asylees": "REF",
    "Refugees adjustments": "REFUGEES",
    "Asylee adjustments": "ASYLEES",
    "Diversity": "DV",
    "Diversity transition": "DVT",
}
OLD_FOOTNOTE = re.compile(r"\s+\d(\s*,\s*\d)*$")        # "Employment-based immigrants  2, 3"


def header_years(row, where):
    years = []
    for v in row[1:]:
        if v is None:
            continue
        m = re.match(r"^(\d{4})(\.0)?(\s+\d)?$", squash(v))     # "1998 1" carries a footnote mark
        if not m:
            raise SystemExit(f"FAIL: {where}: unexpected column heading {v!r}")
        years.append((row.index(v), int(m.group(1))))
    if len(years) < 5 or [y for _, y in years] != list(range(years[0][1], years[0][1] + len(years))):
        raise SystemExit(f"FAIL: {where}: year columns are not consecutive: {years}")
    return years


def must_add_up(where, what, fy, whole, parts, rounded):
    """A printed total against its printed parts: exact, or 5 per rounded cell."""
    if any(not isinstance(v, int) for v in [whole, *parts]):
        return
    allowed = 5 * (len(parts) + 1) if rounded else 0
    if abs(whole - sum(parts)) > allowed:
        raise SystemExit(f"FAIL: {where}: FY{fy} {what}: printed {whole:,}, parts add to {sum(parts):,}")


def read_major_new(rows, where, rounded):
    """Table 6, TOTAL block -> {key: {fiscal year: cell}}."""
    h = header_row(rows, where)
    years = header_years(rows[h], where)
    out, section, group, alone = {}, None, None, []
    for r in rows[h + 1:]:
        if r[0] is None:
            continue
        label = squash(r[0])
        if all(v is None for v in r[1:]):
            if label.isupper():
                if section == "TOTAL":
                    break
                section = label
                continue
            raise SystemExit(f"FAIL: {where}: row without figures inside the table: {label!r}")
        if section != "TOTAL":
            raise SystemExit(f"FAIL: {where}: figures before the TOTAL block: {label!r}")
        values = {y: cell(r[i]) for i, y in years}
        word = label.split(":")[0]
        relative = re.fullmatch(r"(Spouses|Children|Parents)( ?\d)?", label)    # "Children1": a footnote mark
        if label == "Total":
            key = "ALL"
        elif label in NEW_GROUPS:
            key, group = NEW_GROUPS[label]
            alone.append(values)
        elif word in ORDINAL and ":" in label and group in ("F", "EB"):
            key = f"{group}{ORDINAL[word]}"
        elif relative and group == "IR":
            key = "IR_" + relative.group(1).upper()
        else:
            group = None
            alone.append(values)
            key = NEW_ALONE.get(label)
            if key is None:
                if not label.startswith(NEW_ALONE_UNUSED):
                    raise SystemExit(f"FAIL: {where}: unfamiliar row {label!r}")
                continue
        if key in out:
            raise SystemExit(f"FAIL: {where}: row {label!r} appears twice")
        out[key] = values
    wanted = {"ALL", "IR", "IR_SPOUSES", "IR_CHILDREN", "IR_PARENTS", "FAMILY", "EMPLOYMENT",
              "REFUGEES", "ASYLEES", "DV", "F1", "F2", "F3", "F4", "EB1", "EB2", "EB3", "EB4", "EB5"}
    if set(out) - {"BORN_ABROAD"} != wanted:
        raise SystemExit(f"FAIL: {where}: rows found {sorted(out)} are not the rows expected")
    for _, fy in years:                         # the table must add up the way it is printed
        must_add_up(where, "all classes", fy, out["ALL"][fy], [v[fy] for v in alone], rounded)
        must_add_up(where, "immediate relatives", fy, out["IR"][fy],
                    [out[k][fy] for k in ("IR_SPOUSES", "IR_CHILDREN", "IR_PARENTS")], rounded)
    return out


def read_major_old(rows, where):
    """Table 4 of the 2004 edition and earlier -> {key: {fiscal year: cell}}."""
    h = header_row(rows, where)
    years = header_years(rows[h], where)
    out, carry = {}, ""
    for r in rows[h + 1:]:
        if r[0] is None:
            continue
        label = squash(r[0])
        if all(v is None for v in r[1:]):
            if out and re.match(r"^(\d|\*|-|D|X)\s", label + " "):      # the footnotes
                break
            carry = (carry + " " + label).strip()                     # a label printed on two lines
            continue
        label = OLD_FOOTNOTE.sub("", (carry + " " + label).strip())
        carry = ""
        key = OLD_ROWS.get(label)
        if key is None:
            continue
        if key in out:
            raise SystemExit(f"FAIL: {where}: row {label!r} appears twice")
        out[key] = {y: cell(r[i]) for i, y in years}
    if set(out) != set(OLD_ROWS.values()):
        raise SystemExit(f"FAIL: {where}: missing rows {sorted(set(OLD_ROWS.values()) - set(out))}")
    for _, fy in years:                         # the table must add up the way it is printed
        must_add_up(where, "new arrivals + adjustments", fy, out["ALL"][fy],
                    [out["ARRIVALS"][fy], out["ADJUSTMENTS"][fy]], False)
        must_add_up(where, "immediate relatives", fy, out["IR"][fy],
                    [out[k][fy] for k in ("IR_SPOUSES", "IR_CHILDREN", "IR_PARENTS")], False)
    return out


def standard_classes(raw, fy, where):
    """One fiscal year of either layout -> {class: total} in this file's classes."""
    def need(key):
        v = raw[key][fy]
        if not isinstance(v, int):
            raise SystemExit(f"FAIL: {where}: FY{fy} {key} is {v!r}, a figure is needed")
        return v

    def optional(key):
        v = raw.get(key, {}).get(fy)
        if v == WITHHELD:
            raise SystemExit(f"FAIL: {where}: FY{fy} {key} is withheld")
        return v

    out = {ALL: need("ALL"), IMMEDIATE: need("IR"), FAMILY: need("FAMILY"), EMPLOYMENT: need("EMPLOYMENT")}
    for name, key in zip(FAM, ("F1", "F2", "F3", "F4")):
        out[name] = need(key)
    for name, key in zip(EB, ("EB1", "EB2", "EB3", "EB4", "EB5")):
        v = optional(key)
        if v is not None:                       # "X Not applicable" before the 1990 Act took effect
            out[name] = v
    pre = optional("EBPRE")
    if pre is not None:
        out[EB_PRE] = pre
    out[DIVERSITY] = (optional("DV") or 0) + (optional("DVT") or 0)
    if "REF" in raw:
        out[HUMANITARIAN] = need("REF")
        if out[HUMANITARIAN] != need("REFUGEES") + need("ASYLEES"):
            raise SystemExit(f"FAIL: {where}: FY{fy} refugees + asylees do not add to their printed subtotal")
    else:
        out[HUMANITARIAN] = need("REFUGEES") + need("ASYLEES")
    out[OTHER] = out[ALL] - sum(out[c] for c in BROAD if c != OTHER)
    return out


def read_edition(edition, local_path, member, layout):
    """(source name, {fiscal year: {class: total}}, the rows as printed)."""
    where = source_name(local_path, member)
    if layout == NEW:
        rows = table_rows(local_path, member, {"table6"}, ["Table 6", "BY TYPE AND MAJOR CLASS OF ADMISSION"])
        raw = read_major_new(rows, where, edition >= ROUNDED_FROM)
    else:
        rows = table_rows(local_path, member, {"table4"}, ["Table 4", "BY TYPE AND SELECTED CLASS OF ADMISSION"])
        raw = read_major_old(rows, where)
    return where, {fy: standard_classes(raw, fy, where) for fy in sorted(raw["ALL"])}, raw


def long_series():
    """Rows of the long CSV, plus every edition read (for the overlap report)."""
    editions = {}
    for edition, local_path, member, layout in PRIMARY + COMPARE:
        editions[edition] = read_edition(edition, local_path, member, layout)
    primaries = [e for e, *_ in PRIMARY]
    chosen = {}
    for edition in sorted(primaries):               # newer editions overwrite older ones
        for fy in editions[edition][1]:
            chosen[fy] = edition
    rows = []
    for fy in sorted(chosen):
        source, data, _ = editions[chosen[fy]]
        for name in CLASS_ORDER:
            if name in data[fy]:
                rows.append({"fiscal_year": fy, "class": name, "total": data[fy][name],
                             "edition": chosen[fy], "source_file": source})
    return rows, editions, chosen


# --------------------------------------------------------------------------
# Part 2. Principals, spouses and children by preference class
# --------------------------------------------------------------------------

DETAILED = {    # fiscal year -> (file, zip member) holding that year's Table 7
    2024: ("2024/2026_0604_ohss_yearbook_lawful_permanent_residents_fy2024.xlsx", None),
    2023: ("2023/2024_0906_ohss_yearbook_lawful_permanent_residents_fy2023_0.xlsx", None),
    2022: ("2022/2023_0818_plcy_yearbook_lawful_permanent_residents_fy2022_0.xlsx", None),
    2021: ("2021/2022_0405_plcy_lawful_permanent_residents_fy2021_excel_1.zip", "fy2021_table7d.xlsx"),
    2020: ("2020/21_0920_plcy_2020_yrbk_lpr_excel_final.zip", "fy2020_table7d.xlsx"),
    2019: ("2019/yrbk_2019_lpr_excel_final.zip", "fy2019_table7d.xlsx"),
    2018: ("2018/yrbk_2018_lpr_excel_final.zip", "fy2018_table7d.xlsx"),
    2017: ("2017/YRBK_2017_LPR_Excel_Final.zip", "fy2017_table7d.xlsx"),
    2016: ("2016/YRBK_2016_LPR_Excel_Final_0.zip", "fy2016_table7d.xls"),
    2015: ("2015/YRBK_2015_LPR_Excel_Final_2.zip", "fy2015_table7d.xls"),
    2014: ("2014/YRBK_2014_LPR_Excel_Final_0.zip", "table7d.xls"),
    2013: ("2013/LPR_2013_0.zip", "2013_table7d.xls"),
    # 2012: the archive holds only the supplementary tables and the PDF for this edition
    2011: ("2011/LPR2011_0.zip", "table7d.xls"),
    2010: ("2010/LPR2010_0.zip", "table7d.xlsx"),
    2009: ("2009/LPR2009_0.zip", "table07d.xls"),
    2008: ("2008/LPR2008_0.zip", "Table 07D.xls"),
    2007: ("2007/LPR2007_0.zip", "Table 07D.xls"),
    2006: ("2006/LPR2006_0.zip", "Table 07D.xls"),
    2005: ("2005/LPR2005_0.zip", "table07.xls"),
}

PRINCIPAL, SPOUSE, CHILD, EITHER = "principal", "spouse", "child", "spouse or child"
SKILLED, UNSKILLED, SCHEDULE_A = ("EB-3 skilled workers and professionals", "EB-3 other workers",
                                  "EB-3 Schedule A and Chinese Student Protection Act")
PREFERENCE_CLASS = {("Family-sponsored preferences", n): f"F{n}" for n in (1, 2, 3, 4)}
PREFERENCE_CLASS.update({("Employment-based preferences", n): f"EB-{n}" for n in (1, 2, 3, 4, 5)})
DEPENDENT_ORDER = ["EB-1", "EB-2", "EB-3", SKILLED, UNSKILLED, SCHEDULE_A, "EB-4", "EB-5",
                   "F1", "F2", "F2A", "F2B", "F3", "F4"]

CLASS_CODE = re.compile(r"\s*\(([A-Z][A-Z0-9]\d)\)$")       # every detail line ends "(E11)"
A_CODE = r"[A-Z][A-Z0-9]\d\b"
# Headings of Table 7 that are not a preference ("First: ..."): each ends the class before it.
MAJOR_HEADINGS = (
    "Total, all immigrants", "Family-sponsored preferences", "Employment-based preferences",
    "Immediate relatives of U.S. citizens", "Diversity", "Refugees and asylees", "Refugees", "Asylees", "Parolees",
    "Cancellation of removal", "Certain Iraqis and Afghans employed by U.S. Government",
    "Haitian Refugee Immigration Fairness Act (HRIFA, P.L. 105-277)", "IRCA legalization",
    "IRCA legalization dependents", "Nicaraguan and Central American Relief Act (NACARA Section 202, P.L. 105-100)",
    "Victims of human trafficking", "Victims of crimes and their immediate relatives",
    "Victims of crimes and their spouses and children", "Victims of crimes, and their spouses and children", "Other")

# Family members of the principal: the line names the principal's class code
# ("Spouses of E21 or E26") or, in the third and fourth family preferences, the
# principal itself ("Spouses of married sons/daughters of U.S. citizens").
FAMILY_MEMBER_LINES = [
    (rf"Spouses or children of {A_CODE}", EITHER),
    (rf"Spouses? of {A_CODE}", SPOUSE),
    (rf"(Children|Child|Certain unmarried children|Certain unmarried sons/daughters) of {A_CODE}", CHILD),
    (r"Spouses of (married sons/daughters|brothers/sisters) of U\.S\. citizens\b", SPOUSE),
    (r"Children of (married sons/daughters|brothers/sisters) of U\.S\. citizens\b", CHILD),
]
# Principals: the person the petition is for. (wording, sub-class). In the second
# family preference the principal IS the spouse or child of a resident, so those
# lines are principals although they begin "Spouses of" / "Children of".
PRINCIPAL_LINES = {
    "F1": [(r"Unmarried (Amerasian )?sons/daughters of U\.S\. citizens\b", None)],
    "F2": [(r"Spouses of (alien|lawful permanent) residents\b", "F2A"),
           (r"(Children|Step-children) of (alien|lawful permanent) residents\b", "F2A"),
           (r"Unmarried (sons/daughters|children|step-children) of (alien|lawful permanent) residents\b", "F2B")],
    "F3": [(r"Married (Amerasian )?sons/daughters of U\.S\. citizens\b", None)],
    "F4": [(r"Brothers/sisters of U\.S\. citizens\b", None)],
    "EB-1": [(r"(Aliens|Workers) with extraordinary ability\b", None),
             (r"Outstanding professors or researchers\b", None),
             (r"Multinational executives or managers\b", None)],
    "EB-2": [(r"Professionals holding advanced degrees\b", None), (r"Soviet scientists\b", None)],
    "EB-3": [(r"Skilled workers\b", SKILLED), (r"Professionals with baccalaureate degrees\b", SKILLED),
             (r"Needed unskilled workers\b", UNSKILLED),
             (r"Schedule\W+0?\W*A worker\b", SCHEDULE_A),
             (r"Chinese Student Protection Act \(CSPA\) principals\b", SCHEDULE_A)],
    "EB-4": [(w, None) for w in (
        r"Broadcast \(IBC[BG] of BBG\) employees\b", r"Certain Iraqis employed by US Government\b",
        r"Certain surviving spouses of deceased international organization employees\b",
        r"Employees of U\.S\. government abroad\b", r"Foreign medical school graduate\b",
        r"Former U\.S\. government employees in the Panama Canal Zone\b",
        r"Former employees of the Panama Canal Company or Canal Zone [Gg]overnment\b",
        r"Juvenile court dependents\b", r"Lost citizenship through\b", r"Ministers\b", r"Religious workers\b",
        r"Retired NATO-6 civilian employees\b", r"Retired employees of international organizations\b",
        r"Special immigrant interpreters\b", r"U\.S\. Armed Forces personnel\b",
        r"United States Government significant immigrant visa employee\b")],
    "EB-5": [(r"Employment creation\b", None), (r"Investor pilot program\b", None),
             (r"(Non-regional|Regional) center (set aside|unreserved pool)\b", None)],
}


def read_detailed(fy, local_path, member):
    """Table 7 -> ({class: (total, adjustments, new arrivals)}, [(class, wording, code, adjustments, new arrivals)])."""
    where = source_name(local_path, member)
    rows = table_rows(local_path, member, {"table7", "table7d"},
                      ["Table 7", "BY TYPE AND DETAILED CLASS OF ADMISSION", f"FISCAL YEAR {fy}"])
    h = header_row(rows, where)
    columns = [squash(v).lower() for v in rows[h][1:4]]
    if columns[0] != "total" or not columns[1].startswith("adjustments") or columns[2] != "new arrivals":
        raise SystemExit(f"FAIL: {where}: unexpected columns {columns}")
    headers, lines, major, cls = {}, [], None, None
    for r in rows[h + 1:]:
        if r[0] is None:
            continue
        label = squash(r[0])
        if all(v is None for v in r[1:4]):
            if re.match(r"^(D |- |X |Notes?:|Source:)", label):          # the footnotes end the table
                break
            raise SystemExit(f"FAIL: {where}: row without figures inside the table: {label!r}")
        total, adjustments, arrivals = (cell(v) for v in r[1:4])
        m = CLASS_CODE.search(label)
        if m is None:                                                   # a heading with its subtotal
            word = label.split(":")[0]
            if word in ORDINAL and ":" in label:
                cls = PREFERENCE_CLASS.get((major, ORDINAL[word]))
                if cls is None:
                    raise SystemExit(f"FAIL: {where}: preference heading outside the preferences: {label!r}")
                if cls in headers or not all(isinstance(v, int) for v in (total, adjustments, arrivals)):
                    raise SystemExit(f"FAIL: {where}: bad subtotal row {label!r}")
                headers[cls] = (total, adjustments, arrivals)
            elif label in MAJOR_HEADINGS:
                major, cls = label, None
            else:
                raise SystemExit(f"FAIL: {where}: neither a known heading nor a line with a class code: {label!r}")
            continue
        if cls is not None:
            if adjustments is None or arrivals is None:
                raise SystemExit(f"FAIL: {where}: empty cell in line {label!r}")
            lines.append((cls, CLASS_CODE.sub("", label), m.group(1), adjustments, arrivals))
    if set(headers) != set(PREFERENCE_CLASS.values()):
        raise SystemExit(f"FAIL: {where}: preference subtotals found: {sorted(headers)}")
    return headers, lines


def classify(lines_by_year):
    """Wording -> (sub-class, role) for every line; fails on wording it does not know."""
    principal_sub = {}                       # (class, code) -> sub-class, for the family-member lines
    roles = {}
    for fy, lines in lines_by_year.items():
        for cls, wording, code, _, _ in lines:
            if any(re.match(p, wording) for p, _ in FAMILY_MEMBER_LINES):
                continue
            subs = [sub for p, sub in PRINCIPAL_LINES[cls] if re.match(p, wording)]
            if len(subs) != 1:
                raise SystemExit(f"FAIL: FY{fy} {cls}: cannot tell who this line counts: {wording!r} ({code})")
            if principal_sub.setdefault((cls, code), subs[0]) != subs[0]:
                raise SystemExit(f"FAIL: class code {code} changes sub-class between editions")
            roles[cls, wording, code] = (subs[0], PRINCIPAL)
    for fy, lines in lines_by_year.items():
        for cls, wording, code, _, _ in lines:
            if (cls, wording, code) in roles:
                continue
            role = next(role for p, role in FAMILY_MEMBER_LINES if re.match(p, wording))
            named = re.findall(A_CODE, wording.split(" of ", 1)[1])
            subs = {principal_sub[cls, c] for c in named if (cls, c) in principal_sub}
            if (cls, code) in principal_sub or (named and len(subs) != 1) or \
                    (not named and cls not in ("F3", "F4")):
                raise SystemExit(f"FAIL: FY{fy} {cls}: cannot place family-member line {wording!r} ({code})")
            roles[cls, wording, code] = (subs.pop() if subs else None, role)
    return roles


NEARBY_YEARS = 3            # how far to look for a withheld line's usual size
INFER_FROM = 50             # smallest remainder worth inferring; below it, people stay unallocated


def nearby_count(published, cls, code, column, fy):
    """The line's printed count in the nearest other year within NEARBY_YEARS; 2 if it has none."""
    series = published.get((cls, code, column), {})
    near = [(abs(y - fy), -v) for y, v in series.items() if y != fy and abs(y - fy) <= NEARBY_YEARS]
    return max(2, -min(near)[1]) if near else 2


def allocate(fy, cls, header, lines, key_of, published, rounded, log):
    """
    Add one class's lines up by key_of(line). Withheld cells ("D") are settled
    column by column (adjustments, new arrivals) against the printed subtotal:
      * every withheld line in the column has the same key -> the remainder is
        theirs, exactly;
      * the withheld lines have different keys and the remainder is under
        INFER_FROM, or no more than 2 per line (DHS withholds counts of 1 and
        2) -> it stays unallocated;
      * otherwise one withheld line must be large: DHS also withholds one
        ordinary cell so that the small ones cannot be found by subtraction. If
        one line's count in nearby years is at least ten times the others'
        together, the remainder goes to its key, less 2 for each withheld line
        with another key, and is reported as inferred; if not, it all stays
        unallocated.
    Returns ({key: count}, {key: inferred part}, unallocated, largest rounding gap).
    """
    counts, inferred, unallocated, gap = {}, {}, 0, 0
    for column, name in ((0, "adjustments"), (1, "new arrivals")):
        withheld = []
        known = 0
        for line in lines:
            v = line[3 + column]
            if v == WITHHELD:
                withheld.append(line)
            else:
                counts[key_of(line)] = counts.get(key_of(line), 0) + v
                known += v
        remainder = header[1 + column] - known
        if not withheld:
            if rounded:
                gap = max(gap, abs(remainder))
            elif remainder:
                raise SystemExit(f"FAIL: FY{fy} {cls} {name}: lines add to {known}, subtotal is {header[1 + column]}")
            continue
        if remainder < len(withheld):
            raise SystemExit(f"FAIL: FY{fy} {cls} {name}: {len(withheld)} withheld lines but only {remainder} left")
        keys = {key_of(line) for line in withheld}
        if len(keys) == 1:
            k = keys.pop()
            counts[k] = counts.get(k, 0) + remainder
            continue
        if remainder >= max(INFER_FROM, 2 * len(withheld) + 1):
            usual = [nearby_count(published, cls, line[2], column, fy) for line in withheld]
            big = withheld[usual.index(max(usual))]
            others = [line for line in withheld if key_of(line) != key_of(big)]
            rest = sum(u for u, line in zip(usual, withheld) if key_of(line) != key_of(big))
            if max(usual) >= 10 * rest:
                k, share = key_of(big), remainder - 2 * len(others)
                counts[k] = counts.get(k, 0) + share
                inferred[k] = inferred.get(k, 0) + share
                unallocated += 2 * len(others)
                if log is not None:
                    log.append(f"  FY{fy} {cls} {name}: {remainder} in withheld lines "
                               f"{', '.join(f'{line[2]}~{u}' for line, u in zip(withheld, usual))}"
                               f" -> {share} to {big[2]} ({k})")
                continue
            if log is not None:
                log.append(f"  FY{fy} {cls} {name}: {remainder} in withheld lines "
                           f"{', '.join(f'{line[2]}~{u}' for line, u in zip(withheld, usual))}"
                           f" -> NOT allocated (no line clearly the large one)")
        unallocated += remainder
    return counts, inferred, unallocated, gap


def dependents():
    """Rows of the dependents CSV, the printed class totals, and notes for the run log."""
    tables = {fy: read_detailed(fy, *src) for fy, src in DETAILED.items()}
    roles = classify({fy: lines for fy, (_, lines) in tables.items()})
    published = {}
    for fy, (_, lines) in tables.items():
        for cls, _, code, adjustments, arrivals in lines:
            for column, v in enumerate((adjustments, arrivals)):
                if isinstance(v, int) and v > 0:
                    published.setdefault((cls, code, column), {})[fy] = v
    rows, log, worst_gap, mapping = [], [], (0, None), {}
    for fy in sorted(tables):
        headers, lines = tables[fy]
        rounded = fy >= ROUNDED_FROM
        source = source_name(*DETAILED[fy])
        for cls in sorted(headers, key=DEPENDENT_ORDER.index):
            mine = [line for line in lines if line[0] == cls]
            for line in mine:
                mapping.setdefault((cls, *roles[cls, line[1], line[2]]), set()).add(
                    re.sub(r", (new arrivals|adjustments|arrivals)\b", "", line[1]))
            total = headers[cls][0]
            if not rounded and total != headers[cls][1] + headers[cls][2]:
                raise SystemExit(f"FAIL: FY{fy} {cls}: subtotal is not adjustments + new arrivals")
            counts, inferred, unallocated, gap = allocate(
                fy, cls, headers[cls], mine, lambda l: roles[cls, l[1], l[2]][1], published, rounded, log)
            unallocated += counts.pop(EITHER, 0)        # "Spouses or children of ..." lines
            if gap > worst_gap[0]:
                worst_gap = (gap, f"FY{fy} {cls}")
            rows.append({"fiscal_year": fy, "class": cls, "principals": counts.get(PRINCIPAL, 0),
                         "spouses": counts.get(SPOUSE, 0), "children": counts.get(CHILD, 0), "total": total,
                         "source_file": source, "unallocated": unallocated,
                         "inferred": sum(inferred.values()), "_lines": len(mine)})
            subs = sorted({roles[cls, l[1], l[2]][0] for l in mine} - {None}, key=DEPENDENT_ORDER.index)
            if not subs:
                continue
            counts, inferred, _, _ = allocate(
                fy, cls, headers[cls], mine, lambda l: roles[cls, l[1], l[2]], published, rounded, None)
            for sub in subs:
                p, s, c = (counts.get((sub, role), 0) for role in (PRINCIPAL, SPOUSE, CHILD))
                rows.append({"fiscal_year": fy, "class": sub, "principals": p, "spouses": s, "children": c,
                             "total": p + s + c, "source_file": source, "unallocated": "",
                             "inferred": sum(v for (k, _), v in inferred.items() if k == sub)})
    rows.sort(key=lambda r: (r["fiscal_year"], DEPENDENT_ORDER.index(r["class"])))
    return rows, {fy: h for fy, (h, _) in tables.items()}, log, worst_gap, mapping


# --------------------------------------------------------------------------
# Checks, report, output
# --------------------------------------------------------------------------

SITE_CLASSES = {    # class names in data/legal_classes.csv -> names here
    "Priority workers (EB-1)": EB[0], "Advanced-degree professionals (EB-2)": EB[1],
    "Skilled and other workers (EB-3)": EB[2], "Special immigrants (EB-4)": EB[3], "Investors (EB-5)": EB[4],
    "Unmarried adult children of citizens (F1)": FAM[0], "Spouses and children of green-card holders (F2)": FAM[1],
    "Married children of citizens (F3)": FAM[2], "Siblings of citizens (F4)": FAM[3],
}
SITE_GROUPS = {"Immediate relatives of citizens": IMMEDIATE, "Family-sponsored preferences": FAMILY,
               "Employment-based preferences": EMPLOYMENT, "Diversity lottery": DIVERSITY,
               "Refugees and asylees": HUMANITARIAN, "Other classes": OTHER}
# Rounded cells behind each figure here that are not the very cells the site adds up.
OWN_ROUNDED_CELLS = {ALL: 1, IMMEDIATE: 1, FAMILY: 1, EMPLOYMENT: 1, OTHER: 7}
ANCHORS = {1992: 116_000, 2005: 247_000, 2022: 270_000}     # employment-based, sanity only


def check_against_site(series, born_abroad, failures):
    """
    The site's file, added up to the classes here. One difference is expected and
    is checked rather than waved through: the site's file counts the yearbook row
    "Children born abroad to noncitizen residents" (born_abroad) with the children
    of citizens, inside immediate relatives; the yearbook prints that row outside
    the immediate-relatives subtotal, so here it is part of Other.
    """
    path = ROOT / "data" / "legal_classes.csv"
    site, cells = {}, {}
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            fy, n = int(r["fiscal_year"]), int(r["total"])
            names = [ALL, SITE_GROUPS[r["group"]]] + ([SITE_CLASSES[r["class"]]] if r["class"] in SITE_CLASSES else [])
            for name in names:
                site[fy, name] = site.get((fy, name), 0) + n
                cells[fy, name] = cells.get((fy, name), 0) + 1
    years = sorted({fy for fy, _ in site})
    worst, moved = {}, {}
    for (fy, name), n in sorted(site.items()):
        if (fy, name) not in series:
            failures.append(f"site has FY{fy} {name} but the long series does not")
            continue
        diff = series[fy, name] - n
        own = OWN_ROUNDED_CELLS.get(name, 0)
        allowed = 5 * (cells[fy, name] + own) if own else 0
        shift = {IMMEDIATE: -1, OTHER: 1}.get(name, 0) * (born_abroad.get(fy) or 0)
        if abs(diff) > allowed and shift and abs(diff - shift) <= allowed + 5:
            moved[fy] = abs(shift)
            diff -= shift
        if abs(diff) > allowed:
            failures.append(f"FY{fy} {name}: long series {series[fy, name]:,} vs site {n:,} (allowed {allowed})")
        if abs(diff) >= abs(worst.get(name, (0, 0, 0))[0]):
            worst[name] = (diff, fy, allowed)
    print(f"\nCHECK 1  long series vs data/legal_classes.csv, FY{years[0]}-{years[-1]} "
          f"({len(site)} figures; DHS rounds each cell to 10, so sums may differ by 5 per cell)")
    for name in CLASS_ORDER:
        if name in worst:
            diff, fy, allowed = worst[name]
            print(f"  {name:<46} largest difference {diff:>5} (FY{fy}), allowed {allowed}")
    if moved:
        print("  NOTE the differences above for immediate relatives and Other are after setting aside the row\n"
              "       'Children born abroad to noncitizen residents', which data/legal_classes.csv counts under\n"
              "       immediate relatives (as children of citizens) and the yearbook, and this series, do not:\n"
              "       " + "  ".join(f"{fy}: {n:,}" for fy, n in sorted(moved.items())))
    if years != list(range(2015, 2025)):
        failures.append(f"data/legal_classes.csv covers {years[0]}-{years[-1]}, expected 2015-2024")


def check_sums(series, chosen, failures):
    years = sorted(chosen)
    print("\nCHECK 2  broad groups add up to all green cards; size of 'Other' (All minus the five groups)")
    line = []
    for fy in years:
        total = sum(series[fy, c] for c in BROAD)
        if total != series[fy, ALL] or series[fy, OTHER] < 0:
            failures.append(f"FY{fy}: broad groups add to {total:,}, all green cards {series[fy, ALL]:,}, "
                            f"Other {series[fy, OTHER]:,}")
        line.append(f"{fy}: {series[fy, OTHER]:,} ({100 * series[fy, OTHER] / series[fy, ALL]:.0f}%)")
    for i in range(0, len(line), 6):
        print("  " + "   ".join(line[i:i + 6]))

    for label, group, parts in (("CHECK 3  EB-1..EB-5 (and, to FY1992, visas under the pre-1992 preferences)",
                                 EMPLOYMENT, EB + [EB_PRE]),
                                ("CHECK 3b F1..F4", FAMILY, FAM)):
        worst = (0, None)
        for fy in years:
            gap = series[fy, group] - sum(series.get((fy, c), 0) for c in parts)
            allowed = 5 * (len(parts) + 1) if chosen[fy] >= ROUNDED_FROM else 0
            if abs(gap) > allowed:
                failures.append(f"FY{fy}: {group} is {gap:+,} away from the sum of its classes (allowed {allowed})")
            if abs(gap) >= abs(worst[0]):
                worst = (gap, fy)
        print(f"\n{label} add up to {group}: largest gap {worst[0]:+} (FY{worst[1]}); "
              f"exact before the {ROUNDED_FROM} edition's rounding")
    print("\nSANITY   employment-based preferences against figures remembered from elsewhere (not used as data)")
    for fy, about in ANCHORS.items():
        got = series[fy, EMPLOYMENT]
        print(f"  FY{fy}: {got:,} (expected about {about:,})")
        if abs(got - about) > 2_000:
            failures.append(f"FY{fy} employment-based {got:,} is not near {about:,}")


def overlap_report(editions, chosen):
    print("\nOVERLAPS every other edition read, against the figure kept (the newest primary edition's)")
    for edition in sorted(editions, reverse=True):
        data = editions[edition][1]
        for kept_edition in sorted({chosen[fy] for fy in data if fy in chosen} - {edition}, reverse=True):
            years = [fy for fy in data if chosen.get(fy) == kept_edition]
            rounded = max(edition, kept_edition) >= ROUNDED_FROM
            cells = differing = 0
            worst, by_class = (0, None, None), {ALL: [], EMPLOYMENT: []}
            for fy in years:
                kept = editions[kept_edition][1][fy]
                for name, v in data[fy].items():
                    if name not in kept:
                        continue
                    cells += 1
                    diff = v - kept[name]
                    allowed = 5 * {OTHER: 7, HUMANITARIAN: 2}.get(name, 1) if rounded else 0
                    if abs(diff) > allowed:
                        differing += 1
                        if abs(diff) > abs(worst[0]):
                            worst = (diff, name, fy)
                        if name in by_class:
                            by_class[name].append(f"{fy} {diff:+,}")
            print(f"  {edition} edition vs {kept_edition} edition (kept), FY{min(years)}-{max(years)}: "
                  f"{differing} of {cells} figures differ" + (" by more than rounding" if rounded else "")
                  + (f"; largest {worst[0]:+,} ({worst[1]}, FY{worst[2]})" if differing else ""))
            for name, diffs in by_class.items():
                if diffs:
                    print(f"      {name}, {edition} edition minus kept: {'; '.join(diffs)}")


# Second reading. The spreadsheets of the 2014, 2005 and 2004 editions are old
# binary .xls files, read by the decoder at the top of this file. Each row is
# looked for, as one run of figures, in the text of the printed yearbook (PDF):
# the same edition's, and for the years the 2004 book no longer printed, the
# 1996 yearbook's. (edition read from .xls, PDF, title of the table in it)
PRINTED = [
    (2014, "2014/DHS_2014_Yearbook.pdf", "BY TYPE AND MAJOR CLASS OF ADMISSION"),
    (2005, "2005/OIS_2005_Yearbook.pdf", "BY TYPE AND MAJOR CLASS OF ADMISSION"),
    (2004, "2004/Yearbook2004.pdf", "BY TYPE AND SELECTED CLASS OF ADMISSION"),
    (2004, "1996-1999/ins_yearbook_immigration_statistics_1996.pdf", "BY TYPE AND SELECTED CLASS OF ADMISSION"),
]


def printed_pages(pdf_path, title):
    """[(fiscal years in the column headings, text)] for each page of the PDF that prints the table."""
    pages = []
    with pdfplumber.open(RAW / pdf_path) as pdf:
        for page in pdf.pages[10:70]:
            text = re.sub(r"[–—−�]", "-", squash(page.extract_text() or ""))
            m = re.search(r"Type and class of admission((?: \d{4}(?: \d\b)?)+)", text)     # "1998 1": a footnote
            if m and title in text.upper():
                pages.append(([int(y) for y in re.findall(r"\d{4}", m.group(1))], text))
            elif pages:
                break
    return pages


def as_printed(v):
    return "X" if v is None else "D" if v == WITHHELD else "-" if v == 0 else f"{v:,}"


def check_in_print(editions, chosen, failures):
    print("\nCHECK 5  second reading: rows read from .xls spreadsheets, looked up in the printed yearbooks (PDF)")
    confirmed = set()
    for edition, pdf_path, title in PRINTED:
        raw = editions[edition][2]
        pages = printed_pages(pdf_path, title)
        found, missing, years_seen = set(), set(), set()
        for years, text in pages:
            if any(fy not in raw["ALL"] for fy in years):
                continue
            years_seen.update(years)
            for key, values in raw.items():
                if " ".join(as_printed(values[fy]) for fy in years) in text:
                    found.update((key, fy) for fy in years)
        for key in raw:
            missing.update((key, fy) for fy in years_seen if (key, fy) not in found)
        confirmed.update((edition, key, fy) for key, fy in found)
        span = f"FY{min(years_seen)}-{max(years_seen)}" if years_seen else "table not found"
        print(f"  {edition} edition .xls vs {pdf_path} ({span}): {len(found)} figures found in print, "
              f"{len(missing)} not" + (": " + ", ".join(f"{k} {fy}" for k, fy in sorted(missing)[:12]) if missing else ""))
        if not years_seen:
            failures.append(f"{pdf_path}: could not find the table to compare the {edition} edition with")
    xls_kept = [(e, fy) for fy, e in sorted(chosen.items()) if e in {p[0] for p in PRINTED}]
    unconfirmed = sorted({fy for e, fy in xls_kept for key in editions[e][2] if (e, key, fy) not in confirmed})
    print(f"  fiscal years kept from .xls files: {len(xls_kept)}; with every row also found in print: "
          f"{len(xls_kept) - len(unconfirmed)}; not fully found in print: "
          f"{', '.join(map(str, unconfirmed)) or 'none'}")
    return unconfirmed


def chosen_edition(series, fy):
    return series[fy, "edition"]


def check_dependents(rows, headers, series, log, worst_gap, failures):
    print(f"\nCHECK 4  dependents file: principals + spouses + children (+ unallocated) = printed class total")
    worst_un = (0, None)
    for r in rows:
        rounded = r["fiscal_year"] >= ROUNDED_FROM
        parts = r["principals"] + r["spouses"] + r["children"] + (r["unallocated"] or 0)
        gap = r["total"] - parts
        if abs(gap) > (5 * (r.get("_lines", 0) + 1) if rounded else 0):
            failures.append(f"FY{r['fiscal_year']} {r['class']}: parts add to {parts:,}, total {r['total']:,}")
        if min(r["principals"], r["spouses"], r["children"]) < 0:
            failures.append(f"FY{r['fiscal_year']} {r['class']}: negative count")
        if r["unallocated"] and r["unallocated"] / r["total"] > worst_un[0]:
            worst_un = (r["unallocated"] / r["total"], r)
    worst_row = max((r for r in rows if r["fiscal_year"] >= ROUNDED_FROM), key=lambda r: abs(
        r["total"] - r["principals"] - r["spouses"] - r["children"] - (r["unallocated"] or 0)))
    print(f"  unrounded editions (to FY{ROUNDED_FROM - 1}): exact in every row, counting the unallocated column")
    print(f"  rounded editions (FY{ROUNDED_FROM} on): largest gap, total minus parts, "
          f"{worst_row['total'] - worst_row['principals'] - worst_row['spouses'] - worst_row['children']:+} "
          f"(FY{worst_row['fiscal_year']} {worst_row['class']}, {worst_row['_lines']} lines each rounded to 10); "
          f"largest in one column of one class {worst_gap[0]} ({worst_gap[1]})")
    un = [r for r in rows if r["unallocated"]]
    print(f"  unallocated (withheld cells that mix roles, and 'spouses or children' lines): {len(un)} rows, "
          f"{sum(r['unallocated'] for r in un):,} people in all; largest share "
          f"{100 * worst_un[0]:.1f}% (FY{worst_un[1]['fiscal_year']} {worst_un[1]['class']}, "
          f"{worst_un[1]['unallocated']:,} of {worst_un[1]['total']:,})")
    big = [f"FY{r['fiscal_year']} {r['class']} {r['unallocated']:,}" for r in un if r["unallocated"] > 20]
    print(f"  rows with more than 20 unallocated: {'; '.join(big) or 'none'}")
    print("  withheld cells settled by inference rather than exact subtraction (line~count in nearby years):")
    for line in log:
        print("  " + line)
    names = dict(zip(["EB-1", "EB-2", "EB-3", "EB-4", "EB-5", "F1", "F2", "F3", "F4"], EB + FAM))
    apart = []
    for fy, h in sorted(headers.items()):
        for cls, name in names.items():
            diff = h[cls][0] - series[fy, name]
            if abs(diff) > (5 if (fy >= ROUNDED_FROM) != (chosen_edition(series, fy) >= ROUNDED_FROM) else 0):
                apart.append(f"FY{fy} {cls} {diff:+,}")
    print(f"  Table 7 class totals minus the long series (a later edition's Table 6 for most years), "
          f"beyond rounding: {'; '.join(apart) or 'none'}")


def print_tables(series, chosen, rows):
    print("\nGREEN CARDS BY CLASS (thousands would hide the rounding, so persons)")
    heads = ["FY", "ed.", "All", "ImmRel", "Family", "Employ", "EB-1", "EB-2", "EB-3", "EB-4", "EB-5",
             "pre-92", "Divers", "Ref/Asy", "Other", "Emp %"]
    names = [ALL, IMMEDIATE, FAMILY, EMPLOYMENT, *EB, EB_PRE, DIVERSITY, HUMANITARIAN, OTHER]
    print(" ".join(f"{h:>9}" if i > 1 else f"{h:>4}" for i, h in enumerate(heads)))
    for fy in sorted(chosen):
        vals = [f"{series[fy, n]:>9,}" if (fy, n) in series else f"{'':>9}" for n in names]
        share = 100 * series[fy, EMPLOYMENT] / series[fy, ALL]
        print(f"{fy:>4} {chosen[fy]:>4} " + " ".join(vals) + f" {share:>8.1f}%")

    latest = sorted({r["fiscal_year"] for r in rows})[-5:]
    print(f"\nFAMILY MEMBERS PER PRINCIPAL, FY{latest[0]}-{latest[-1]} pooled "
          f"(spouses + children of the five years / principals of the five years)")
    print(f"  {'class':<40}{'principals':>11}{'spouses':>10}{'children':>10}{'unalloc.':>9}"
          f"{'per principal':>15}{'yearly range':>15}")
    for cls in DEPENDENT_ORDER:
        mine = [r for r in rows if r["class"] == cls and r["fiscal_year"] in latest]
        if len(mine) != len(latest):
            continue
        p, s, c = (sum(r[k] for r in mine) for k in ("principals", "spouses", "children"))
        yearly = [(r["spouses"] + r["children"]) / r["principals"] for r in mine if r["principals"]]
        print(f"  {cls:<40}{p:>11,}{s:>10,}{c:>10,}{sum(r['unallocated'] or 0 for r in mine):>9,}"
              f"{(s + c) / p:>15.2f}{min(yearly):>9.2f}-{max(yearly):.2f}")


def write_csv(path, rows, columns):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=columns, lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {path.relative_to(ROOT).as_posix()}: {len(rows)} rows")


def main():
    failures = []
    rows, editions, chosen = long_series()
    series = {(r["fiscal_year"], r["class"]): r["total"] for r in rows}
    series.update({(fy, "edition"): e for fy, e in chosen.items()})
    print("EDITIONS  each fiscal year is taken from the newest primary edition that prints it")
    for edition, local_path, member, _ in PRIMARY:
        years = [fy for fy, e in chosen.items() if e == edition]
        print(f"  FY{min(years)}-{max(years)}: {edition} edition, {source_name(local_path, member)}")
    check_against_site(series, editions[PRIMARY[0][0]][2].get("BORN_ABROAD", {}), failures)
    check_sums(series, chosen, failures)
    overlap_report(editions, chosen)

    dep_rows, headers, log, worst_gap, mapping = dependents()
    check_dependents(dep_rows, headers, series, log, worst_gap, failures)
    check_in_print(editions, chosen, failures)
    if "--lines" in sys.argv:
        print("\nLINES of Table 7 counted under each heading, all editions together")
        for (cls, sub, role), wordings in sorted(mapping.items(), key=lambda kv: (DEPENDENT_ORDER.index(kv[0][0]),
                                                                                str(kv[0][1]), kv[0][2])):
            print(f"  {cls}{' / ' + sub if sub else ''} - {role}:")
            for w in sorted(wordings):
                print(f"      {w}")
    print_tables(series, chosen, dep_rows)

    if failures:
        print(f"\nFAILED: {len(failures)} problem(s); nothing written")
        for f in failures[:40]:
            print("  " + f)
        return 1
    print("\nall checks passed")
    write_csv(OUT / "green_cards_by_class_long.csv", rows, ["fiscal_year", "class", "total", "edition", "source_file"])
    write_csv(OUT / "green_card_dependents.csv", dep_rows,
              ["fiscal_year", "class", "principals", "spouses", "children", "total", "source_file",
               "unallocated", "inferred"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
