"""Monthly history of DOL's processing-times page, read from saved snapshots.

The Labor Department's Office of Foreign Labor Certification prints, on one web
page that it overwrites, where its queues stand: the filing month of the PERM
applications its analysts are reviewing, the average days a PERM decision
took, and the receipt month of the prevailing wage requests it is working on.
Since May 2020 the page is https://flag.dol.gov/processingtimes; from April
2009 the same PERM table sat on the front page of http://icert.doleta.gov/.
DOL keeps no history of it, so the only record of earlier months is the
Internet Archive's Wayback Machine.

This tool reads the snapshots saved under

    data/raw/dol_processing_times_wayback/

as listed in the newest data/catalog/dol_processing_times_wayback_manifest_*.csv
(one capture per calendar month, the last full capture of the month where it
could be read, plus the live page as fetched on the day of the manifest). It
never uses the network; tools/download_dol_processing_times.py is the tool
that fetches, and data/catalog/dol_processing_times_wayback_captures_*.csv
lists every capture chosen and whether it has been saved yet.
The snapshots are the bytes the Archive holds (its "id_" form, with no banner
added), and the manifest gives the address, size and SHA-256 of each one; a
file whose size or hash differs from the manifest stops the run. When a month
has more than one saved snapshot the last one with a table is the row.

It writes two files to data/history/:

  dol_processing_times_monthly.csv
      one row per capture month: the dates and months the page printed for
      PERM (analyst review, audit review, reconsideration), the average days,
      and for PERM prevailing wage requests the month being worked on.
  dol_processing_times_pwd_by_receipt_month.csv
      the page's table of PERM prevailing wage requests by the month DOL
      received them, one row per reading and receipt month (December 2021 on).

Reading the rows:

  * A month is written YYYY-MM and a date YYYY-MM-DD. A blank cell means the
    page did not print that figure in that capture, never zero.
  * The page is captured once a month but DOL does not update it on a fixed
    day, so two capture months can carry the same "as of" date, and a reading
    DOL posted and replaced between two captures is not here.
  * "Remaining requests" are prevailing wage requests still waiting, not PERM
    applications. The page has never printed how many PERM applications are
    pending; that count is in data/history/perm_pending_reported.csv.
  * From its reading dated 2026-10-31 the page prints no analyst-review filing
    month, only the average days over the last 30, 90 and 180 days.

To add a month: run tools/download_dol_processing_times.py (--live for today's
page, --archive for listed captures not yet saved), which writes a new dated
manifest, and run this tool again.

Usage:  python -I tools/extract_dol_processing_times.py
"""
import csv
import datetime as dt
import hashlib
import pathlib
import re
import sys
from html.parser import HTMLParser

ROOT = pathlib.Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "dol_processing_times_wayback"
CATALOG = ROOT / "data" / "catalog"
OUT = ROOT / "data" / "history"
MANIFEST_GLOB = "dol_processing_times_wayback_manifest_*.csv"
OUT_MONTHLY = "dol_processing_times_monthly.csv"
OUT_PWD = "dol_processing_times_pwd_by_receipt_month.csv"

MONTHLY_COLUMNS = [
    "capture_month", "captured_utc", "page",
    "perm_as_of", "perm_analyst_review_month", "perm_audit_review_month",
    "perm_reconsideration_month", "perm_govt_error_queue", "perm_queue_labels",
    "perm_avg_days_as_of", "perm_avg_days_month",
    "perm_avg_days_analyst_review", "perm_avg_days_audit_review",
    "perm_avg_days_analyst_last_30", "perm_avg_days_analyst_last_90",
    "perm_avg_days_analyst_last_180",
    "pwd_as_of", "pwd_perm_month", "pwd_perm_oews_month", "pwd_perm_non_oews_month",
    "pwd_perm_redetermination_month", "pwd_perm_center_director_review_month",
    "pwd_perm_avg_days_month", "pwd_perm_avg_days_oews", "pwd_perm_avg_days_non_oews",
    "pwd_perm_remaining_requests", "pwd_perm_receipt_months_listed",
    "source_url", "raw_file", "note",
]
PWD_COLUMNS = [
    "capture_month", "pwd_as_of", "receipt_month", "requests_received",
    "determinations_issued", "average_days", "remaining_requests", "source_url",
]

# ---------------------------------------------------------------- reading HTML

BLOCK = {"p", "div", "h1", "h2", "h3", "h4", "h5", "h6", "li", "ul", "ol", "section",
         "hr", "center", "blockquote", "form", "dl", "dt", "dd"}


class Table:
    def __init__(self, parent):
        self.rows, self.row, self.cell = [], None, None
        self.parent, self.in_caption, self.caption_buf = parent, False, []

    def ancestors(self):
        t = self.parent
        while t is not None:
            yield t
            t = t.parent


class Page(HTMLParser):
    """The page as a list, in document order, of text blocks and tables.

    items: ["text", str, owner] or ["table", Table]. A text block's owner is
    the table whose caption or cell it sits in (None for text outside any
    table); tables nested in a caption or a cell are items of their own."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.items, self.buf, self.skip, self.stack = [], [], 0, []

    @staticmethod
    def clean(parts):
        return " ".join("".join(parts).split())

    def flush_free(self):
        text = self.clean(self.buf)
        self.buf = []
        if text:
            self.items.append(["text", text, None])

    def flush_caption(self, t):
        text = self.clean(t.caption_buf)
        t.caption_buf = []
        if text:
            self.items.append(["text", text, t])

    def flush_here(self):
        """End the text block being collected, wherever it is going."""
        if self.stack:
            t = self.stack[-1]
            if t.cell is not None:
                return
            if t.in_caption:
                self.flush_caption(t)
                return
        self.flush_free()

    def close_cell(self, t):
        if t.cell is not None:
            text = self.clean(t.cell)
            text = re.sub(r"^(; )+|( ;)+$", "", re.sub(r"(; )+", "; ", text)).strip()
            t.row.append(text)
            t.cell = None

    def add(self, s):
        if self.stack:
            t = self.stack[-1]
            if t.cell is not None:
                t.cell.append(s)
                return
            if t.in_caption:
                t.caption_buf.append(s)
                return
        self.buf.append(s)

    def in_cell(self):
        return bool(self.stack) and self.stack[-1].cell is not None

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript"):
            self.skip += 1
        elif tag == "table":
            outer = self.stack[-1] if self.stack else None
            self.flush_free()
            if outer is not None and outer.cell is not None:
                # text of a layout cell that precedes a nested table: keep it as
                # a block of its own so it can be read as that table's heading
                text = self.clean(outer.cell)
                outer.cell = []
                if text:
                    self.items.append(["text", text, outer])
            elif outer is not None and outer.in_caption:
                self.flush_caption(outer)
            t = Table(outer)
            self.stack.append(t)
            self.items.append(["table", t])
        elif not self.stack:
            if tag == "br":
                self.buf.append(" ")
            elif tag in BLOCK:
                self.flush_free()
        else:
            t = self.stack[-1]
            if tag == "caption" and t.cell is None:
                self.flush_free()
                t.in_caption = True
            elif tag == "tr":
                self.close_cell(t)
                t.row = []
                t.rows.append(t.row)
            elif tag in ("td", "th"):
                self.close_cell(t)
                if t.row is None:
                    t.row = []
                    t.rows.append(t.row)
                t.cell = []
            elif tag == "br":
                self.add(" ; " if t.cell is not None else " ")
            elif tag in BLOCK:
                if t.cell is not None:
                    self.add(" ; ")
                else:
                    self.flush_here()

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript"):
            self.skip = max(0, self.skip - 1)
        elif not self.stack:
            if tag in BLOCK:
                self.flush_free()
        else:
            t = self.stack[-1]
            if tag == "table":
                self.close_cell(t)
                self.flush_caption(t)
                self.stack.pop()
            elif tag == "caption":
                self.flush_caption(t)
                t.in_caption = False
            elif tag in ("td", "th"):
                self.close_cell(t)
            elif tag == "tr":
                self.close_cell(t)
                t.row = None
            elif tag in BLOCK:
                if t.cell is not None:
                    self.add(" ; ")
                else:
                    self.flush_here()

    def handle_data(self, data):
        if not self.skip:
            self.add(data)


def read_page(raw):
    p = Page()
    p.feed(raw.decode("utf-8", "replace"))
    p.close()
    p.flush_free()
    return p.items


def headings(items, index):
    """(own caption, text before) of the table at items[index].

    The caption is every text block the table owns. "Before" is the text
    between the previous table and this one, leaving out another table's
    caption unless that table contains this one."""
    table = items[index][1]
    above = set(map(id, table.ancestors()))
    caption = " ".join(it[1] for it in items if it[0] == "text" and it[2] is table)
    before = []
    for it in reversed(items[:index]):
        if it[0] == "table":
            if id(it[1]) in above:
                continue            # the table that holds this one: keep looking up
            break
        if it[2] is None or id(it[2]) in above:
            before.append(it[1])
    return caption, " ".join(reversed(before))


# ------------------------------------------------------------- reading values

MONTH_NUM = {m: i for i, m in enumerate(
    "jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}
MONTH_RE = re.compile(
    r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?[\s,\-–]*"
    r"(?:(\d{1,2})(?:st|nd|rd|th)?[\s,]+)?((?:19|20)\d{2})?", re.I)
AS_OF_RE = re.compile(
    r"as\s+of\s*(?:close\s+of\s+business\s*)?"
    r"(?:(\d{1,2})\s*/\s*(\d{1,2})\s*/\s*(\d{2,4})"
    r"|([A-Za-z]{3,9})\.?\s+(\d{1,2}),?\s+((?:19|20)\d{2}))", re.I)


def month_in(text):
    """(YYYY-MM or "", month number or None, day or None) for the first month
    named in text: "June 2021", "April- 2015", "January 11 2013", "February"."""
    m = MONTH_RE.search(text or "")
    if not m:
        return "", None, None
    num = MONTH_NUM[m.group(1).lower()]
    day = int(m.group(2)) if m.group(2) and m.group(3) else None
    return (f"{int(m.group(3)):04d}-{num:02d}" if m.group(3) else ""), num, day


def as_of_in(text):
    """Last "as of M/D/YYYY" or "as of June 4, 2013" in text as a date, or None."""
    found = None
    for m in AS_OF_RE.finditer(text or ""):
        if m.group(1):
            mo, day, year = int(m.group(1)), int(m.group(2)), int(m.group(3))
            if year < 100:
                year += 2000
        else:
            mo = MONTH_NUM.get(m.group(4)[:3].lower())
            day, year = int(m.group(5)), int(m.group(6))
            if mo is None:
                continue
        try:
            found = dt.date(year, mo, day)
        except ValueError:
            continue
    return found


def year_before(num, as_of):
    """The year of a month printed without one: the latest such month not after `as_of`."""
    return as_of.year if num <= as_of.month else as_of.year - 1


def number_in(text):
    """An int for "13,431"; None for a dash, a blank or anything else."""
    s = (text or "").strip()
    if re.fullmatch(r"\d{1,3}(,\d{3})*|\d+", s):
        return int(s.replace(",", ""))
    return None


def is_blank_mark(text):
    return (text or "").strip().lower() in ("", "-", "--", "–", "—", ";", "n/a", "na")


def find_header(rows, first, other):
    """Index of the first of the top four rows whose first cell matches `first`
    and which has another cell matching `other`; None if there is none."""
    for i, r in enumerate(rows[:4]):
        if r and re.search(first, r[0], re.I) and any(re.search(other, c, re.I) for c in r[1:]):
            return i
    return None


def perm_cell(text):
    """The part of a cell such as "H-1B: August 2026 ; PERM: July 2026" that is
    about PERM; the whole cell when it names no program (one date for all)."""
    m = re.search(r"PERM(?:\s*/\s*H-1B)?\s*[:\-]?\s*([^;]*)", text or "", re.I)
    if m:
        return m.group(1).strip()
    return "" if re.search(r"H-1B|H-2B|CW-1", text or "", re.I) else (text or "").strip()


# -------------------------------------------------------------- one snapshot

def parse_snapshot(raw, notes):
    """Everything the page prints about PERM and PERM wage requests."""
    items = read_page(raw)
    out = {c: "" for c in MONTHLY_COLUMNS}
    by_month = []                       # rows for the by-receipt-month file
    seen = set()
    for index, it in enumerate(items):
        if it[0] != "table":
            continue
        rows = [r for r in it[1].rows if any(c.strip() for c in r)]
        if not rows:
            continue
        caption, before = headings(items, index)

        # PERM queue: Processing Queue | Priority Date(s)
        h = find_header(rows, r"^processing queue", r"priority")
        if h is not None and "perm_queue" not in seen:
            seen.add("perm_queue")
            when = as_of_in(caption) or as_of_in(before)
            out["perm_as_of"] = when.isoformat() if when else ""
            labels = []
            for r in rows[h + 1:]:
                label, rest = r[0].strip(), " ".join(r[1:]).strip()
                if not label or re.fullmatch(r"month", label, re.I):
                    continue
                labels.append(label)
                month, _, day = month_in(rest)
                if day:
                    notes.append(f'{label}: printed with a day, "{rest}"')
                low = label.lower()
                if "gov" in low:
                    out["perm_govt_error_queue"] = month or rest
                elif "analyst" in low or "final review" in low:
                    out["perm_analyst_review_month"] = month
                elif "audit" in low:
                    out["perm_audit_review_month"] = month
                elif "reconsideration" in low or "appeal" in low:
                    out["perm_reconsideration_month"] = month
                else:
                    notes.append(f'other PERM queue row "{label}": {rest}')
                    continue
                if not month and "gov" not in low:
                    notes.append(f'{label}: printed "{rest}"')
            out["perm_queue_labels"] = "; ".join(labels)
            continue

        # PERM average days: Determinations | Month or Reporting Period | Calendar Days
        h = find_header(rows, r"^determinations", r"calendar days")
        if h is not None and "perm_avg" not in seen:
            seen.add("perm_avg")
            when = as_of_in(caption)
            out["perm_avg_days_as_of"] = when.isoformat() if when else ""
            body = rows[h + 1:]
            named = {r[0].strip() for r in body if r[0].strip()}
            if any(re.search(r"period", c, re.I) for c in rows[h]):
                if not (len(named) == 1 and "analyst" in next(iter(named)).lower()):
                    notes.append("average-days table by reporting period has rows other than analyst review: "
                                 + "; ".join(sorted(named)))
                for r in body:
                    m = re.search(r"last\s+(\d+)\s+days", " ".join(r[1:-1]), re.I)
                    if m and m.group(1) in ("30", "90", "180"):
                        v = number_in(r[-1])
                        out[f"perm_avg_days_analyst_last_{m.group(1)}"] = "" if v is None else v
                        if v is None and not is_blank_mark(r[-1]):
                            notes.append(f'average days, last {m.group(1)} days: printed "{r[-1]}"')
            else:
                months = set()
                for r in body:
                    low = r[0].lower()
                    key = ("perm_avg_days_analyst_review" if "analyst" in low else
                           "perm_avg_days_audit_review" if "audit" in low else None)
                    if key is None:
                        notes.append("other average-days row: " + " | ".join(r))
                        continue
                    v = number_in(r[-1])
                    out[key] = "" if v is None else v
                    if v is None and not is_blank_mark(r[-1]):
                        notes.append(f'{r[0]} average days: printed "{r[-1]}"')
                    month = month_in(" ".join(r[1:-1]))[0]
                    if month:
                        months.add(month)
                if len(months) == 1:
                    out["perm_avg_days_month"] = months.pop()
                elif months:
                    out["perm_avg_days_month"] = max(months)
                    notes.append("average-days rows name different months: " + ", ".join(sorted(months)))
            continue

        # wage queue: Processing Queue | Request Date, or | OEWS Receipt Date | Non-OEWS Receipt Date
        h = find_header(rows, r"^processing queue", r"(request|receipt) date")
        if h is not None and "pwd_queue" not in seen:
            seen.add("pwd_queue")
            when = as_of_in(caption) or as_of_in(before)
            out["pwd_as_of"] = when.isoformat() if when else ""
            two = sum(1 for c in rows[h] if re.search(r"receipt date", c, re.I)) >= 2
            for r in rows[h + 1:]:
                label, rest = r[0].strip().lower(), [c.strip() for c in r[1:]]
                if label == "perm":
                    if two and len(rest) >= 2:
                        out["pwd_perm_oews_month"] = month_in(rest[0])[0]
                        out["pwd_perm_non_oews_month"] = month_in(rest[1])[0]
                        for name, cell, key in (("OEWS", rest[0], "pwd_perm_oews_month"),
                                                ("non-OEWS", rest[1], "pwd_perm_non_oews_month")):
                            if not out[key] and not is_blank_mark(cell):
                                notes.append(f'PERM wage requests, {name}: printed "{cell}"')
                    else:
                        month, num, _ = month_in(" ".join(rest))
                        if not month and num and when:
                            month = f"{year_before(num, when):04d}-{num:02d}"
                            notes.append(f'PERM wage requests: "{rest[0]}" printed without a year, read as {month}')
                        out["pwd_perm_month"] = month
                        if not month and rest and not is_blank_mark(rest[0]):
                            notes.append(f'PERM wage requests: printed "{rest[0]}"')
                elif label.startswith("redetermination") or label.startswith("center director"):
                    key = ("pwd_perm_redetermination_month" if label.startswith("redetermination")
                           else "pwd_perm_center_director_review_month")
                    cell = perm_cell(" ; ".join(rest))
                    month, num, _ = month_in(cell)
                    if not month and num and when:
                        month = f"{year_before(num, when):04d}-{num:02d}"
                    out[key] = month
                    if not month and cell and not is_blank_mark(cell):
                        notes.append(f'{r[0].strip()}, PERM: printed "{cell}"')
            continue

        # wage average days (2020-21): Program | Month | OES (Calendar Days) | Non-OES (Calendar Days)
        h = find_header(rows, r"^program", r"calendar days")
        if h is not None and "pwd_avg" not in seen:
            for r in rows[h + 1:]:
                if r[0].strip().lower() == "perm" and len(r) >= 4:
                    seen.add("pwd_avg")
                    out["pwd_perm_avg_days_month"] = month_in(r[1])[0]
                    for key, cell in (("pwd_perm_avg_days_oews", r[2]), ("pwd_perm_avg_days_non_oews", r[3])):
                        v = number_in(cell)
                        out[key] = "" if v is None else v
                        if v is None and not is_blank_mark(cell):
                            notes.append(f'wage determinations average days: printed "{cell}"')
            continue

        # PERM wage requests by receipt month: a "PERM" row, then Receipt Month | ...
        name_at = next((i for i, r in enumerate(rows[:3])
                        if [c.strip() for c in r if c.strip()] == ["PERM"]), None)
        if name_at is None or "pwd_months" in seen:
            continue
        head_at = next((i for i in range(name_at + 1, min(name_at + 3, len(rows)))
                        if re.search(r"^receipt month", rows[i][0], re.I)), None)
        if head_at is None:
            continue
        seen.add("pwd_months")
        head = [c.lower() for c in rows[head_at]]
        col = {}
        for i, c in enumerate(head):
            if "requests received" in c:
                col["requests_received"] = i
            elif "determinations" in c:
                col["determinations_issued"] = i
            elif "average" in c:
                col["average_days"] = i
            elif "remaining" in c:
                col["remaining_requests"] = i
        # The months run in order, one row a month. Where a row breaks the run
        # only in its year (DOL has typed "January 2022" after December 2022),
        # or has no year at all, the year is read from the run and a note says so.
        # A row printed a second time, month, year and figures all the same, is
        # a slip of the page (the capture of January 2024 repeats its first two
        # rows at the foot of the table); the repeat is left out and noted.
        body, printed_rows = [], set()
        for r in rows[head_at + 1:]:
            month, num, _ = month_in(r[0])
            if num is None:
                if r[0].strip():
                    notes.append(f'wage requests by receipt month: row "{r[0]}" not read')
                continue
            as_printed = tuple(c.strip() for c in r)
            if month and as_printed in printed_rows:
                notes.append(f'wage requests by receipt month: row "{r[0].strip()}" is printed twice with the same figures; the repeat is left out')
                continue
            printed_rows.add(as_printed)
            body.append((r, int(month[:4]) if month else None, num))
        offsets = [y * 12 + n - i for i, (_, y, n) in enumerate(body) if y is not None]
        run = max(set(offsets), key=offsets.count) if offsets else None
        prev = None                     # (year, month) of the row above
        for i, (r, year, num) in enumerate(body):
            printed = r[0].strip()
            if run is not None and (run + i - 1) % 12 + 1 == num:
                in_run = (run + i - 1) // 12
                if year is None:
                    notes.append(f'wage requests by receipt month: "{printed}" printed without a year, read as {in_run}-{num:02d}')
                elif year != in_run:
                    notes.append(f'wage requests by receipt month: "{printed}" breaks the run of months, read as {in_run}-{num:02d}')
                year = in_run
            elif year is None:
                if prev is None:
                    notes.append(f'wage requests by receipt month: "{printed}" has no year and was not read')
                    continue
                year = prev[0] + (1 if num <= prev[1] else 0)
                notes.append(f'wage requests by receipt month: "{printed}" printed without a year, read as {year}-{num:02d}')
            month = f"{year:04d}-{num:02d}"
            prev = (year, num)
            rec = {"receipt_month": month}
            for key, i_col in col.items():
                cell = r[i_col] if i_col < len(r) else ""
                v = number_in(cell)
                rec[key] = "" if v is None else v
                if v is None and not is_blank_mark(cell):
                    notes.append(f'wage requests received in {month}, {key.replace("_", " ")}: printed "{cell}"')
            by_month.append(rec)
        if "remaining_requests" in col:
            counted = [r["remaining_requests"] for r in by_month if r["remaining_requests"] != ""]
            out["pwd_perm_remaining_requests"] = sum(counted) if counted else ""
        out["pwd_perm_receipt_months_listed"] = len(by_month)
    return out, by_month, seen


# ------------------------------------------------------------------ the run

def newest_manifest():
    found = sorted(CATALOG.glob(MANIFEST_GLOB))
    if not found:
        sys.exit(f"no manifest matching {MANIFEST_GLOB} in {CATALOG}")
    return found[-1]


def capture_time(row):
    """UTC time of the capture: the 14 digits in the Wayback address, or in the
    file name for the live page."""
    m = re.search(r"/web/(\d{14})", row["url"]) or re.search(r"(\d{14})", row["filename"])
    if not m:
        sys.exit(f"no capture time in the manifest row for {row['filename']}")
    return dt.datetime.strptime(m.group(1), "%Y%m%d%H%M%S")


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    manifest = newest_manifest()
    print(f"manifest: {manifest.relative_to(ROOT).as_posix()}")
    with manifest.open(encoding="utf-8-sig", newline="") as fh:
        listed = [r for r in csv.DictReader(fh) if r["status"] == "ok"]

    problems, snapshots = [], []
    for row in listed:
        path = RAW / row["local_path"]
        if not path.is_file():
            problems.append(f"missing file: {row['local_path']}")
            continue
        raw = path.read_bytes()
        if len(raw) != int(row["size_bytes"]) or hashlib.sha256(raw).hexdigest() != row["sha256"]:
            problems.append(f"size or SHA-256 differs from the manifest: {row['local_path']}")
            continue
        when = capture_time(row)
        live = "web.archive.org" not in row["url"]
        notes = []
        if "not recorded" in row["title"]:
            notes.append("the address the Archive served for this capture was not recorded when it was saved")
        values, by_month, seen = parse_snapshot(raw, notes)
        snapshots.append({"row": row, "when": when, "live": live, "values": values,
                          "by_month": by_month, "seen": seen, "notes": notes})
    if problems:
        sys.exit("stopped, nothing written:\n  " + "\n  ".join(problems))
    snapshots.sort(key=lambda s: (s["when"], s["live"]))
    print(f"snapshots read: {len(snapshots)} "
          f"({sum(1 for s in snapshots if s['live'])} live, the rest from the Wayback Machine)")

    # the live page stands beside the newest capture, as a check; it is not a row of its own
    archived = [s for s in snapshots if not s["live"]]
    for s in (s for s in snapshots if s["live"]):
        same_month = [a for a in archived if a["when"].strftime("%Y-%m") == s["when"].strftime("%Y-%m")]
        if not same_month:
            archived.append(s)          # no capture that month: the live page is the row
            print(f"  live page of {s['when']:%Y-%m-%d %H:%M} UTC is the only reading of its month and is used as the row")
            continue
        a = same_month[-1]
        if a["values"] == s["values"] and a["by_month"] == s["by_month"]:
            a["notes"].append(f"the live page fetched {s['when']:%Y-%m-%d %H:%M} UTC reads the same")
            print(f"  live page of {s['when']:%Y-%m-%d %H:%M} UTC reads the same as the capture of {a['when']:%Y-%m-%d %H:%M} UTC")
        else:
            differ = [c for c in MONTHLY_COLUMNS if a["values"][c] != s["values"][c]]
            a["notes"].append(f"the live page fetched {s['when']:%Y-%m-%d %H:%M} UTC differs in: " + ", ".join(differ or ["wage requests by month"]))
            print(f"  WARNING: live page of {s['when']:%Y-%m-%d %H:%M} UTC differs from the capture of {a['when']:%Y-%m-%d %H:%M} UTC in {differ}")
    archived.sort(key=lambda s: s["when"])

    # one row per capture month: the last capture of the month that has a table
    # (in the months when both sites were captured, the FLAG page comes first)
    by_capture_month = {}
    for s in archived:
        by_capture_month.setdefault(s["when"].strftime("%Y-%m"), []).append(s)
    monthly, pwd_rows, no_table = [], [], []
    for month, group in sorted(by_capture_month.items()):
        with_table = [s for s in group if s["seen"] & {"perm_queue", "perm_avg", "pwd_queue"}]
        for s in group:
            if s not in with_table:
                no_table.append(f"{month} ({s['row']['local_path']})")
        if not with_table:
            continue
        s = max(with_table, key=lambda s: ("flag.dol.gov" in s["row"]["source_page"], s["when"]))
        row, v = s["row"], s["values"]
        m = re.search(r"/web/(\d{14})id_/(.*)$", row["url"])
        v = dict(v)
        v["capture_month"] = month
        v["captured_utc"] = s["when"].strftime("%Y-%m-%d %H:%M:%S")
        v["page"] = re.sub(r"^https?://", "", row["source_page"]).rstrip("/")
        v["source_url"] = (f"https://web.archive.org/web/{m.group(1)}/{m.group(2)}" if m else row["url"])
        v["raw_file"] = row["local_path"]
        v["note"] = "; ".join(dict.fromkeys(s["notes"]))
        monthly.append(v)
        for rec in s["by_month"]:
            pwd_rows.append({"capture_month": month, "pwd_as_of": v["pwd_as_of"],
                             "source_url": v["source_url"],
                             **{k: rec.get(k, "") for k in PWD_COLUMNS if k not in
                                ("capture_month", "pwd_as_of", "source_url")}})

    # a queue month that moves backwards is kept as printed, with a note
    for key, name in (("perm_analyst_review_month", "analyst-review month"),
                      ("perm_reconsideration_month", "reconsideration month")):
        last = ""
        for v in monthly:
            if v[key] and last and v[key] < last:
                v["note"] = "; ".join(x for x in (v["note"], f"{name} {v[key]} is earlier than the {last} "
                                                  "printed in the capture before (kept as printed)") if x)
            last = v[key] or last

    # ---- checks
    errors, warnings = [], []
    for v in monthly:
        captured = dt.date.fromisoformat(v["captured_utc"][:10])
        for key in ("perm_as_of", "perm_avg_days_as_of", "pwd_as_of"):
            if v[key] and dt.date.fromisoformat(v[key]) > captured + dt.timedelta(days=1):
                errors.append(f"{v['capture_month']}: {key} {v[key]} is after the capture on {captured}")
            if v[key] and (captured - dt.date.fromisoformat(v[key])).days > 200:
                warnings.append(f"{v['capture_month']}: {key} {v[key]} is more than 200 days before the capture")
        for key in ("perm_analyst_review_month", "perm_audit_review_month", "pwd_perm_month",
                    "pwd_perm_oews_month", "pwd_perm_non_oews_month", "perm_avg_days_month"):
            if v[key] and v[key] > v["capture_month"]:
                errors.append(f"{v['capture_month']}: {key} {v[key]} is after the capture month")
        if not v["perm_as_of"] and not v["perm_avg_days_as_of"] and v["perm_queue_labels"]:
            warnings.append(f"{v['capture_month']}: PERM table read but no 'as of' date found")
        for key in ("perm_avg_days_analyst_review", "perm_avg_days_audit_review",
                    "perm_avg_days_analyst_last_30", "perm_avg_days_analyst_last_90",
                    "perm_avg_days_analyst_last_180"):
            if v[key] != "" and not 10 <= int(v[key]) <= 1500:
                errors.append(f"{v['capture_month']}: {key} = {v[key]} is not a plausible number of days")
    for key in ("perm_as_of", "pwd_as_of"):
        last = ""
        for v in monthly:
            if v[key]:
                if v[key] < last:
                    warnings.append(f"{v['capture_month']}: {key} {v[key]} is earlier than the {last} printed in an earlier capture")
                last = max(last, v[key])
    seen_pairs = set()
    for r in pwd_rows:
        pair = (r["capture_month"], r["receipt_month"])
        if pair in seen_pairs:
            errors.append(f"{pair[0]}: receipt month {pair[1]} listed twice")
        seen_pairs.add(pair)
        if r["receipt_month"] > r["capture_month"]:
            errors.append(f"{pair[0]}: receipt month {pair[1]} is after the capture month")
    months = [v["capture_month"] for v in monthly]
    gaps = []
    for a, b in zip(months, months[1:]):
        ya, ma, yb, mb = int(a[:4]), int(a[5:]), int(b[:4]), int(b[5:])
        missing = (yb - ya) * 12 + (mb - ma) - 1
        if missing > 0:
            gaps.append(f"{a} to {b} ({missing} month{'s' if missing > 1 else ''} without a row)")

    print(f"capture months with a row: {len(monthly)} ({months[0]} to {months[-1]})" if monthly else "no rows")
    for name, key in (("PERM 'as of' date", "perm_as_of"), ("analyst-review month", "perm_analyst_review_month"),
                      ("audit-review month", "perm_audit_review_month"),
                      ("reconsideration month", "perm_reconsideration_month"),
                      ("average days, analyst review", "perm_avg_days_analyst_review"),
                      ("average days over the last 30 days", "perm_avg_days_analyst_last_30"),
                      ("wage 'as of' date", "pwd_as_of"), ("PERM wage month, one date", "pwd_perm_month"),
                      ("PERM wage month, OEWS", "pwd_perm_oews_month"),
                      ("PERM wage requests remaining", "pwd_perm_remaining_requests")):
        have = [v["capture_month"] for v in monthly if v[key] != ""]
        print(f"  {name}: {len(have)} rows" + (f", {have[0]} to {have[-1]}" if have else ""))
    print(f"distinct PERM 'as of' dates: {len({v['perm_as_of'] for v in monthly if v['perm_as_of']})}")
    if no_table:
        print(f"captures with no processing-times table (no row written): {len(no_table)}")
        for line in no_table:
            print("   ", line)
    if gaps:
        print("gaps between capture months:")
        for g in gaps:
            print("   ", g)
    noted = [v for v in monthly if v["note"]]
    if noted:
        print(f"rows with a note: {len(noted)}")
        for v in noted:
            print(f"    {v['capture_month']}: {v['note']}")
    for w in warnings:
        print("  WARNING:", w)
    if errors:
        sys.exit("stopped, nothing written:\n  " + "\n  ".join(errors))

    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / OUT_MONTHLY).open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=MONTHLY_COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(monthly)
    with (OUT / OUT_PWD).open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=PWD_COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(pwd_rows)
    print(f"wrote {OUT_MONTHLY}: {len(monthly)} rows; {OUT_PWD}: {len(pwd_rows)} rows; "
          f"{len(warnings)} warning{'s' if len(warnings) != 1 else ''}")


if __name__ == "__main__":
    main()
