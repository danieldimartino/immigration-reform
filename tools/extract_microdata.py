"""
One-time aggregation of IPUMS microdata into the small public tables the site
uses. The microdata (Stata files in OneDrive) never enters the repository;
only these aggregates do, as IPUMS's terms allow.

    python tools/extract_microdata.py

Reads, from the synced OneDrive folder:
  Data/Census/ACS/2024 5-year ACS.dta     IPUMS USA, ACS 2020-2024 5-year
  Data/Census/CPS/CPS 1994-2025.dta       IPUMS CPS, March ASEC 1994-2025

Writes:
  data/microdata/acs_groups.csv        characteristics of immigrants by
                                       birthplace, nationally and by state
  data/microdata/acs_group_areas.csv   population of the larger groups by
                                       state, metro area and PUMA
  data/microdata/cps_annual.csv        the immigrant population 1994-2025
  data/microdata/cps_prime_age.csv     employment of people aged 25 to 54 by
                                       nativity and sex, 1994-2025
  data/microdata/README.md             provenance and the citation IPUMS asks for

Nothing is written unless every check passes, so a failed run leaves the
previous tables in place.

Notes on the CPS file. Each is checked on every run.

The 2014 sample is in two parts. That year the Census Bureau tested redesigned
income questions on 3/8 of the March sample and kept the old questions for the
other 5/8. IPUMS CPS carries both parts (HFLAG tells them apart) and weights
EACH of them to the whole population, so adding up ASECWT over all 2014 records
counts everyone twice. Following the IPUMS documentation for using the full
2014 sample, the weights of the 5/8 part are multiplied by 5/8 and those of the
3/8 part by 3/8. The tool stops if HFLAG is filled in for any other year, if a
2014 record lacks it, or if the two parts stop summing to about the same
total (which would mean the weights no longer need this).

Year of arrival is a band, not a year. YRIMMIG holds a code for a band of
years ("2018-2019"), so comparing it with a year, as this tool once did, finds
no recent arrivals at all. The bands are read from the file's value labels.
"Recent arrivals" are immigrants who came in the survey year or the five
calendar years before it. In odd survey years the bands meet that cut-off
exactly. In even survey years one two-year band straddles it (for 2024, the
2018-2019 band), and half of that band is counted, which assumes arrivals were
spread evenly over its two years.

Employment codes are read from the value labels of EMPSTAT and LABFORCE rather
than assumed. See run_cps() for how the armed forces are treated.

A year whose total population differs by more than 3% from the year before
stops the run: no real year-to-year change is that large.
"""
import glob
import re
import sys
import time
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "microdata"
ONEDRIVE = glob.glob(str(Path.home() / "OneDrive*" / "Data" / "Census"))
ACS_FILE = "ACS/2024 5-year ACS.dta"
CPS_FILE = "CPS/CPS 1994-2025.dta"
ACS_VINTAGE = 2024
CHUNK = 400_000

# Groups need this many residents nationally to get a profile, this many
# in a state to get a state profile, and this many unweighted records to be
# reported at all.
MIN_GROUP_POP = 25_000
MIN_STATE_POP = 5_000
MIN_RECORDS = 100
AREA_GROUPS = 25            # the largest groups get PUMA and metro tables
MIN_AREA_POP = 200          # below this an area's count is left blank

# IPUMS general birthplace codes -> region of birth.
REGIONS = [
    (200, 200, "Mexico"), (210, 219, "Central America"), (250, 269, "Caribbean"),
    (300, 399, "South America"), (150, 199, "Canada and other Northern America"),
    (400, 499, "Europe"), (500, 599, "Asia"), (600, 699, "Africa"), (700, 799, "Oceania"),
]
NAME_FIXES = {
    "United Kingdom, Ns": "United Kingdom (not specified)", "Other Ussr/Russia": "Russia and other former USSR",
    "Guyana/British Guiana": "Guyana", "Egypt/United Arab Rep": "Egypt", "Korea": "South Korea",
    "China": "China", "Hong Kong": "Hong Kong", "Burma (Myanmar)": "Myanmar",
    "Iran": "Iran", "Yugoslavia": "Former Yugoslavia", "Czechoslovakia": "Former Czechoslovakia",
}
ALL_IMMIGRANTS, US_BORN = "All immigrants", "U.S.-born"


def find(name):
    for base in ONEDRIVE:
        p = Path(base) / name
        if p.exists():
            return p
    raise SystemExit(f"FAIL: {name} not found under {ONEDRIVE or 'OneDrive (not synced?)'}")


def title(s):
    t = " ".join(w if w in ("and", "of", "the") else w.capitalize() for w in str(s).split(" "))
    return NAME_FIXES.get(t, t)


def region_of(bpl):
    for lo, hi, name in REGIONS:
        if lo <= bpl <= hi:
            return name
    return "Other or not specified"


def wmedian(values, weights):
    if len(values) == 0:
        return None
    order = np.argsort(values)
    v, w = np.asarray(values)[order], np.asarray(weights)[order]
    cum = np.cumsum(w)
    return float(v[np.searchsorted(cum, cum[-1] / 2)])


def label_text(text):
    return str(text).strip().lower()


# ------------------------------------------------------------------ ACS ---

ACS_COLS = ["perwt", "statefip", "puma", "met2023", "gq", "ownershp", "sex", "age", "bpl", "bpld",
            "citizen", "yrimmig", "speakeng", "hcovany", "hinscaid", "educd", "empstat", "labforce",
            "wkswork1", "uhrswork", "inctot", "incwage"]

# Educational attainment of people 25 and older, as ranges of IPUMS USA's
# detailed education code (EDUCD). Every person 25 or older falls in exactly
# one range, so the five shares add to 100; run_acs() stops if a code turns up
# outside them (999 "missing", for one) or if a label at the edge of a range is
# not what EDU_LABELS expects. Codes in the 2020-2024 file are marked *.
EDU_GROUPS = [
    ("less_hs", 0, 61),              # no schooling (2*) to grade 12 without a diploma (61*)
    ("edu_hs", 62, 64),              # regular high school diploma (63*), GED or alternative credential (64*)
    ("edu_some_college", 65, 100),   # college credit without a degree (65*, 71*), associate's degree (81*-83)
    ("edu_bachelors", 101, 113),     # bachelor's degree (101*) and no higher degree
    ("edu_graduate", 114, 116),      # master's (114*), professional (115*) or doctoral degree (116*)
]
EDU_LABELS = {61: "12th grade, no diploma", 62: "high school graduate or ged", 63: "regular high school diploma",
              64: "ged or alternative credential", 65: "some college", 71: "1 or more years of college credit, no degree",
              81: "associate's degree", 83: "associate's degree", 101: "bachelor's degree",
              114: "master's degree", 115: "professional degree", 116: "doctoral degree"}


def acs_prepare(ch):
    """Derived per-person flags; everything downstream is a weighted mean or median."""
    d = pd.DataFrame(index=ch.index)
    d["w"] = ch["perwt"].astype(float)
    d["state"] = ch["statefip"].map("{:02d}".format)
    d["puma"] = d["state"] + ch["puma"].map("{:05d}".format)
    d["metro"] = ch["met2023"].map(lambda m: f"{m:05d}" if m else "")
    d["bpl"] = ch["bpl"]
    d["bpld"] = ch["bpld"]
    d["foreign"] = (ch["bpl"] >= 150) & (ch["citizen"] != 1)      # excludes born abroad to U.S. parents
    d["native"] = ~d["foreign"]
    d["naturalized"] = ch["citizen"] == 2
    d["recent"] = ch["yrimmig"] >= 2010
    d["age"] = ch["age"]
    d["female"] = ch["sex"] == 2
    d["child"] = ch["age"] < 18
    d["adult25"] = ch["age"] >= 25
    d["bachelors"] = d["adult25"] & (ch["educd"] >= 101)
    d["less_hs"] = d["adult25"] & (ch["educd"] < 62)               # below high-school diploma or GED
    for flag, lo, hi in EDU_GROUPS[1:]:                             # the first group is less_hs, just above
        d[flag] = d["adult25"] & ch["educd"].between(lo, hi)
    d["age_18_29"] = ch["age"].between(18, 29)                     # with "child" (0-17) these six cover everyone
    d["age_30_39"] = ch["age"].between(30, 39)
    d["age_40_49"] = ch["age"].between(40, 49)
    d["age_50_59"] = ch["age"].between(50, 59)
    d["age_60_plus"] = ch["age"] >= 60
    d["age5"] = ch["age"] >= 5
    d["limited_english"] = d["age5"] & ch["speakeng"].isin([1, 5, 6])   # less than "very well"
    d["working_age"] = ch["age"].between(16, 64)
    d["employed"] = d["working_age"] & (ch["empstat"] == 1)
    d["in_lf"] = d["working_age"] & (ch["labforce"] == 2)
    d["fulltime"] = (ch["wkswork1"] >= 50) & (ch["uhrswork"] >= 35) & (ch["incwage"] > 0) & (ch["incwage"] < 999998)
    d["wage"] = ch["incwage"].where(d["fulltime"])
    d["has_income"] = (ch["age"] >= 16) & (ch["inctot"] != 9999999) & (ch["inctot"] > 0)
    d["income"] = ch["inctot"].where(d["has_income"])
    d["household"] = ch["gq"].isin([1, 2])
    d["owner"] = d["household"] & (ch["ownershp"] == 1)
    d["insured"] = ch["hcovany"] == 2
    d["medicaid"] = ch["hinscaid"] == 2
    d["years_in_us"] = (ACS_VINTAGE - ch["yrimmig"]).where(ch["yrimmig"] > 0)
    return d


# Each measure: (column, numerator flag, denominator flag or None for the whole group).
RATES = [
    ("pct_naturalized", "naturalized", None), ("pct_recent", "recent", None),
    ("pct_female", "female", None), ("pct_children", "child", None),
    ("pct_bachelors", "bachelors", "adult25"), ("pct_less_hs", "less_hs", "adult25"),
    ("pct_limited_english", "limited_english", "age5"),
    ("pct_employed", "employed", "working_age"), ("pct_in_labor_force", "in_lf", "working_age"),
    ("pct_homeowner", "owner", "household"), ("pct_insured", "insured", None), ("pct_medicaid", "medicaid", None),
]
MEDIANS = [("median_age", "age", None), ("median_income", "income", "has_income"),
           ("median_fulltime_wage", "wage", "fulltime"), ("median_years_in_us", "years_in_us", None)]
# The full make-up by education (people 25 and older) and by age (everyone):
# five education shares and six age shares, each set adding to 100. Written
# after the columns above, which the site's templates read by name.
EDU_SHARES = [
    ("pct_edu_less_hs", "less_hs", "adult25"), ("pct_edu_hs", "edu_hs", "adult25"),
    ("pct_edu_some_college", "edu_some_college", "adult25"), ("pct_edu_bachelors", "edu_bachelors", "adult25"),
    ("pct_edu_graduate", "edu_graduate", "adult25"),
]
AGE_SHARES = [
    ("pct_age_0_17", "child", None), ("pct_age_18_29", "age_18_29", None), ("pct_age_30_39", "age_30_39", None),
    ("pct_age_40_49", "age_40_49", None), ("pct_age_50_59", "age_50_59", None),
    ("pct_age_60_plus", "age_60_plus", None),
]
SHARES = EDU_SHARES + AGE_SHARES
NUMERATORS = list(dict.fromkeys(num for _, num, _ in RATES + SHARES))      # each flag summed once


class Accumulator:
    """Weighted sums per (geo, group) plus samples for the medians."""

    def __init__(self):
        self.sums = {}
        self.samples = {}

    def add(self, key, d):
        s = self.sums.setdefault(key, {"n": 0, "w": 0.0})
        s["n"] += len(d)
        s["w"] += d["w"].sum()
        for num in NUMERATORS:
            s[num] = s.get(num, 0.0) + (d["w"] * d[num]).sum()
        for den in {den for _, _, den in RATES + SHARES if den}:        # each denominator once
            s[den] = s.get(den, 0.0) + (d["w"] * d[den]).sum()
        for name, col, den in MEDIANS:
            vals = d[[col, "w"]].dropna()
            if den:
                vals = vals[d.loc[vals.index, den]]
            if len(vals):
                keep = self.samples.setdefault((key, col), [])
                keep.append(vals.to_numpy())

    def rows(self):
        for key, s in self.sums.items():
            row = {"n": s["n"], "population": round(s["w"])}
            for name, num, den in RATES + SHARES:
                base = s[den] if den else s["w"]
                row[name] = round(s[num] / base * 100, 1) if base else None
            for name, col, den in MEDIANS:
                parts = self.samples.get((key, col))
                if parts:
                    arr = np.concatenate(parts)
                    row[name] = round(wmedian(arr[:, 0], arr[:, 1]), 1 if col == "age" else 0)
                else:
                    row[name] = None
            yield key, row


def check_edu_labels(labels):
    """The EDUCD ranges above rest on these labels; stop if IPUMS has renumbered them."""
    for code, want in EDU_LABELS.items():
        got = label_text(labels.get(code, ""))
        if not got.startswith(want):
            raise SystemExit(f"FAIL: EDUCD {code} is labelled {got!r}, expected {want!r}; check EDU_GROUPS")


def check_shares(groups):
    """The five education shares and the six age shares each add to 100, and agree with the older columns."""
    def worst(off):
        at = groups.loc[off.abs().idxmax(), ["level", "code", "group"]].tolist()
        return f"{off.abs().max():.2f} for {at}"

    for name, cols in (("education", [c for c, _, _ in EDU_SHARES]), ("age", [c for c, _, _ in AGE_SHARES])):
        some, every = groups[cols].notna().any(axis=1), groups[cols].notna().all(axis=1)
        if (some & ~every).any() or (name == "age" and not every.all()):
            raise SystemExit(f"FAIL: {int((~every).sum())} group rows lack some of the {name} shares")
        off = (groups[cols].sum(axis=1) - 100)[every]          # a group with no one aged 25 or older has none
        if (off.abs() > 0.25).any():                 # five or six figures rounded to 0.1 can be 0.2 apart from 100
            raise SystemExit(f"FAIL: {name} shares do not add to 100: off by {worst(off)}")
    off = (groups["pct_edu_bachelors"] + groups["pct_edu_graduate"] - groups["pct_bachelors"]).dropna()
    if (off.abs() > 0.11).any():
        raise SystemExit(f"FAIL: bachelor's plus graduate shares differ from pct_bachelors by {worst(off)}")
    for new, old in (("pct_edu_less_hs", "pct_less_hs"), ("pct_age_0_17", "pct_children")):
        if not groups[new].equals(groups[old].rename(new)):
            raise SystemExit(f"FAIL: {new} differs from {old}")


def run_acs(path):
    print(f"reading {path.name} …")
    t0 = time.time()
    it = pd.read_stata(path, columns=ACS_COLS, chunksize=CHUNK, convert_categoricals=False, iterator=True)
    value_labels = it.value_labels()
    labels = {int(k): title(v) for k, v in value_labels["BPLD"].items()}
    check_edu_labels({int(k): v for k, v in value_labels["EDUCD"].items()})

    nat, state = Accumulator(), Accumulator()
    areas = {}                                     # (level, code, bpld) -> weight
    fb_by_group = {}
    educd_seen = set()                             # codes among people 25 and older
    for i, ch in enumerate(it):
        educd_seen.update(np.unique(ch.loc[ch["age"] >= 25, "educd"]).tolist())
        d = acs_prepare(ch)
        fb = d[d["foreign"]]
        nb = d[d["native"]]
        nat.add(("us", "", ALL_IMMIGRANTS), fb)
        nat.add(("us", "", US_BORN), nb)
        for st, g in fb.groupby("state"):
            state.add(("state", st, ALL_IMMIGRANTS), g)
        for st, g in nb.groupby("state"):
            state.add(("state", st, US_BORN), g)
        for code, g in fb.groupby("bpld"):
            nat.add(("us", "", int(code)), g)
            fb_by_group[int(code)] = fb_by_group.get(int(code), 0) + g["w"].sum()
            for st, gs in g.groupby("state"):
                state.add(("state", st, int(code)), gs)
            for level in ("state", "metro", "puma"):
                for area, ga in g.groupby(level):
                    if area:
                        areas[(level, area, int(code))] = areas.get((level, area, int(code)), 0) + ga["w"].sum()
        for level in ("state", "metro", "puma"):
            for area, ga in fb.groupby(level):
                if area:
                    areas[(level, area, ALL_IMMIGRANTS)] = areas.get((level, area, ALL_IMMIGRANTS), 0) + ga["w"].sum()
            for area, ga in d.groupby(level):
                if area:
                    areas[(level, area, "population")] = areas.get((level, area, "population"), 0) + ga["w"].sum()
        if i % 5 == 0:
            print(f"  {(i + 1) * CHUNK:,} records, {time.time() - t0:.0f}s", flush=True)

    stray = sorted(c for c in educd_seen if not any(lo <= c <= hi for _, lo, hi in EDU_GROUPS))
    if stray:
        raise SystemExit(f"FAIL: people 25 and older have EDUCD codes outside the five education groups: {stray}")

    big = {c for c, w in fb_by_group.items() if w >= MIN_GROUP_POP}
    top = [c for c, _ in sorted(fb_by_group.items(), key=lambda x: -x[1])[:AREA_GROUPS]]
    total_fb = nat.sums[("us", "", ALL_IMMIGRANTS)]["w"]

    def group_name(code):
        return code if isinstance(code, str) else labels.get(code, str(code))

    rows = []
    for acc in (nat, state):
        for (level, code, group), row in acc.rows():
            if isinstance(group, int) and group not in big:
                continue
            if row["n"] < MIN_RECORDS or (level == "state" and isinstance(group, int) and row["population"] < MIN_STATE_POP):
                continue
            base = (nat if level == "us" else state).sums.get((level, code, ALL_IMMIGRANTS), {}).get("w", 0)
            rows.append({"level": level, "code": code, "group": group_name(group),
                         "region": region_of(int(str(group)[:3])) if isinstance(group, int) else "",
                         "pct_of_immigrants": round(row["population"] / base * 100, 2) if base and group != US_BORN else None,
                         **row})
    groups = pd.DataFrame(rows)
    groups = groups[["level", "code", "group", "region", "n", "population", "pct_of_immigrants"]
                    + [m[0] for m in RATES] + [m[0] for m in MEDIANS] + [m[0] for m in SHARES]]
    groups = groups.sort_values(["level", "code", "population"], ascending=[True, True, False])
    check_shares(groups)

    # Region rows, nationally and by state, from the group sums.
    area_rows = []
    for (level, area, group), w in areas.items():
        if group == "population" or group == ALL_IMMIGRANTS or (group in big and (level == "state" or group in top)):
            pop = areas.get((level, area, "population"), 0)
            fbw = areas.get((level, area, ALL_IMMIGRANTS), 0)
            if group not in ("population", ALL_IMMIGRANTS) and w < MIN_AREA_POP:
                continue
            area_rows.append({"level": level, "code": area, "group": group_name(group) if group != "population" else "All residents",
                              "population": round(w),
                              "pct_of_residents": round(w / pop * 100, 2) if pop else None,
                              "pct_of_immigrants": round(w / fbw * 100, 2) if fbw and group not in ("population", ALL_IMMIGRANTS) else None})
    group_areas = pd.DataFrame(area_rows).sort_values(["level", "code", "population"], ascending=[True, True, False])

    print(f"  ACS done in {time.time() - t0:.0f}s: {len(big)} groups, total immigrants {total_fb:,.0f}")
    return groups, group_areas, sorted(labels[c] for c in big), [labels[c] for c in top]


# ------------------------------------------------------------------ CPS ---

CPS_COLS = ["year", "month", "asecflag", "hflag", "asecwt", "bpl", "citizen", "yrimmig", "age", "sex",
            "empstat", "labforce"]
CPS_REGIONS = [(20000, 20000, "Mexico"), (21000, 21999, "Central America"), (25000, 26999, "Caribbean"),
               (30000, 39999, "South America"), (15000, 19999, "Canada and other Northern America"),
               (40000, 49999, "Europe"), (50000, 59999, "Asia"), (60000, 69999, "Africa"), (70000, 79999, "Oceania")]
CPS_FOREIGN_BORN = {4: "naturalized citizen", 5: "not a citizen"}     # CITIZEN codes and their labels
SPLIT_YEAR = 2014           # the one ASEC that IPUMS delivers as a 5/8 part and a 3/8 part
SPLIT_TOLERANCE = 0.01      # the two parts' weights must sum to the same total within this
RECENT_YEARS = 5            # "recent arrivals" came in the survey year or this many years before
MAX_POP_STEP = 0.03         # largest believable change in total population from one year to the next
PRIME_AGE = (25, 54)
PRIME_NATIVITY = ["Foreign-born", "U.S.-born", "All"]
PRIME_SEX = ["All", "Men", "Women"]
PRIME_LEVELS = ["population", "labor_force", "employed", "unemployed"]


def cps_region(bpl):
    for lo, hi, name in CPS_REGIONS:
        if lo <= bpl <= hi:
            return name
    return "Other or not specified"


def cps_codes(labels):
    """The codes this part relies on, read from the file's own value labels."""
    def codes(name, test):
        return {int(c) for c, text in labels[name].items() if test(label_text(text))}

    def one(name, test, what):
        found = codes(name, test)
        if len(found) != 1:
            raise SystemExit(f"FAIL: expected one {name} code for {what}, found {sorted(found)}")
        return found.pop()

    for code, want in CPS_FOREIGN_BORN.items():
        got = label_text(labels["CITIZEN"].get(code, ""))
        if got != want:
            raise SystemExit(f"FAIL: CITIZEN {code} is labelled {got!r}, expected {want!r}")
    c = {
        "five_eighths": one("HFLAG", lambda t: t.startswith("5/8"), "the 5/8 part"),
        "three_eighths": one("HFLAG", lambda t: t.startswith("3/8"), "the 3/8 part"),
        "male": one("SEX", lambda t: t == "male", "men"),
        "female": one("SEX", lambda t: t == "female", "women"),
        # EMPSTAT: "at work" and "has job, not at work last week" are employed.
        "employed": codes("EMPSTAT", lambda t: t == "at work" or t.startswith("has job")),
        "unemployed": codes("EMPSTAT", lambda t: t.startswith("unemployed")),
        "not_in_lf": codes("EMPSTAT", lambda t: t.startswith("nilf") or t.startswith("not in labor force")),
        "armed_forces": codes("EMPSTAT", lambda t: t == "armed forces"),
        "empstat_niu": codes("EMPSTAT", lambda t: t == "niu"),
        "in_lf": codes("LABFORCE", lambda t: t.startswith("yes")),
        "out_lf": codes("LABFORCE", lambda t: t.startswith("no")),
    }
    sorted_out = c["employed"] | c["unemployed"] | c["not_in_lf"] | c["armed_forces"] | c["empstat_niu"]
    unknown = {int(k): v for k, v in labels["EMPSTAT"].items() if int(k) not in sorted_out}
    if unknown or not (c["employed"] and c["unemployed"] and c["not_in_lf"] and c["armed_forces"]):
        raise SystemExit(f"FAIL: cannot classify EMPSTAT from its labels; unrecognised: {unknown}")
    if len(c["in_lf"]) != 1 or len(c["out_lf"]) != 1:
        raise SystemExit("FAIL: cannot read LABFORCE's yes and no codes from its labels")
    return c


def arrival_bands(labels):
    """YRIMMIG code -> (first year, last year) of the band it stands for, from the value labels."""
    bands = {}
    for code, text in labels["YRIMMIG"].items():
        t = label_text(text)
        m = re.fullmatch(r"(\d{4})(?:-(\d{4}))?", t)
        if m:
            bands[int(code)] = (int(m.group(1)), int(m.group(2) or m.group(1)))
        elif re.fullmatch(r"\d{4} or earlier", t):
            bands[int(code)] = (0, int(t[:4]))          # open-ended, and decades before any survey here
        elif t != "niu":
            raise SystemExit(f"FAIL: YRIMMIG label {text!r} is not a year, a band of years or NIU")
    return bands


def recent_share(year, code, bands):
    """How much of each person's arrival band lies in the survey year or the
    RECENT_YEARS calendar years before it: 1 for a band wholly inside, 0 for
    one wholly before, and the fraction of its years inside for a band that
    straddles the cut-off. 0 where year of arrival is not in universe."""
    first = code.map({c: b[0] for c, b in bands.items()}).astype(float)
    last = np.minimum(code.map({c: b[1] for c, b in bands.items()}).astype(float), year)   # none runs past the survey
    inside = (last - np.maximum(first, year - RECENT_YEARS) + 1).clip(lower=0)
    return (inside / (last - first + 1)).fillna(0.0)


def check_split(split, unflagged):
    """The evidence for the 2014 correction, checked on every run."""
    print(f"  {SPLIT_YEAR} sample by HFLAG (records, unadjusted weight):")
    for (year, flag), r in split.iterrows():
        print(f"    {year} hflag={flag:g}: {int(r['records']):,} records, weights sum to {r['weight']:,.0f}")
    years = sorted({int(y) for y, _ in split.index})
    if years != [SPLIT_YEAR]:
        raise SystemExit(f"FAIL: HFLAG is filled in for {years}, expected only {SPLIT_YEAR}")
    if unflagged:
        raise SystemExit(f"FAIL: {unflagged} records of {SPLIT_YEAR} have no HFLAG")
    if len(split) != 2:
        raise SystemExit(f"FAIL: expected a 5/8 part and a 3/8 part in {SPLIT_YEAR}, found HFLAG values {list(split.index)}")
    a, b = split["weight"]
    if abs(a / b - 1) > SPLIT_TOLERANCE:
        raise SystemExit(f"FAIL: the two parts of {SPLIT_YEAR} sum to {a:,.0f} and {b:,.0f}; they are no longer each "
                         "weighted to the whole population, so the 5/8 and 3/8 correction would be wrong")


def check_cps(df):
    """Stop on a population series that jumps, or on recent arrivals that cannot be right."""
    step = df["population"].pct_change().abs()
    if (step > MAX_POP_STEP).any():
        bad = ", ".join(f"{y} ({df['population'][y] / 1e6:.1f}m, {step[y] * 100:.1f}% from {y - 1})" for y in df.index[step > MAX_POP_STEP])
        raise SystemExit(f"FAIL: total population moves more than {MAX_POP_STEP:.0%} from the year before in {bad}")
    if (df["recent_arrivals"] <= 0).any() or (df["recent_arrivals"] > df["foreign_born"]).any():
        raise SystemExit("FAIL: recent arrivals are zero or exceed the foreign-born in some year")
    if (df["n_recent"] < MIN_RECORDS).any() or (df["n"] < MIN_RECORDS).any():
        raise SystemExit(f"FAIL: a year of the CPS trend rests on fewer than {MIN_RECORDS} records")


def prime_age_table(sums, codes):
    """One row per year x nativity x sex from the sums by (year, foreign-born, sex)."""
    s = sums.reset_index()
    everyone = pd.Series(True, index=s.index)
    nativity = {"Foreign-born": s["fb"], "U.S.-born": ~s["fb"], "All": everyone}
    sex = {"All": everyone, "Men": s["sex"] == codes["male"], "Women": s["sex"] == codes["female"]}
    parts = []
    for nat in PRIME_NATIVITY:
        for sx in PRIME_SEX:
            t = s[nativity[nat] & sex[sx]].groupby("year")[PRIME_LEVELS + ["records"]].sum().reset_index()
            t.insert(1, "nativity", nat)
            t.insert(2, "sex", sx)
            parts.append(t)
    t = pd.concat(parts, ignore_index=True)
    t["pct_employed"] = (t["employed"] / t["population"] * 100).round(1)
    t["pct_in_labor_force"] = (t["labor_force"] / t["population"] * 100).round(1)
    t["pct_unemployed"] = (t["unemployed"] / t["labor_force"] * 100).round(1)
    # Immigrants' share of all prime-age employed people of the same sex.
    everyone = t.loc[t["nativity"] == "All", ["year", "sex", "employed"]].rename(columns={"employed": "_all"})
    t = t.merge(everyone, on=["year", "sex"], how="left", validate="many_to_one")
    t["share_of_employed"] = (t["employed"] / t["_all"] * 100).round(1).where(t["nativity"] == "Foreign-born")
    for col in PRIME_LEVELS:
        t[col] = t[col].round().astype("int64")
    t["records"] = t["records"].astype("int64")
    t["_n"], t["_s"] = t["nativity"].map(PRIME_NATIVITY.index), t["sex"].map(PRIME_SEX.index)
    t = t.sort_values(["year", "_n", "_s"]).reset_index(drop=True)
    return t[["year", "nativity", "sex"] + PRIME_LEVELS
             + ["pct_employed", "pct_in_labor_force", "pct_unemployed", "records", "share_of_employed"]]


def check_prime_age(t):
    if (t["records"] < MIN_RECORDS).any():
        raise SystemExit(f"FAIL: a row of the prime-age table rests on fewer than {MIN_RECORDS} records")
    if (t.groupby("year").size() != len(PRIME_NATIVITY) * len(PRIME_SEX)).any():
        raise SystemExit("FAIL: a year of the prime-age table lacks a nativity or sex row")
    if not t[["pct_employed", "pct_in_labor_force", "pct_unemployed"]].stack().between(0, 100).all():
        raise SystemExit("FAIL: a prime-age rate is outside 0-100")
    if ((t["employed"] + t["unemployed"] - t["labor_force"]).abs() > 1).any():
        raise SystemExit("FAIL: employed plus unemployed is not the labor force")
    for col in PRIME_LEVELS + ["records"]:
        slack = 0 if col == "records" else 1               # levels are rounded to whole people
        by_nat = t.pivot(index=["year", "sex"], columns="nativity", values=col)
        by_sex = t.pivot(index=["year", "nativity"], columns="sex", values=col)
        if ((by_nat["Foreign-born"] + by_nat["U.S.-born"] - by_nat["All"]).abs() > slack).any():
            raise SystemExit(f"FAIL: foreign-born plus U.S.-born {col} is not the total")
        if ((by_sex["Men"] + by_sex["Women"] - by_sex["All"]).abs() > slack).any():
            raise SystemExit(f"FAIL: men plus women {col} is not the total")
    rate = t[t["nativity"] == "All"].pivot(index="year", columns="sex", values="pct_employed")
    if (rate["Men"] <= rate["Women"]).any():
        raise SystemExit("FAIL: prime-age women's employment rate reaches men's, which has never happened")


def run_cps(path):
    """The immigrant population by year, and prime-age employment by nativity and sex.

    Immigrants are CITIZEN "naturalized citizen" or "not a citizen"; everyone
    else (born in the United States or its territories, or abroad to American
    parents) is U.S.-born.

    The prime-age table is the civilian population aged 25 to 54. Members of
    the armed forces (EMPSTAT "armed forces"; LABFORCE does not apply to them)
    are left out of every column, population included, as in the Bureau of
    Labor Statistics' rates. The only other not-in-universe code belongs to
    children, so no one of these ages has it; the run stops if a civilian of
    25 to 54 is neither employed, unemployed nor out of the labor force, or if
    EMPSTAT and LABFORCE disagree. Employed is EMPSTAT "at work" or "has job,
    not at work last week"; in the labor force is LABFORCE "yes".
    """
    print(f"reading {path.name} …")
    it = pd.read_stata(path, columns=CPS_COLS, chunksize=1_000_000, convert_categoricals=False, iterator=True)
    labels = it.value_labels()
    codes, bands = cps_codes(labels), arrival_bands(labels)
    arrival_codes = [int(c) for c in labels["YRIMMIG"]]       # the bands and "not in universe"
    parts, prime, splits = [], [], []
    count = {"no weight": 0, "unflagged": 0, "armed forces": 0, "unclassified": 0, "arrival code": 0}
    for ch in it:
        ch = ch[ch["asecflag"] == 1]
        count["no weight"] += int((~(ch["asecwt"] > 0)).sum())
        ch = ch[ch["asecwt"] > 0]                              # a zero weight stands for no one
        flagged = ch["hflag"].notna()
        splits.append(ch[flagged].groupby(["year", "hflag"])["asecwt"].agg(records="size", weight="sum"))
        count["unflagged"] += int(((ch["year"] == SPLIT_YEAR) & ~flagged).sum())
        # Each part of the 2014 sample is weighted to the whole population: scale them to add to it once.
        w = ch["asecwt"] * np.where(ch["hflag"] == codes["five_eighths"], 5 / 8,
                                    np.where(ch["hflag"] == codes["three_eighths"], 3 / 8, 1.0))
        fb = ch["citizen"].isin(list(CPS_FOREIGN_BORN))
        count["arrival code"] += int((fb & ~ch["yrimmig"].isin(arrival_codes)).sum())
        g = pd.DataFrame({"year": ch["year"], "w": w, "fb": fb,
                          "nat": fb & (ch["citizen"] == 4), "recent": recent_share(ch["year"], ch["yrimmig"], bands),
                          "region": np.where(fb, ch["bpl"].map(cps_region), "")})
        tot = g.groupby("year")["w"].sum().rename("population")
        s = g[g["fb"]].groupby("year").apply(lambda x: pd.Series({
            "foreign_born": x["w"].sum(), "naturalized": (x["w"] * x["nat"]).sum(),
            "recent_arrivals": (x["w"] * x["recent"]).sum(), "n": len(x),
            "n_recent": (x["recent"] > 0).sum()}), include_groups=False)
        reg = g[g["fb"]].groupby(["year", "region"])["w"].sum().unstack(fill_value=0)
        parts.append(pd.concat([tot, s, reg], axis=1))

        aged = ch["age"].between(*PRIME_AGE)
        armed = ch["empstat"].isin(list(codes["armed_forces"]))
        employed = ch["empstat"].isin(list(codes["employed"]))
        unemployed = ch["empstat"].isin(list(codes["unemployed"]))
        in_lf = ch["labforce"].isin(list(codes["in_lf"]))
        outside = ch["empstat"].isin(list(codes["not_in_lf"])) & ch["labforce"].isin(list(codes["out_lf"]))
        civ = aged & ~armed
        count["armed forces"] += int((aged & armed).sum())
        count["unclassified"] += int((civ & ~(((employed | unemployed) & in_lf) | outside)).sum())
        count["unclassified"] += int((civ & ~ch["sex"].isin([codes["male"], codes["female"]])).sum())
        p = pd.DataFrame({"year": ch["year"], "fb": fb, "sex": ch["sex"], "population": w, "labor_force": w * in_lf,
                          "employed": w * employed, "unemployed": w * unemployed, "records": 1})[civ]
        prime.append(p.groupby(["year", "fb", "sex"]).sum())

    check_split(pd.concat(splits).groupby(level=[0, 1]).sum(), count["unflagged"])
    if count["unclassified"]:
        raise SystemExit(f"FAIL: {count['unclassified']} civilians aged {PRIME_AGE[0]}-{PRIME_AGE[1]} have an employment "
                         "status, labor-force status or sex the labels do not account for")
    if count["arrival code"]:
        raise SystemExit(f"FAIL: {count['arrival code']} immigrants have a YRIMMIG code with no label")
    df = pd.concat(parts).groupby(level=0).sum()
    check_cps(df)
    out = pd.DataFrame({"year": df.index, "population": df["population"].round(),
                        "foreign_born": df["foreign_born"].round(), "naturalized": df["naturalized"].round(),
                        "recent_arrivals": df["recent_arrivals"].round(), "records": df["n"].astype(int)})
    for name in [r[2] for r in CPS_REGIONS] + ["Other or not specified"]:
        if name in df:
            out["born_" + name.lower().replace(" ", "_").replace(",", "")] = df[name].round()
    out["pct_foreign_born"] = (out["foreign_born"] / out["population"] * 100).round(2)
    prime_age = prime_age_table(pd.concat(prime).groupby(level=[0, 1, 2]).sum(), codes)
    check_prime_age(prime_age)
    print(f"  left out: {count['no weight']} records with no weight; from the prime-age table, "
          f"{count['armed forces']:,} armed-forces records")
    print(f"  CPS done: {out['year'].min()}-{out['year'].max()}")
    return out.reset_index(drop=True), prime_age


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    cps, prime_age = run_cps(find(CPS_FILE))
    groups, group_areas, group_names, top = run_acs(find(ACS_FILE))
    by_year = cps.set_index("year")                       # figures quoted in the README's notes
    other_1994 = by_year.loc[1994, "born_other_or_not_specified"]
    step_2001 = (by_year.loc[2001] / by_year.loc[2000] - 1) * 100
    groups.to_csv(OUT / "acs_groups.csv", index=False)
    group_areas.to_csv(OUT / "acs_group_areas.csv", index=False)
    cps.to_csv(OUT / "cps_annual.csv", index=False)
    prime_age.to_csv(OUT / "cps_prime_age.csv", index=False)
    (OUT / "README.md").write_text(f"""# Aggregates from IPUMS microdata

Produced by `tools/extract_microdata.py` on {date.today().isoformat()}. The microdata
stays in OneDrive and is never committed; only these aggregates are, as the IPUMS
terms of use allow for published statistics.

- `acs_groups.csv`: characteristics of immigrants by country of birth (groups with at
  least {MIN_GROUP_POP:,} residents nationally; state rows need {MIN_STATE_POP:,} residents and
  {MIN_RECORDS} records), with "All immigrants" and "U.S.-born" for comparison. Source:
  IPUMS USA, American Community Survey 2020–2024 five-year sample, person weights.
- `acs_group_areas.csv`: population of every profiled group by state, and of the
  {AREA_GROUPS} largest groups by metro area and PUMA (counts under {MIN_AREA_POP} omitted).
- `cps_annual.csv`: the foreign-born population by year, citizenship, recency of
  arrival and region of birth. Source: IPUMS CPS, March supplement (ASEC) 1994–2025.
- `cps_prime_age.csv`: employment of people aged {PRIME_AGE[0]} to {PRIME_AGE[1]}, one row per year,
  nativity (Foreign-born, U.S.-born, All) and sex (All, Men, Women). Same source.

Immigrants are the foreign-born excluding people born abroad to U.S.-citizen parents.
Medians are weighted. Full-time wage covers wage earners working 50+ weeks and 35+ hours.

## Education and age make-up in `acs_groups.csv`

The last eleven columns give the whole distribution, where the older `pct_bachelors`,
`pct_less_hs` and `pct_children` give one slice each. The five education shares add
to 100, and so do the six age shares (to within rounding, each figure being rounded
to 0.1).

Education, people 25 and older, from the detailed education code (EDUCD):

| column | meaning | EDUCD |
|---|---|---|
| `pct_edu_less_hs` | no high school diploma or GED (equals `pct_less_hs`) | below 62 |
| `pct_edu_hs` | high school diploma or GED and no college | 62–64 |
| `pct_edu_some_college` | some college without a degree, or an associate's degree | 65–100 |
| `pct_edu_bachelors` | bachelor's degree and no higher | 101–113 |
| `pct_edu_graduate` | master's, professional or doctoral degree | 114–116 |

`pct_edu_bachelors` plus `pct_edu_graduate` is the older `pct_bachelors`.

Age, everyone in the group, from age in completed years (AGE):

| column | meaning |
|---|---|
| `pct_age_0_17` | under 18 (equals `pct_children`) |
| `pct_age_18_29` | 18 to 29 |
| `pct_age_30_39` | 30 to 39 |
| `pct_age_40_49` | 40 to 49 |
| `pct_age_50_59` | 50 to 59 |
| `pct_age_60_plus` | 60 and over |

## Notes on the CPS tables

**2014.** The 2014 March supplement tested redesigned income questions on 3/8 of the
sample and kept the old questions for the other 5/8. IPUMS CPS carries both parts
(variable HFLAG) and weights each of them to the whole population, so adding the two
counts everyone twice: before this was corrected the 2014 row of `cps_annual.csv`
showed 627 million people. As IPUMS documents for using the full 2014 sample, the
weights of the 5/8 part are multiplied by 5/8 and those of the 3/8 part by 3/8. The
same correction is applied in `cps_prime_age.csv`.

**Recent arrivals.** `recent_arrivals` counts immigrants who came to live in the
United States in the survey year or the {RECENT_YEARS} calendar years before it. The CPS
records year of arrival in bands, mostly of two years. In odd survey years the bands
meet that cut-off exactly. In even survey years one band straddles it (for 2024, the
2018–2019 band) and half of it is counted, which assumes arrivals were spread evenly
over the two years; even-year figures are to that extent estimates.

**Birthplace in 1994 and 1995.** The 1994 file records no birthplace in Africa or
Oceania, so `born_africa` and `born_oceania` are zero that year and
{other_1994 / 1e6:.1f} million immigrants ({other_1994 / by_year.loc[1994, 'foreign_born'] * 100:.0f}%) are in `born_other_or_not_specified`; that
column is still {by_year.loc[1995, 'born_other_or_not_specified'] / 1e6:.1f} million in 1995. Region figures for those two years are not
comparable with later ones.

**A break in 2001.** The 2001 file has a much larger sample than the 2000 file, and
total population steps up {step_2001['population']:.1f}% in that one year, about twice the usual, which
points to new population controls. The foreign-born count rises {step_2001['foreign_born']:.0f}%. Read
2000 to 2001 as a break in the series, not as growth.

**Prime-age employment.** `cps_prime_age.csv` covers the civilian population aged
{PRIME_AGE[0]} to {PRIME_AGE[1]}. Members of the armed forces are left out of every column, as in the
Bureau of Labor Statistics' rates; no one else of these ages is outside the survey's
employment questions. Employed means at work, or with a job but not at work, in the
survey week (EMPSTAT); the labor force is the employed plus the unemployed (LABFORCE).
`pct_employed` is employed ÷ population, `pct_in_labor_force` is labor force ÷
population, `pct_unemployed` is unemployed ÷ labor force. `share_of_employed`, on
Foreign-born rows only, is immigrants' share of all employed people of that sex.
"U.S.-born" here is everyone who is not an immigrant as defined above, so it includes
people born in Puerto Rico and other U.S. territories and those born abroad to
American parents. The figures come from the March supplement, whose interviews run
from February to April, and are not seasonally adjusted, so they differ a little from
the monthly rates the Bureau of Labor Statistics publishes. `records` is the number of
survey records behind the row; every row has at least {MIN_RECORDS}.

Citations:
Steven Ruggles, Sarah Flood, Matthew Sobek, et al. IPUMS USA: Version 15.0 [dataset].
Minneapolis, MN: IPUMS, 2024. https://doi.org/10.18128/D010.V15.0
Sarah Flood, Miriam King, Renae Rodgers, et al. IPUMS CPS: Version 12.0 [dataset].
Minneapolis, MN: IPUMS, 2024. https://doi.org/10.18128/D030.V12.0

Groups profiled ({len(group_names)}): {", ".join(group_names)}
""", encoding="utf-8")
    print(f"wrote {len(groups)} group rows, {len(group_areas)} area rows, {len(cps)} CPS years, "
          f"{len(prime_age)} prime-age rows")
    return 0


if __name__ == "__main__":
    sys.exit(main())
