"""Pending PERM applications as the Labor Department itself printed them.

One-time tool (rerun after adding a newer "PERM Selected Statistics" PDF to the
archive and typing its figures in below). It writes
data/history/perm_pending_reported.csv: applications remaining at the end of
each fiscal year (FY2017 on, from PERM Selected Statistics) and at the end of
the other quarters the department's quarterly editions of that page are still
on dol.gov for (December 2016 to June 2026; no edition was found for March and
June 2017 or December 2019), quarterly active cases and the Atlanta processing
center's pending cases (FY2009 to FY2016, from the OFLC annual reports), and
the shares by stage of review that the department prints as a pie chart (typed
in for the year-end editions only).

Every number is typed here once and then looked for in the text layer of the
PDF page it is said to come from, under data/raw/dol_oflc; if any is not found,
nothing is written. Needs pdfplumber.

Usage:  python tools/extract_perm_pending_reported.py [repo root]
"""
import csv
import glob
import os
import pathlib
import re
import sys

import pdfplumber

root = sys.argv[1] if len(sys.argv) > 1 else str(pathlib.Path(__file__).resolve().parents[1])
RAW = os.path.join(root, "data", "raw", "dol_oflc")
OUT = os.path.join(root, "data", "history", "perm_pending_reported.csv")
PIE_NOTE = "printed as a share of active applications; no count is printed"
NPC = "count of the Atlanta National Processing Center"

rows = []          # as_of, pending, stage, source_file, page, wording, percent, note, [fragments to find]


def add(as_of, pending, stage, source, page, wording, percent="", note="", find=()):
    rows.append([as_of, pending, stage, source, page, wording, percent, note, list(find)])


# ---- PERM Selected Statistics, one page each
def stats(fy, source, total, total_wording, stages, extra=()):
    as_of = f"{fy}-09-30"
    if total is not None:
        add(as_of, total, "", source, 1, total_wording, find=[total_wording])
    for row in extra:
        add(as_of, *row[:2], source, 1, *row[2:])
    for stage, label, pct in stages:
        add(as_of, "", stage, source, 1, f"{label} {pct}%", pct, PIE_NOTE, find=[("pie", f"{pct}%")])


stats(2017, "PERM_Selected_Statistics_FY_2017_Q4.pdf", 38819, "38,819 Applications remaining as of 9/30/2017",
      [("analyst review", "Analyst Review", "76"), ("audit review", "Audit Review", "16"),
       ("appeal", "Appeal", "6"), ("sponsorship/BE", "Sponsorship/BE", "1")])
stats(2018, "PERM_Selected_Statistics_FY_2018_Q4.pdf", 24052, "24,052 Applications remaining as of 9/30/2018",
      [("analyst review", "Analyst Review", "64"), ("audit review", "Audit Review", "25"),
       ("appeal", "Appeal", "8"), ("sponsorship/BE", "Sponsorship BE", "3")])
stats(2019, "PERM_Selected_Statistics_FY2019_Q4.pdf", 34677, "34,677 Applications remaining as of 9/30/2019",
      [("analyst review", "Analyst Review", "74"), ("audit review", "Audit Review", "18"),
       ("appeal", "Appeal", "5"), ("sponsorship/BE", "Sponsorship/BE", "3")])
stats(2020, "PERM_Selected_Statistics_FY_2020_Q4.pdf", 56006, "56,006 Applications remaining as of 9/30/2020",
      [("analyst review", "Analyst Review", "78.9"), ("audit review", "Audit Review", "17.0"),
       ("appeal", "Appeal", "2.7"), ("sponsorship/BE", "Sponsorship/BE", "1.1"), ("other", "Other", "0.4")])
stats(2021, "PERM_Selected_Statistics_FY2021.pdf", 68052, "68,052 Applications remaining as of 9/30/2021",
      [("analyst review", "Analyst Review", "86.4"), ("audit review", "Audit Review", "10.4"),
       ("appeal", "Appeal", "1.1"), ("sponsorship/BE", "Sponsorship/BE", "1.6"), ("other", "Other", "0.5")])
stats(2022, "PERM_Selected_Statistics_FY2022_Q4.pdf", 105612, "105,612 Applications remaining as of 9/30/2022",
      [("analyst review", "Analyst Review", "91.2"), ("audit review", "Audit", "6.6"),
       ("appeal", "Appeals", "1.1"), ("supervised recruitment", "SR", "0.5"), ("other", "Other", "0.7")])
both = "93,102 applications remaining in CMS and 53,077 applications remaining in FLAG as of 9/30/2023."
stats(2023, "PERM_Selected_Statistics_FY2023_Q4.pdf", None, None,
      [("analyst review", "Analyst Review", "94.9"), ("audit review", "Audit Review", "2.8"),
       ("appeal", "Appeals", "2.0"), ("supervised recruitment", "SR", "0.3"), ("other", "Other", "0.0")],
      extra=[(146179, "", both, "", "not printed: the sum of the two counts the page prints (in CMS, in FLAG)",
              ["93,102 applications remaining in CMS and 53,077 applications", "remaining in FLAG as of 9/30/2023"]),
             (93102, "in CMS (the earlier case system)", both, "", "",
              ["93,102 applications remaining in CMS"]),
             (53077, "in FLAG (the newer case system)", both, "", "",
              ["53,077 applications", "remaining in FLAG as of 9/30/2023"])])
stats(2024, "PERM_Selected_Statistics_FY2024_Q4.pdf", 183776, "183,776 applications remaining as of 9/30/2024",
      [("analyst review", "Analyst Review", "99.3"), ("appeal", "Appeals", "0.6"),
       ("audit review", "Audit Review", "0.0"), ("other", "Other", "0.0")])
stats(2025, "PERM_Selected_Statistics_FY2025_Q4.pdf", 157669, "157,669 applications remaining as of 9/30/2025",
      [("analyst review", "Analyst Review", "99.5"), ("appeal", "Appeals", "0.5")])
zero = "There were zero (0) cases pending for audit and supervised recruitment."
stats(2026, "PERM_Selected_Statistics_FY2026_Q4.pdf", 90121, "90,121 applications remaining as of 9/30/2026.",
      [("analyst review", "Analyst Review", "96.9"), ("appeal", "Appeals", "3.1"),
       ("supervised recruitment", "Supervised Recruitment", "0.0"), ("audit review", "Audit", "0.0")],
      extra=[(0, "audit and supervised recruitment", zero, "", "",
              ["There were zero (0) cases", "pending for audit and supervised recruitment"])])

# ---- PERM Selected Statistics for quarters 1 to 3: the total only. The performance page links only
# the newest quarter; these editions are still on dol.gov and are listed in the manifest of 2026-12-15.
def quarter(as_of, source, total, wording, note="", find=None):
    add(as_of, total, "", source, 1, wording, "", note, find or [wording])


Q = "PERM_Selected_Statistics_"
quarter("2016-12-31", Q + "FY2017_Q1.pdf", 28916, "28,916 Applications remaining as of 12/31/2016")
quarter("2017-12-31", Q + "FY_2018_Q1.pdf", 47717, "47,717 Applications remaining as of 12/31/2017")
quarter("2018-03-31", Q + "FY2018_Q2.pdf", 49746, "49,746 Applications remaining as of 3/31/2018")
quarter("2018-06-30", Q + "FY2018_Q3.pdf", 38865, "38,865 Applications remaining as of 6/30/2018")
quarter("2018-12-31", Q + "FY2019_Q1.pdf", 34287, "34,287 Applications remaining as of 12/31/2018")
quarter("2019-03-31", Q + "FY2019_Q2.pdf", 34618, "34,618 Applications remaining as of 3/31/2019")
quarter("2019-06-30", Q + "FY2019_Q3.pdf", 26956, "26,956 Applications remaining as of 6/30/2019")
quarter("2020-03-31", Q + "FY_2020_Q2.pdf", 59465, "59,465 Applications remaining as of 3/31/2020")
quarter("2020-06-30", Q + "FY_2020_Q3.pdf", 51864, "51,864 Applications remaining as of 6/30/2020")
quarter("2020-12-31", Q + "FY2021_Q1.pdf", 66628, "66,628 Applications remaining as of 12/31/2020")
quarter("2021-03-31", Q + "FY2021_Q2.pdf", 72556, "72,556 Applications remaining as of 3/31/2021")
quarter("2021-06-30", Q + "FY2021_Q3.pdf", 72556, "72,556 Applications remaining as of 6/30/2021",
        "as printed: the same count as the edition for March 31, 2021")
quarter("2021-12-31", Q + "FY2022_Q1.pdf", 73773, "73,773 Applications remaining as of 12/31/2021")
quarter("2022-03-31", Q + "FY2022_Q2.pdf", 76334, "76,334 Applications remaining as of 3/31/2022")
quarter("2022-06-30", Q + "FY2022_Q3.pdf", 86509, "86,509 Applications remaining as of 6/30/2022")
quarter("2022-12-31", Q + "FY2023_Q1.pdf", 120555, "120,555 applications remaining as of 12/31/2022.")
quarter("2023-03-31", Q + "FY2023_Q2.pdf", 123224, "123,224 applications remaining as of 3/31/2023.")
both = "123,234 applications remaining in CMS and 9,359 applications remaining in FLAG as of 6/30/2023."
quarter("2023-06-30", Q + "FY2023_Q3.pdf", 132593, both,
        "not printed: the sum of the two counts the page prints (in CMS, in FLAG)",
        ["123,234 applications remaining in CMS and 9,359 applications", "remaining in FLAG as of 6/30/2023"])
add("2023-06-30", 123234, "in CMS (the earlier case system)", Q + "FY2023_Q3.pdf", 1, both,
    find=["123,234 applications remaining in CMS"])
add("2023-06-30", 9359, "in FLAG (the newer case system)", Q + "FY2023_Q3.pdf", 1, both,
    find=["9,359 applications", "remaining in FLAG as of 6/30/2023"])
quarter("2023-12-31", Q + "FY2024_Q1.pdf", 161317, "161,317 applications remaining as of 12/31/2023.")
quarter("2024-03-31", Q + "FY2024_Q2.pdf", 165821, "165,821 applications remaining as of 3/31/2024.")
quarter("2024-06-30", Q + "FY2024_Q3.pdf", 167400, "167,400 applications remaining as of 6/30/2024")
quarter("2024-12-31", Q + "FY2025_Q1.pdf", 192529, "192,529 applications remaining as of 12/31/2024")
quarter("2025-03-31", Q + "FY2025_Q2.pdf", 179324, "179,324 applications remaining as of 3/31/2025")
quarter("2025-06-30", Q + "FY2025_Q3.pdf", 165029, "165,029 applications remaining as of 6/30/2025")
quarter("2025-12-31", Q + "FY2026_Q1.pdf", 165647, "165,647 applications remaining as of 12/31/2025")
quarter("2026-03-31", Q + "FY2026_Q2.pdf", 147884, "147,884 applications remaining as of 3/31/2026")
quarter("2026-06-30", Q + "FY2026_Q3.pdf", 120429, "120,429 applications remaining as of 6/30/2026.")
one = "There were zero (0) cases pending for audit and one (1) case pending for supervised recruitment."
add("2026-06-30", 0, "audit review", Q + "FY2026_Q3.pdf", 1, one,
    find=["There were zero", "(0) cases pending for audit and one (1) case pending for"])
add("2026-06-30", 1, "supervised recruitment", Q + "FY2026_Q3.pdf", 1, one,
    find=["(0) cases pending for audit and one (1) case pending for", "supervised recruitment."])


# ---- OFLC annual reports (page = page of the PDF file, not the folio printed on it)
T09 = "SUMMARY OF FY 2009 QUARTERLY PERM ACTIVE APPLICATIONS - QUARTER / ACTIVE CASES: "
for as_of, n, label, note in (("2008-09-30", 40850, "September 30, 2008 40,850", ""),
                              ("2008-12-31", 53250, "December 31, 2008 53,250", ""),
                              ("2009-03-30", 63350, "March 30, 2009 63,350", "the date is printed as March 30"),
                              ("2009-06-30", 60350, "June 30, 2009 60,350", ""),
                              ("2009-09-30", 66885, "September 30, 2009 66,885", "")):
    add(as_of, n, "", "2009_Annual_Report.pdf", 21, T09 + label, "", note,
        ["SUMMARY OF FY 2009 QUARTERLY PERM ACTIVE APPLICATIONS", "QUARTER ACTIVE CASES", label])
T10 = "TOTAL ACTIVE EMPLOYER APPLICATIONS BY QUARTER FOR FY 2010 - QUARTER / ACTIVE CASES: "
for as_of, n, label in (("2009-09-30", 66885, "September 30, 2009 66,885"),
                        ("2009-12-31", 63412, "December 31, 2009 63,412"),
                        ("2010-03-31", 48306, "March 31, 2010 48,306"),
                        ("2010-06-30", 36281, "June 30, 2010 36,281"),
                        ("2010-09-30", 29589, "September 30, 2010 29,589")):
    add(as_of, n, "", "OFLC_2010_Annual_Report_Master.pdf", 28, T10 + label, "", "",
        ["TOTAL ACTIVE EMPLOYER APPLICATIONS BY QUARTER FOR FY 2010", "QUARTER ACTIVE CASES", label])
s = "The Atlanta NPC had 29,553 pending cases on October 1, 2010, and ended FY 2011 with 19,817 pending cases"
add("2010-10-01", 29553, "", "2011AR_FINAL.pdf", 14, s, "", NPC, ["The Atlanta NPC had 29,553 pending cases on October 1,"])
add("2011-09-30", 19817, "", "2011AR_FINAL.pdf", 14, s, "", NPC, ["2010, and ended FY 2011 with 19,817 pending cases"])
s = "The Atlanta NPC had 19,807 pending cases on October 1, 2011 and ended FY 2012 with 22,860 pending cases"
f12 = "OFLC-2012_Annual_Report-11-29-2013-Final_Clean.pdf"
add("2011-10-01", 19807, "", f12, 15, s, "", NPC, ["The Atlanta NPC had 19,807 pending cases on October 1,"])
add("2012-09-30", 22860, "", f12, 15, s, "", NPC, ["2011 and ended FY 2012 with 22,860 pending cases"])
s = "The Atlanta NPC had 22,860 pending cases on October 1, 2012 and ended FY 2013 with 49,826 pending cases"
add("2012-10-01", 22860, "", "OFLC-2013_Annual_Report.pdf", 18, s, "", NPC,
    ["The Atlanta NPC had 22,860 pending cases on October 1,"])
add("2013-09-30", 49826, "", "OFLC-2013_Annual_Report.pdf", 18, s, "", NPC,
    ["2012 and ended FY 2013 with 49,826 pending cases"])
s = "The Atlanta NPC had 49,826 pending cases at the end of FY 2013 and ended FY 2014 with 54,523 pending cases"
add("2013-09-30", 49826, "", "OFLC_Annual_Report_FY2014.pdf", 16, s, "", NPC,
    ["The Atlanta NPC had 49,826 pending cases at the end"])
add("2014-09-30", 54523, "", "OFLC_Annual_Report_FY2014.pdf", 16, s, "", NPC,
    ["of FY 2013 and ended FY 2014 with 54,523 pending"])
s = "The Atlanta NPC had 54,523 pending cases on October 1, 2014 and ended FY 2015 with 54,559 pending cases"
add("2014-10-01", 54523, "", "OFLC_Annual_Report_FY2015.pdf", 16, s, "", NPC, [s])
add("2015-09-30", 54559, "", "OFLC_Annual_Report_FY2015.pdf", 16, s, "", NPC, [s])
s = "The Atlanta NPC had 54,558 pending cases on October 1, 2016 and ended FY 2016 with 26,669 pending cases"
add("2015-10-01", 54558, "", "OFLC_Annual_Report_FY2016.pdf", 17, s, "",
    NPC + "; printed as October 1, 2016, but the sentence gives the start and the end of FY 2016, "
          "so the date is taken to be October 1, 2015", [s])
add("2016-09-30", 26669, "", "OFLC_Annual_Report_FY2016.pdf", 17, s, "", NPC, [s])


# ---- look every number up in the page it is said to come from
def squash(text):
    return re.sub(r"\s+", "", text.replace("–", "-").replace("—", "-"))


paths = {}
for p in glob.glob(os.path.join(RAW, "**", "*.pdf"), recursive=True):
    paths.setdefault(os.path.basename(p), []).append(p)
page_text, pie_words, problems = {}, {}, []
for source in sorted({r[3] for r in rows}):
    if len(paths.get(source, [])) != 1:
        problems.append(f"{source}: {len(paths.get(source, []))} copies under data/raw/dol_oflc")
        continue
    with pdfplumber.open(paths[source][0]) as pdf:
        for page in sorted({r[4] for r in rows if r[3] == source}):
            pg = pdf.pages[page - 1]
            page_text[(source, page)] = squash(pg.extract_text() or "")
            # the chart block is read only for the editions whose chart shares are typed in above
            if any(isinstance(f, tuple) for r in rows if r[3] == source for f in r[8]):
                words = pg.crop((0, pg.height * 0.15, pg.width * 0.5, pg.height * 0.85)).extract_words(
                    x_tolerance=1.5, y_tolerance=2)
                top = [w["top"] for w in words if w["text"] == "Processing"]
                low = [w["top"] for w in words if w["text"].lower().startswith("remaining")]
                if not top or not low:
                    problems.append(f"{source}: the chart's title or the 'remaining' line was not found")
                    continue
                pie_words[source] = [w["text"] for w in words if top[0] - 2 <= w["top"] <= low[0] + 2]
for r in rows:
    source, page = r[3], r[4]
    if (source, page) not in page_text:
        continue
    for frag in r[8]:
        if isinstance(frag, tuple):
            # a percentage of the chart: it must be a word of the chart block (or run into the next label)
            if not any(w == frag[1] or w.startswith(frag[1]) for w in pie_words.get(source, [])):
                problems.append(f"{source} p{page}: {frag[1]} is not in the chart block")
        elif squash(frag) not in page_text[(source, page)]:
            problems.append(f"{source} p{page}: not found in the page text: {frag!r}")
    if r[1] != "" and f"{r[1]:,}" not in r[5] and "sum of the two" not in r[7] and r[1] != 0:
        problems.append(f"{source}: the count {r[1]:,} is not in its own wording")
# percentages of one chart should add up to about 100
for source in sorted({r[3] for r in rows if r[6] != ""}):
    total = sum(float(r[6]) for r in rows if r[3] == source and r[6] != "")
    print(f"  {source}: chart percentages add up to {total:.1f}")
    if not 98.5 <= total <= 101.5:
        problems.append(f"{source}: chart percentages add up to {total:.1f}")
if problems:
    print(f"{len(problems)} PROBLEM(S) - nothing written:")
    for p in problems:
        print("  -", p)
    sys.exit(1)
rows.sort(key=lambda r: (r[0], r[3], 0 if (r[2] == "" and r[6] == "") else 1))
with open(OUT, "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh, lineterminator="\n")
    w.writerow(["as_of", "pending", "stage", "source_file", "page", "wording", "percent", "note"])
    for r in rows:
        w.writerow(r[:8])
print(f"wrote {OUT}: {len(rows)} rows; {sum(1 for r in rows if r[2] == '' and r[1] != '')} totals, "
      f"{sum(1 for r in rows if r[6] != '')} chart shares, "
      f"{sum(1 for r in rows if r[2] != '' and r[6] == '')} other counts by stage or system")
