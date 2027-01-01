"""Read USCIS's backlog reports, already held in data/raw/uscis, into tidy CSVs.

One-time tool (rerun when new quarters are added to the archive). It reads the
files exactly as USCIS published them and writes three tables to data/history:

uscis_petitions_awaiting_visa.csv
    Approved petitions whose beneficiary cannot yet get a green card because no
    visa number is available: Form I-140/I-360/I-526 (employment) and Form
    I-130 (family), by country and preference category, one snapshot per
    report. USCIS counts principal beneficiaries only; family members who will
    immigrate with them are not in these figures.

uscis_i140_by_year.csv
    Form I-140 petitions by the fiscal year received and their current status,
    by preference and country, from the newest "Receipts and Current Status by
    Preference and Country" workbook.

uscis_eb_adjustment_inventory.csv
    Pending employment-based green-card applications (Form I-485) by country,
    category, whether a visa is available, and the year of the priority date,
    one snapshot per monthly report. USCIS withholds small cells ("D"); those
    are counted in withheld_cells and left out of the sum.

uscis_i130_by_quarter.csv
    Form I-130 family petitions received, approved and denied in each quarter
    and pending at its end, for immediate relatives of citizens and for all
    other relatives (the capped family categories together; USCIS does not
    split pending petitions by category or country), from the quarterly
    "Petition for Alien Relative" workbooks, national totals only.

Run:  python tools/extract_uscis_backlog.py
"""
from __future__ import annotations

import calendar
import csv
import re
import sys
from collections import defaultdict
from pathlib import Path

import openpyxl
import pdfplumber

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "uscis"
OUT = ROOT / "data" / "history"

MONTHS = {m.lower(): i for i, m in enumerate(calendar.month_name) if m}
NUM = r"(?:\d[\d,]*|-|–|—|�|D)"
ROW = re.compile(rf"^\s*([A-Za-z][A-Za-z .,'()/-]*?)\s+({NUM}(?:\s+{NUM})*)\s*$")

EB_COLS = {
    7: ["EB1", "EB2", "EB3", "EW", "EB4", "EB5", "TOTAL"],
    8: ["EB1", "EB2", "EB3", "EW", "EB4", "EB4", "EB5", "TOTAL"],
    9: ["EB1", "EB2", "EB3", "EW", "EB4", "EB4", "EB5", "EB5", "TOTAL"],
}
FAM_COLS = {6: ["F1", "F2A", "F2B", "F3", "F4", "TOTAL"]}
QUARTER_END = {1: (12, 31, -1), 2: (3, 31, 0), 3: (6, 30, 0), 4: (9, 30, 0)}
CELL = re.compile(r"^(?:\d[\d,]*|-|–|—|�|D|H)$")


def number(text: str) -> int:
    text = str(text).strip().replace(",", "")
    return int(text) if text.isdigit() else 0


def value(text: str):
    """A printed cell: an integer, or None where USCIS withheld it (D or H)."""
    return None if str(text).strip() in ("D", "H") else number(text)


def as_of(text: str) -> str | None:
    """'As of June 2026' -> 2026-06-30; 'As of November 12, 2019' -> 2019-11-12."""
    m = re.search(r"As of\s+([A-Za-z]+)\.?\s+(?:(\d{1,2}),?\s+)?(\d{4})", text)
    if not m or m.group(1).lower() not in MONTHS:
        return None
    month, year = MONTHS[m.group(1).lower()], int(m.group(3))
    day = int(m.group(2)) if m.group(2) else calendar.monthrange(year, month)[1]
    return f"{year}-{month:02d}-{day:02d}"


def grid_tables(path: Path):
    """Spreadsheet and CSV tables: (date, [(label, cells aligned to the TOTAL row)])."""
    if path.suffix.lower() == ".xlsx":
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        sheets = [[["" if c is None else str(c).replace("\n", " ").strip() for c in row]
                   for row in ws.iter_rows(values_only=True)] for ws in wb.worksheets]
    else:
        with open(path, encoding="utf-8-sig", errors="replace", newline="") as fh:
            sheets = [[[c.replace("\n", " ").strip() for c in row] for row in csv.reader(fh)]]
    for rows in sheets:
        date, idx, out = None, None, []
        for row in rows:
            filled = [i for i, c in enumerate(row) if c]
            if not filled:
                continue
            label = row[filled[0]]
            date = date or as_of(label)
            if label.startswith("Table Key"):
                break
            if label.upper() == "TOTAL":
                idx = filled[1:]
                label = "TOTAL"
            if idx is None:
                continue
            cells = [row[i] if i < len(row) else "" for i in idx]
            if all(CELL.match(c) or not c for c in cells) and any(cells):
                out.append((label, cells))
        yield date, out


def pdf_tables(path: Path, tolerance: float):
    """PDF tables, with each number placed in a column by where it sits on the page."""
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            words = page.extract_words(x_tolerance=tolerance, y_tolerance=3)
            lines = defaultdict(list)
            for w in words:
                lines[round(w["top"] / 4)].append(w)
            date, edges, out = None, None, []
            for key in sorted(lines):
                ws = sorted(lines[key], key=lambda w: w["x0"])
                text = " ".join(w["text"] for w in ws)
                date = date or as_of(text)
                if text.startswith("Table Key"):
                    break
                # numbers start after the last word that is not a number ("WORLD - REST OF 2,699 ...")
                first = max((i for i, w in enumerate(ws) if not CELL.match(w["text"])), default=-1) + 1
                if first == 0 or first == len(ws):
                    continue
                label = " ".join(w["text"] for w in ws[:first])
                if label.upper().replace(" ", "") == "WORLD-RESTOF":
                    label = "Rest of the World"
                if label.upper() == "TOTAL":
                    edges, label = [w["x1"] for w in ws[first:]], "TOTAL"
                if edges is None:
                    continue
                cells = [""] * len(edges)
                for w in ws[first:]:
                    i = min(range(len(edges)), key=lambda j: abs(edges[j] - w["x1"]))
                    cells[i] = (cells[i] + w["text"]) if cells[i] else w["text"]
                out.append((label, cells))
            yield date, out


def check(table: dict) -> list[str]:
    """Country rows must add up to the TOTAL row; a withheld cell allows a shortfall."""
    out = []
    for cat, total in table["TOTAL"].items():
        cells = [v[cat] for k, v in table.items() if k != "TOTAL"]
        parts, withheld = sum(c for c in cells if c is not None), any(c is None for c in cells)
        if parts != total and not (withheld and parts < total):
            out.append(f"{cat}: rows sum to {parts:,}, total {total:,}")
    return out


def build(raw_rows, cols):
    """Rows of printed cells -> {country: {category: value}}; None if the layout is unknown."""
    table, names = {}, None
    for label, cells in raw_rows:
        if label == "TOTAL":
            names = cols.get(len(cells))
            if names is None:
                return None
        if names is None or len(cells) != len(names):
            continue
        cell = {}
        for name, text in zip(names, cells):
            v = value(text)
            cell[name] = None if (v is None or cell.get(name, 0) is None) else cell.get(name, 0) + v
        table[label.title() if label.isupper() and label != "TOTAL" else label] = cell
    return table if "TOTAL" in table and len(table) > 1 else None


def file_quarter(name: str) -> str | None:
    """Quarter end implied by a single-quarter file name such as ..._fy2026_q2_v1.xlsx."""
    m = re.search(r"fy(\d{4})_q(\d)(?!_q)", name.lower())
    if not m:
        return None
    month, day, shift = QUARTER_END[int(m.group(2))]
    return f"{int(m.group(1)) + shift}-{month:02d}-{day:02d}"


def awaiting(kind: str, pattern: re.Pattern, cols: dict) -> tuple[list[dict], list[str]]:
    rank = {".xlsx": 0, ".csv": 1, ".pdf": 2}
    files = sorted((p for p in RAW.rglob("*") if p.is_file() and pattern.search(p.name)),
                   key=lambda p: (rank.get(p.suffix.lower(), 9), p.name))
    seen: dict[str, dict] = {}
    rows, problems, notes = [], [], []
    for path in files:
        if path.suffix.lower() == ".pdf":
            best = None
            for tolerance in (3, 1.5, 5, 7, 1):
                found = [(d, build(r, cols)) for d, r in pdf_tables(path, tolerance)]
                found = [(d, t) for d, t in found if t]
                bad = sum(len(check(t)) for _, t in found) if found else 99
                if best is None or bad < best[0]:
                    best = (bad, found)
                if bad == 0:
                    break
            found = best[1]
        else:
            found = [(d, build(r, cols)) for d, r in grid_tables(path)]
            found = [(d, t) for d, t in found if t]
        if not found:
            twin = any(q.suffix.lower() in (".csv", ".xlsx") for q in RAW.rglob(path.stem + ".*"))
            (notes if twin else problems).append(
                f"{path.name}: no table read" + (" (its CSV twin was read instead)" if twin else ""))
        for date, table in found:
            note = ""
            implied = file_quarter(path.name) if path.suffix.lower() == ".xlsx" else None
            if implied and date != implied:
                note = f"file prints 'as of' {date}; dated {implied} from the file's quarter"
                notes.append(f"{path.name}: {note}")
                date = implied
            if date is None:
                problems.append(f"{path.name}: table without an 'As of' date")
                continue
            if date in seen:
                if seen[date]["table"] != table:
                    notes.append(f"{path.name} {date}: differs from {seen[date]['file']} (kept that one)")
                continue
            problems += [f"{path.name} {date} {p}" for p in check(table)]
            seen[date] = {"table": table, "file": path.name}
            for country, cell in table.items():
                for cat, v in cell.items():
                    rows.append({"as_of": date, "kind": kind,
                                 "country": "All countries" if country == "TOTAL" else country,
                                 "category": cat, "petitions": "" if v is None else v,
                                 "withheld": int(v is None), "note": note,
                                 "source_file": path.relative_to(RAW).as_posix()})
    rows.sort(key=lambda r: (r["as_of"], r["country"], r["category"]))
    for n in notes:
        print("NOTE", n)
    return rows, problems


def newest(pattern: str) -> Path:
    def key(p: Path):
        m = re.search(r"fy(\d{4})_q(\d)", p.name.lower())
        return (int(m.group(1)), int(m.group(2))) if m else (0, 0)
    return max((p for p in RAW.rglob(pattern)), key=key)


def i140_by_year() -> list[dict]:
    path = newest("i140_rec_by_class_country_fy*_q*.xlsx")
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    rows = []
    for ws in wb.worksheets:
        country = re.sub(r"\s+(FY)?\d{2,4}$", "", ws.title).strip()
        years, pref = None, "All"
        for row in ws.iter_rows(values_only=True):
            label = str(row[0] or "").strip()
            if label.startswith("Table Key"):
                break
            if label.startswith("Petitions by"):
                years = [int(c) for c in row[1:] if str(c).isdigit()]
                continue
            if years is None or not label:
                continue
            m = re.match(r"(First|Second|Third) Preference", label)
            if m:
                pref = {"First": "EB1", "Second": "EB2", "Third": "EB3"}[m.group(1)]
                continue
            if label.startswith("Other and Unknown"):
                pref, label = "Other", "Total Petitions"
            measure = {"TOTAL": "Received", "Total Petitions": "Received", "Approved": "Approved",
                       "Denied": "Denied"}.get(label) or ("Pending" if label.startswith("Pending") else None)
            if measure is None:
                continue
            for year, value in zip(years, row[1:]):
                rows.append({"fiscal_year": year, "country": country, "preference": pref,
                             "measure": measure, "petitions": number(str(value)),
                             "source_file": path.relative_to(RAW).as_posix()})
    return rows


INV_CAT = [("Other Worker", "EW"), ("Religious", "EB4"), ("(EB1)", "EB1"), ("(EB2)", "EB2"),
           ("(EB3)", "EB3"), ("(EB4)", "EB4"), ("(EB5)", "EB5")]


def inventory() -> tuple[list[dict], list[str]]:
    rows, problems = [], []
    for path in sorted(RAW.rglob("eb_inventory_*.xlsx")):
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        date, agg = None, defaultdict(lambda: [0, 0])
        for ws in wb.worksheets:
            header = None
            for row in ws.iter_rows(values_only=True):
                first = str(row[0] or "").strip()
                date = date or as_of(first)
                if first.startswith("Country Of Chargeability"):
                    header = [re.sub(r"Priority Date Year\s*-\s*", "", str(c or "")).strip() for c in row]
                    continue
                if first.startswith("Table Key"):
                    break
                if header is None or not first or row[3] is None:
                    continue
                cat = next((code for key, code in INV_CAT if key in str(row[1])), None)
                if cat is None:
                    problems.append(f"{path.name}: unknown category {row[1]!r}")
                    continue
                for name, value in zip(header[4:], row[4:]):
                    if value is None or not name:
                        continue
                    cell = agg[(first, cat, str(row[2]).strip(), name.replace("Prior Years", "Earlier"))]
                    if str(value).strip() == "D":
                        cell[1] += 1
                    else:
                        cell[0] += number(str(value))
        if date is None or not agg:
            problems.append(f"{path.name}: no table read")
            continue
        for (country, cat, status, year), (count, withheld) in sorted(agg.items()):
            rows.append({"as_of": date, "country": country, "category": cat, "visa_status": status,
                         "priority_year": year, "applications": count, "withheld_cells": withheld,
                         "source_file": path.relative_to(RAW).as_posix()})
    return rows, problems


def i130_by_quarter() -> tuple[list[dict], list[str]]:
    """National totals from each quarterly I-130 workbook: three groups of four numbers on the Grand Total line."""
    rows, problems = [], []
    groups = ["Immediate relatives of citizens", "All other relatives", "All petitions"]
    for path in sorted(RAW.rglob("*.xlsx")):
        if not re.match(r"i130_performance_?data_fy\d{4}_q", path.name, re.I):
            continue
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        period = total = None
        for row in wb.worksheets[0].iter_rows(values_only=True):
            cells = [str(c).strip() for c in row if c is not None and str(c).strip()]
            if not cells:
                continue
            m = re.search(r"([A-Z][a-z]+) (\d{1,2}), (\d{4})\s*$", cells[0]) if len(cells) == 1 and " - " in cells[0] else None
            if m and period is None and m.group(1).lower() in MONTHS:
                period = (cells[0], f"{int(m.group(3))}-{MONTHS[m.group(1).lower()]:02d}-{int(m.group(2)):02d}")
            if cells[0].lower() == "grand total":
                total = [number(c) for c in cells[1:]]
                break
        name = path.relative_to(RAW).as_posix()
        if period is None or total is None or len(total) != 12:
            problems.append(f"{name}: no reporting period or no Grand Total line of twelve numbers")
            continue
        for i, measure in enumerate(("received", "approved", "denied", "pending")):
            if total[i] + total[4 + i] != total[8 + i]:
                problems.append(f"{name}: {measure} {total[i]:,} + {total[4 + i]:,} is not the printed total {total[8 + i]:,}")
        for g, group in enumerate(groups):
            rows.append({"quarter_end": period[1], "period": period[0], "relatives": group,
                         "received": total[4 * g], "approved": total[4 * g + 1], "denied": total[4 * g + 2],
                         "pending_at_end": total[4 * g + 3], "source_file": name})
    rows.sort(key=lambda r: (r["quarter_end"], groups.index(r["relatives"])))
    if len({(r["quarter_end"], r["relatives"]) for r in rows}) != len(rows):
        problems.append("I-130 workbooks: two files for the same quarter")
    return rows, problems


def write(name: str, rows: list[dict]) -> None:
    with open(OUT / name, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"wrote data/history/{name}: {len(rows):,} rows")


def main() -> int:
    eb, p1 = awaiting("employment", re.compile(r"eb_i140_i360_i526", re.I), EB_COLS)
    fam, p2 = awaiting("family", re.compile(r"i130_awaiting", re.I), FAM_COLS)
    inv, p3 = inventory()
    fam_all, p4 = i130_by_quarter()
    write("uscis_petitions_awaiting_visa.csv", eb + fam)
    write("uscis_i140_by_year.csv", i140_by_year())
    write("uscis_eb_adjustment_inventory.csv", inv)
    write("uscis_i130_by_quarter.csv", fam_all)
    for kind, rows in (("employment", eb), ("family", fam)):
        totals = {r["as_of"]: r["petitions"] for r in rows
                  if r["country"] == "All countries" and r["category"] == "TOTAL"}
        print(f"\n{kind}: approved petitions awaiting a visa, all countries")
        for date, value in sorted(totals.items()):
            print(f"  {date}  {value:>10,}")
    snaps = defaultdict(int)
    for r in inv:
        snaps[r["as_of"]] += r["applications"]
    print(f"\npending employment-based adjustment applications: {len(snaps)} monthly snapshots, "
          f"{min(snaps)} ({snaps[min(snaps)]:,}) to {max(snaps)} ({snaps[max(snaps)]:,})")
    print("\nfamily petitions (I-130) pending for relatives other than immediate relatives")
    for r in fam_all:
        if r["relatives"] == "All other relatives":
            print(f"  {r['quarter_end']}  {r['pending_at_end']:>10,}")
    problems = p1 + p2 + p3 + p4
    for p in problems:
        print("PROBLEM", p)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
