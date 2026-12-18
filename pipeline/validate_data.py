"""
STEP 3 — refuse to publish something broken.

This runs before every commit. If it raises, the workflow stops and the live
site keeps yesterday's good data instead of getting today's bad data.

Add your own checks as you learn what "wrong" looks like for your dataset.
"""
import json
import sys
from datetime import date

import pandas as pd

import acs
import categories
import visa_queue
from common import DATA, load_config

# The categories CBP has used since FY2020. A new one usually means CBP changed
# its file format; a person should look before it goes live.
KNOWN = {
    "agency": {"Border Patrol", "Field Operations"},
    "border": {"Southwest border", "Northern border", "Air, sea and other"},
    "demographic": {"Single adults", "Family units", "Unaccompanied children",
                    "Accompanied minors", "Not reported"},
    "encounter_type": {"Apprehensions", "Inadmissibles"},
}
COLUMNS = {
    "border_monthly.csv": ["month", "fiscal_year", "agency", "border", "demographic",
                           "nationality", "encounter_type", "encounters"],
    "border_sectors.csv": ["month", "fiscal_year", "agency", "border", "office",
                           "encounter_type", "encounters"],
    "border_annual.csv": ["fiscal_year", "series", "value", "partial"],
    "legal_annual.csv": ["year", "series", "value"],
    "legal_classes.csv": ["fiscal_year", "group", "class", "new_arrivals", "adjustments", "total"],
    "legal_countries.csv": ["fiscal_year", "country", "group", "class", "green_cards"],
    "legal_regions.csv": ["fiscal_year", "region", "group", "class", "green_cards"],
    "legal_nonimmigrants.csv": ["fiscal_year", "category", "visa", "code", "admissions"],
}
# DHS rounds every cell to the nearest 10, so a sum of N cells can differ from
# the printed total by up to 5*N. Allow that, or this share, whichever is more.
ROUNDING = 0.005


def months_between(first, last):
    return pd.period_range(first, last, freq="M").strftime("%Y-%m").tolist()


def close(a, b, tol=ROUNDING, cells=1):
    return abs(a - b) <= max(tol * abs(b), 5 * cells)


def load(problems):
    tables = {}
    for name, cols in COLUMNS.items():
        path = DATA / name
        if not path.exists():
            raise SystemExit(f"FAIL: data/{name} does not exist")
        df = pd.read_csv(path, keep_default_na=False)
        missing = [c for c in cols if c not in df.columns]
        if missing:
            problems.append(f"{name}: missing columns {missing}")
            continue
        if df.empty:
            problems.append(f"{name}: the dataset is empty")
            continue
        blank = df[cols].astype(str).eq("").any()
        if blank[[c for c in cols if c != "code"]].any():
            problems.append(f"{name}: some rows have blank values")
        value_col = cols[-1] if name != "border_annual.csv" else "value"
        if name == "legal_classes.csv":
            value_col = "total"
        if not pd.api.types.is_integer_dtype(df[value_col]) or (df[value_col] < 0).any():
            problems.append(f"{name}: {value_col} must be whole, non-negative numbers")
        tables[name] = df
    return tables


def check_border(t, cfg, meta, problems):
    df, sectors, annual = t["border_monthly.csv"], t["border_sectors.csv"], t["border_annual.csv"]
    for col, allowed in KNOWN.items():
        new = set(df[col].unique()) - allowed
        if new:
            problems.append(f"unfamiliar {col} values from CBP: {sorted(new)}")

    gaps = sorted(set(months_between(df["month"].min(), df["month"].max())) - set(df["month"]))
    if gaps:
        problems.append(f"months missing from the border series: {gaps}")

    # CBP posts mid-month for the month before. Much older than that and the
    # page scrape has probably latched onto the wrong file.
    latest = pd.Period(df["month"].max(), freq="M")
    age = (pd.Period(date.today(), freq="M") - latest).n
    if age > cfg["max_months_stale"]:
        problems.append(f"latest border month is {latest}, {age} months old — "
                        "CBP may have moved or renamed its files")

    # No month should collapse to near zero; that is a truncated file.
    monthly = df.groupby("month")["encounters"].sum()
    tiny = monthly[monthly < monthly.median() * 0.05]
    if not tiny.empty:
        problems.append(f"implausibly small monthly totals: {tiny.to_dict()}")

    # The monthly and sector tables are cuts of the same data.
    diff = monthly.sub(sectors.groupby("month")["encounters"].sum(), fill_value=0)
    if (diff != 0).any():
        problems.append(f"sector totals disagree with the monthly table in {list(diff[diff != 0].index)}")

    # Before the CSV era, only Border Patrol apprehensions exist, and they must
    # carry the "Not reported" placeholders; after it, nothing should.
    first_csv = pd.Period(meta["detail_from_month"], freq="M")
    early = df[df["month"].map(lambda m: pd.Period(m, freq="M") < first_csv)]
    if not early.empty and (early["agency"].ne("Border Patrol").any()
                            or early["nationality"].ne("Not reported").any()):
        problems.append("historical months contain agencies or nationalities they cannot have")
    late = df[df["month"].map(lambda m: pd.Period(m, freq="M") >= first_csv)]
    if late["nationality"].eq("Not reported").any():
        problems.append("CSV-era months contain 'Not reported' nationalities")
    if "Title 42 expulsions" in set(df["encounter_type"]):
        problems.append("Title 42 expulsions are present but should be excluded")

    # Annual series: continuous, and the CSV years must agree with the monthly table.
    for series, g in annual.groupby("series"):
        years = sorted(g["fiscal_year"])
        if years != list(range(years[0], years[-1] + 1)):
            problems.append(f"annual series {series!r} has gaps")
    bp_monthly = df[(df["agency"] == "Border Patrol") & (df["encounter_type"] == "Apprehensions")] \
        .groupby("fiscal_year")["encounters"].sum()
    bp_annual = annual[annual["series"] == "Border Patrol apprehensions"].set_index("fiscal_year")["value"]
    for fy, v in bp_annual.items():
        if fy in bp_monthly.index and fy >= cfg["first_fiscal_year"] and v != bp_monthly[fy]:
            problems.append(f"FY{fy} annual apprehensions {v:,} != monthly sum {bp_monthly[fy]:,}")
    if annual["partial"].sum() > 2:
        problems.append("more than one fiscal year is flagged partial")

    # Where CBP's old and new files cover the same fiscal year, they should
    # agree. Small revisions are normal; large gaps mean a format change.
    for fy, c in meta.get("overlap_check", {}).items():
        if c["archive"] and not close(c["latest"], c["archive"], 0.02):
            problems.append(f"FY{fy} totals differ between CBP files: "
                            f"archive {c['archive']:,} vs latest {c['latest']:,}")


def check_legal(t, cfg, meta, problems):
    annual, classes = t["legal_annual.csv"], t["legal_classes.csv"]
    countries, regions, nonimm = t["legal_countries.csv"], t["legal_regions.csv"], t["legal_nonimmigrants.csv"]
    printed = meta["printed"]

    # Every series continuous from its first year to the latest edition.
    latest = meta["latest_fiscal_year"]
    for series, g in annual.groupby("series"):
        years = sorted(g["year"])
        if years != list(range(years[0], years[-1] + 1)):
            problems.append(f"legal series {series!r} has gaps")
        if years[-1] != latest:
            problems.append(f"legal series {series!r} ends in {years[-1]}, not {latest}")
    if date.today().year - latest > cfg["max_years_stale"]:
        problems.append(f"latest Yearbook edition is FY{latest} — DHS may have moved its files")

    # Classes: one row per class and year, each class in one group, and the
    # same classes every year. A class missing from some years, or doubled,
    # means two Yearbook rows were filed under one name (the group totals
    # below allow 0.5 percent, which is enough to hide a small class).
    if classes.duplicated(["fiscal_year", "class"]).any():
        problems.append("legal_classes.csv repeats a class within a fiscal year")
    if (classes.groupby("class")["group"].nunique() > 1).any():
        problems.append("legal_classes.csv files one class under two groups")
    every = set(classes["class"])
    for fy, g in classes.groupby("fiscal_year"):
        if set(g["class"]) != every:
            problems.append(f"FY{fy}: classes missing from legal_classes.csv: {sorted(every - set(g['class']))}")
    if "Children born abroad to residents" not in every:
        problems.append("legal_classes.csv has no 'Children born abroad to residents' class; "
                        "it was once filed under the children of citizens")

    # Classes: leaves add up to the Yearbook's printed group and grand totals.
    for (fy, group), g in classes.groupby(["fiscal_year", "group"]):
        for section, col in (("TOTAL", "total"), ("ADJUSTMENTS OF STATUS", "adjustments"),
                             ("NEW ARRIVALS", "new_arrivals")):
            want = printed["classes"]["groups"].get(f"{section}|{group}|{fy}")
            if want is not None and not close(g[col].sum(), want, cells=len(g)):
                problems.append(f"FY{fy} {group} {col}: classes sum to {g[col].sum():,}, "
                                f"Yearbook prints {want:,}")
    for fy, g in classes.groupby("fiscal_year"):
        want = printed["classes"]["totals"][str(fy)]
        if not close(g["total"].sum(), want, cells=len(g)):
            problems.append(f"FY{fy}: classes sum to {g['total'].sum():,}, Yearbook total is {want:,}")
        if not close(g["new_arrivals"].sum() + g["adjustments"].sum(), g["total"].sum(), cells=2 * len(g)):
            problems.append(f"FY{fy}: new arrivals + adjustments != total")
        lpr = annual[(annual["series"].str.startswith("Green cards")) & (annual["year"] == fy)]["value"]
        if len(lpr) and lpr.iloc[0] != want:
            problems.append(f"FY{fy}: Table 1 and Table 6 totals disagree ({lpr.iloc[0]:,} vs {want:,})")

    # Countries: each class adds up to its sheet's printed total; the residual
    # line is never negative and, where Table 6 exists, matches its
    # refugee/asylee/other classes.
    residual_name = "Refugees, asylees and other"
    table6 = classes.set_index(["fiscal_year", "class"])["total"]
    for (fy, cls), g in countries[countries["group"] != residual_name].groupby(["fiscal_year", "class"]):
        want = printed["country_classes"].get(f"{cls}|{fy}")
        total = g["green_cards"].sum()
        if want is None:
            problems.append(f"no printed total for {cls} in {fy}")
        elif not any(close(total, v, cells=len(g)) for v in want.values() if v is not None):
            problems.append(f"FY{fy} {cls}: countries sum to {total:,}, sheet prints {want}")
        # The Yearbook's class table is an independent cut of the same data.
        if (fy, cls) in table6.index and not close(total, table6[(fy, cls)], cells=len(g)):
            problems.append(f"FY{fy} {cls}: countries sum to {total:,}, Yearbook Table 6 says {table6[(fy, cls)]:,}")
    if (countries["green_cards"] < 0).any() or (regions["green_cards"] < 0).any():
        problems.append("a country or region row has a negative number of green cards")
    residual = countries[countries["group"] == residual_name].groupby("fiscal_year")["green_cards"].sum()
    check_broad_classes(countries, regions, residual_name, problems)
    for fy, g in classes.groupby("fiscal_year"):
        want = g[g["group"].isin(["Refugees and asylees", "Other classes"])]["total"].sum()
        if fy in residual.index and not close(residual[fy], want, 0.02):
            problems.append(f"FY{fy}: residual {residual[fy]:,} vs Table 6 refugees/asylees/other {want:,}")
    if set(regions["fiscal_year"]) != set(countries["fiscal_year"]):
        problems.append("region and country tables cover different years")
    if countries["country"].str.contains(r"\d").any():
        problems.append("country names still carry footnote digits")

    # Nonimmigrants: visa classes add up to their category, categories to the I-94 total.
    for (fy, cat), g in nonimm.groupby(["fiscal_year", "category"]):
        want = printed["nonimmigrants"].get(f"{cat}|{fy}")
        if want is not None and not close(g["admissions"].sum(), want, 0.01, cells=len(g)):
            problems.append(f"FY{fy} {cat}: visas sum to {g['admissions'].sum():,}, Yearbook prints {want:,}")
    for fy, g in nonimm.groupby("fiscal_year"):
        want = printed["nonimmigrants"].get(f"Total I-94 admissions|{fy}")
        if want and not close(g["admissions"].sum(), want, 0.01, cells=len(g)):
            problems.append(f"FY{fy}: visa classes sum to {g['admissions'].sum():,}, I-94 total is {want:,}")


def check_broad_classes(countries, regions, residual_name, problems):
    """
    Refugees, asylees and the other classes by country come from the Yearbook's
    Table 10 (data/history/green_cards_by_country_broad_class.csv). The table
    withholds small cells, so countries may add to a little less than its
    printed total, never to more; regions are never withheld.
    """
    path = DATA / "history" / "green_cards_by_country_broad_class.csv"
    if not path.exists():
        problems.append("history/green_cards_by_country_broad_class.csv is missing (tools/extract_lpr_by_country_class.py writes it)")
        return
    broad = pd.read_csv(path)
    printed = broad[(broad["section"] == "REGION") & (broad["name"] == "Total")].set_index("fiscal_year")
    mine = countries[countries["group"] == residual_name]
    not_named = "Not broken out by country"
    # the least share of each column that named countries have ever held: Table 10 withheld
    # 1.1% of refugees and asylees at most, and 12% of the other classes (fiscal 2010)
    floor = {"Refugees and asylees": ("refugees_and_asylees", 0.97), "Other classes": ("other", 0.85)}
    for fy in sorted(set(mine["fiscal_year"])):
        g = mine[mine["fiscal_year"] == fy]
        if fy not in printed.index:
            if set(g["class"]) != {not_named}:
                problems.append(f"FY{fy}: refugee and other classes are broken out by country but Table 10 has no such year")
            continue
        for cls, (col, least) in floor.items():
            want = printed.loc[fy, col]
            got = g[g["class"] == cls]["green_cards"].sum()
            cells = max(int((g["class"] == cls).sum()), 1)
            if got > want + 5 * cells:
                problems.append(f"FY{fy} {cls}: countries add to {got:,}, more than Table 10's total of {want:,.0f}")
            if got < least * want:
                problems.append(f"FY{fy} {cls}: countries add to {got:,}, under {least:.0%} of Table 10's total of {want:,.0f}")
            r = regions[(regions["fiscal_year"] == fy) & (regions["class"] == cls)]["green_cards"].sum()
            if not close(r, want, cells=8):
                problems.append(f"FY{fy} {cls}: regions add to {r:,}, Table 10 prints {want:,.0f}")
        left = g[g["class"] == not_named]["green_cards"].sum()
        if left > 0.03 * g["green_cards"].sum():
            problems.append(f"FY{fy}: {left:,} refugees, asylees and others have no country, more than 3% of the group")
    if mine.duplicated(["fiscal_year", "country", "class"]).any():
        problems.append("a country appears twice in one year under the refugee and other classes")


def check_acs(cfg, problems):
    path = DATA / "acs_areas.csv"
    if not path.exists():
        problems.append("data/acs_areas.csv does not exist")
        return
    df = pd.read_csv(path, dtype={"code": str, "state": str})
    missing = [c for c in ["level", "code", "population", "foreign_born", "vintage"] + acs.MEASURE_KEYS
               if c not in df.columns]
    if missing:
        problems.append(f"acs_areas.csv: missing columns {missing}")
        return
    if (df["vintage"] != cfg["vintage"]).any():
        problems.append(f"acs_areas.csv holds a different vintage than config ({cfg['vintage']})")
    # Roughly 52 states, 900+ metro/micro areas, 2,400+ PUMAs; far fewer
    # means a truncated download.
    for level, least in (("state", 51), ("metro", 800), ("puma", 2300)):
        n = int((df["level"] == level).sum())
        if n < least:
            problems.append(f"acs_areas.csv: only {n} {level} rows (expected at least {least})")
    if (df["level"] == "us").sum() != 1:
        problems.append("acs_areas.csv: the national row is missing or duplicated")
    if df["code"].duplicated().any():
        problems.append("acs_areas.csv: duplicate area codes")
    pct = df[[k for k in acs.MEASURE_KEYS if k.startswith("pct_")]].stack()
    if ((pct < 0) | (pct > 100)).any():
        problems.append("acs_areas.csv: a percentage is outside 0-100")
    # A line missing from a table leaves its measure blank everywhere, and
    # the checks below would then have nothing to object to.
    nation = df[df["level"] == "us"]
    blank = [k for k in acs.MEASURE_KEYS if nation[k].isna().any()]
    if blank:
        problems.append(f"acs_areas.csv: the nation has no value for {blank}")
    # pct_bachelors is "bachelor's or higher", so it and the three lower
    # levels make the whole; pct_graduate is a part of it. Every share is
    # rounded to two places, hence the small allowance.
    edu = df[["pct_less_hs", "pct_hs_only", "pct_some_college", "pct_bachelors"]].dropna()
    if ((edu.sum(axis=1) - 100).abs() > 0.05).any():
        problems.append("acs_areas.csv: the education shares do not sum to 100 somewhere")
    if (df["pct_graduate"] > df["pct_bachelors"]).any():
        problems.append("acs_areas.csv: graduate degrees exceed bachelor's-or-higher somewhere")
    # The six age bands split an area's immigrants with no one left over, so
    # an area has all six or none, and they sum to 100 (each is rounded to two
    # places, hence the allowance). The 0-100 check above matters most for
    # "18 to 29": it is one table's count less another's, the only share that
    # could fall below zero.
    bands = ["pct_under_18", "pct_18_to_29", "pct_30_to_39", "pct_40_to_49", "pct_50_to_59", "pct_60_plus"]
    have = df[bands].notna().sum(axis=1)
    if ((have > 0) & (have < len(bands))).any():
        problems.append("acs_areas.csv: an area has some of the six age shares but not all of them")
    ages = df[bands].dropna()
    if ((ages.sum(axis=1) - 100).abs() > 0.05).any():
        problems.append("acs_areas.csv: the age shares do not sum to 100 somewhere")
    # The median age comes from a different table (B06002), so it tests the
    # bands: no more than half of an area's immigrants can be younger than an
    # age at or below their median, and no fewer than half younger than an age
    # above it. Bands built from the wrong lines still sum to 100 but fail
    # this. The Census rounds the median to a tenth of a year; the widest gap
    # in the 2024 file is half a point, and 2 points are allowed.
    both = df[bands + ["median_age"]].dropna()
    younger = both[bands].cumsum(axis=1)
    for band, age in zip(bands, (18, 30, 40, 50, 60)):
        past = both["median_age"] >= age
        if ((younger[band] > 52) & past).any() or ((younger[band] < 48) & ~past).any():
            problems.append(f"acs_areas.csv: the age shares and the median age disagree about age {age} somewhere")
    median_age = df["median_age"].dropna()
    if ((median_age < 15) | (median_age > 80)).any():
        problems.append("acs_areas.csv: a median age of immigrants is outside 15-80")
    if (df["foreign_born"] > df["population"]).any():
        problems.append("acs_areas.csv: foreign-born exceeds population somewhere")
    if df.loc[df["level"] != "us", "pct_foreign_born"].isna().mean() > 0.02:
        problems.append("acs_areas.csv: too many areas have no immigrant share")
    us = df[df["level"] == "us"]["foreign_born"].sum()
    states = df[df["level"] == "state"]["foreign_born"].sum()
    if us and abs(states - us) / us > 0.005:
        problems.append(f"acs_areas.csv: states' foreign-born sum to {states:,.0f}, nation says {us:,.0f}")


MICRO = DATA / "microdata"
HISTORY = DATA / "history"
GROUP_MEASURES = ["pct_naturalized", "pct_recent", "pct_female", "pct_children", "pct_bachelors", "pct_less_hs",
                  "pct_limited_english", "pct_employed", "pct_in_labor_force", "pct_homeowner", "pct_insured",
                  "pct_medicaid", "median_age", "median_income", "median_fulltime_wage", "median_years_in_us"]


def check_microdata(problems):
    """The committed aggregates from IPUMS microdata (tools/extract_microdata.py)."""
    for name in ("acs_groups.csv", "acs_group_areas.csv", "cps_annual.csv"):
        if not (MICRO / name).exists():
            problems.append(f"data/microdata/{name} does not exist")
            return
    g = pd.read_csv(MICRO / "acs_groups.csv", dtype={"code": str})
    need = ["level", "code", "group", "region", "n", "population", "pct_of_immigrants"] + GROUP_MEASURES
    missing = [c for c in need if c not in g.columns]
    if missing:
        problems.append(f"acs_groups.csv: missing columns {missing}")
        return
    us = g[g["level"] == "us"]
    if us["group"].duplicated().any():
        problems.append("acs_groups.csv: duplicate national groups")
    for must in ("All immigrants", "U.S.-born"):
        if must not in set(us["group"]):
            problems.append(f"acs_groups.csv: no national row for {must!r}")
    if (us["group"].nunique() - 2) < 100:
        problems.append(f"acs_groups.csv: only {us['group'].nunique() - 2} country groups")
    pct = g[[c for c in GROUP_MEASURES if c.startswith("pct_")] + ["pct_of_immigrants"]].stack()
    if ((pct < 0) | (pct > 100)).any():
        problems.append("acs_groups.csv: a percentage is outside 0-100")
    if (g["n"] < 100).any():
        problems.append("acs_groups.csv: a row rests on fewer than 100 records")
    total = us.loc[us["group"] == "All immigrants", "population"].sum()
    countries = us[~us["group"].isin(["All immigrants", "U.S.-born"])]["population"].sum()
    if not 0.9 * total <= countries <= total * 1.001:
        problems.append(f"acs_groups.csv: country groups sum to {countries:,.0f} vs {total:,.0f} immigrants")

    a = pd.read_csv(MICRO / "acs_group_areas.csv", dtype={"code": str})
    if a[a["level"] == "puma"]["code"].nunique() < 2300 or a[a["level"] == "state"]["code"].nunique() < 51:
        problems.append("acs_group_areas.csv: too few areas")
    if (a["pct_of_residents"].dropna() > 100).any() or (a["pct_of_immigrants"].dropna() > 100.5).any():
        problems.append("acs_group_areas.csv: a share exceeds 100%")

    c = pd.read_csv(MICRO / "cps_annual.csv")
    years = sorted(c["year"])
    if years != list(range(years[0], years[-1] + 1)):
        problems.append("cps_annual.csv: years are not continuous")
    if years[-1] < 2024:
        problems.append(f"cps_annual.csv: ends in {years[-1]}")
    if ((c["foreign_born"] > c["population"]) | (c["naturalized"] > c["foreign_born"])).any():
        problems.append("cps_annual.csv: components exceed their totals")
    if not c["pct_foreign_born"].between(5, 25).all():
        problems.append("cps_annual.csv: implausible foreign-born share")
    # A year counted twice once showed 80 million immigrants. The largest real step is 2001,
    # when new population controls lifted the total 2% and the foreign-born count 12%.
    c = c.sort_values("year")
    for col, limit in (("population", 0.03), ("foreign_born", 0.2), ("naturalized", 0.2), ("recent_arrivals", 0.35)):
        move = c[col].pct_change().abs()
        bad = [int(y) for y in c.loc[move > limit, "year"]]
        if bad:
            problems.append(f"cps_annual.csv: {col} moves more than {limit:.0%} in a year in {bad}; "
                            "that is a weighting error, not real change")

    edu = ["pct_edu_less_hs", "pct_edu_hs", "pct_edu_some_college", "pct_edu_bachelors", "pct_edu_graduate"]
    age = ["pct_age_0_17", "pct_age_18_29", "pct_age_30_39", "pct_age_40_49", "pct_age_50_59", "pct_age_60_plus"]
    if set(edu + age) - set(g.columns):
        problems.append(f"acs_groups.csv: missing columns {sorted(set(edu + age) - set(g.columns))}")
    else:
        for label, cols in (("education", edu), ("age", age)):
            full = g.dropna(subset=cols)
            if ((full[cols].sum(axis=1) - 100).abs() > 0.3).any():
                problems.append(f"acs_groups.csv: the {label} shares of a group do not add up to 100%")
        if not (g["pct_age_0_17"] == g["pct_children"]).all():      # the same share under two names
            problems.append("acs_groups.csv: pct_age_0_17 differs from pct_children in some row")
        both = g.dropna(subset=["pct_bachelors", "pct_edu_bachelors", "pct_edu_graduate"])
        if ((both["pct_edu_bachelors"] + both["pct_edu_graduate"] - both["pct_bachelors"]).abs() > 0.2).any():
            problems.append("acs_groups.csv: bachelor's-only plus graduate does not equal bachelor's or higher")

    path = MICRO / "cps_prime_age.csv"
    if not path.exists():
        problems.append("data/microdata/cps_prime_age.csv does not exist")
        return
    p = pd.read_csv(path)
    cells = p.groupby("year").size()
    if (cells != 9).any() or p.duplicated(["year", "nativity", "sex"]).any():
        problems.append("cps_prime_age.csv: a year lacks one of its nine nativity-by-sex rows, or repeats one")
        return
    if sorted(p["year"].unique()) != years:
        problems.append("cps_prime_age.csv: years differ from cps_annual.csv")
    if (p["records"] < 100).any():
        problems.append("cps_prime_age.csv: a row rests on fewer than 100 records")
    if not (p["pct_employed"].between(40, 97).all() and p["pct_in_labor_force"].between(45, 99).all()
            and p["pct_unemployed"].between(0.5, 20).all()):
        problems.append("cps_prime_age.csv: an employment, participation or unemployment rate is implausible")
    if ((p["employed"] + p["unemployed"] - p["labor_force"]).abs() > 2).any() or (p["labor_force"] > p["population"]).any():
        problems.append("cps_prime_age.csv: employed plus unemployed is not the labor force, or it exceeds the population")
    wide = p.pivot(index=["year", "sex"], columns="nativity", values="employed")
    if ((wide["Foreign-born"] + wide["U.S.-born"] - wide["All"]).abs() > 3).any():
        problems.append("cps_prime_age.csv: foreign-born and U.S.-born do not add up to everyone")
    by_sex = p.pivot(index=["year", "nativity"], columns="sex", values="employed")
    if ((by_sex["Men"] + by_sex["Women"] - by_sex["All"]).abs() > 3).any():
        problems.append("cps_prime_age.csv: men and women do not add up to everyone")
    fb = p[p["nativity"] == "Foreign-born"]
    if not fb["share_of_employed"].between(3, 40).all():
        problems.append("cps_prime_age.csv: immigrants' share of the employed is implausible")
    for (nativity, sex), s in p.sort_values("year").groupby(["nativity", "sex"]):
        if (s["population"].pct_change().abs() > 0.2).any():
            problems.append(f"cps_prime_age.csv: {nativity} {sex.lower()} population moves more than 20% in a year")


def check_lines(cfg, problems):
    """The green-card line tables in data/history and the wait estimate built from them."""
    v = cfg["visa_limits"]
    for kind in ("family", "employment"):
        if sum(v[kind].values()) != v[f"{kind}_total"]:
            problems.append(f"config visa_limits: {kind} categories sum to {sum(v[kind].values()):,}, "
                            f"not the {v[f'{kind}_total']:,} total")
    if not 0 < v["per_country_share"] < 0.2:
        problems.append("config visa_limits: per_country_share is not a small fraction")

    # USCIS's count: the listed countries cannot exceed the all-country figure, and a
    # category that vanished from the newest report means the layout changed.
    waiting = visa_queue.awaiting()
    for kind, g in waiting.groupby("kind"):
        newest = g[g["as_of"] == g["as_of"].max()]
        total = newest[newest["country"] == "All countries"].set_index("category")["petitions"]
        parts = newest[newest["country"] != "All countries"].groupby("category")["petitions"].sum()
        for cat in parts.index:
            if cat in total.index and pd.notna(total[cat]) and parts[cat] > total[cat] + 5:
                problems.append(f"awaiting visa, {kind} {cat}: countries sum to {parts[cat]:,.0f}, "
                                f"more than the {total[cat]:,.0f} printed for all countries")
    if (waiting["petitions"].dropna() < 0).any():
        problems.append("uscis_petitions_awaiting_visa.csv has a negative count")

    per, _ = visa_queue.people_per_petition()
    odd = {k: round(x, 2) for k, x in per.items() if not 1 <= x <= 4}
    if odd:
        problems.append(f"people per petition outside 1 to 4: {odd}")

    # Table V: a year's employment and family numbers stay near the limits. Far off
    # means a column was misread, which would bend every "recent pace" estimate.
    used = visa_queue.visas_used()
    year = max(used.index.get_level_values(0))
    for kind in ("family", "employment"):
        cats = [k for k in v[kind]]
        n = sum(int(used.loc[(year, k)].sum()) for k in cats if (year, k) in used.index)
        if not 0.5 * v[f"{kind}_total"] <= n <= 2.2 * v[f"{kind}_total"]:
            problems.append(f"visa_numbers_used.csv FY{year}: {n:,} {kind} visas against a limit of "
                            f"{v[f'{kind}_total']:,}")

    try:
        payload, stats, table = visa_queue.outlook(cfg)
    except (ValueError, KeyError) as e:
        problems.append(f"green-card wait estimate could not be computed: {e}")
        return
    if len(table) != len(visa_queue.CATS) * len(visa_queue.AREAS):
        problems.append(f"wait estimates: {len(table)} lines, expected {len(visa_queue.CATS) * len(visa_queue.AREAS)}")
    for cat, areas in payload["wait"].items():
        for area, w in areas.items():
            if not 0 <= w["low"] <= w["high"] < 2000:
                problems.append(f"wait estimate for {cat} {area} is out of range: {w['low']} to {w['high']}")
            if payload["cap"][cat][area] <= 0:
                problems.append(f"no green cards a year for {cat} {area}")
    for cat in payload["cap"]:
        # the lines of one category share out exactly its limit (the joined third-preference line aside)
        own = payload["own"][cat]
        shared_out = sum(payload["cap"][cat][a] for a in own if a not in payload["joined"] or cat not in ("EB3", "EW"))
        common = [a for a, _ in visa_queue.AREAS if a not in own]
        if common and cat not in ("EB3", "EW"):
            if shared_out + payload["cap"][cat][common[0]] != payload["limit"][cat]:
                problems.append(f"{cat}: the lines' yearly green cards do not add up to its limit")


def check_juveniles(problems):
    """Special immigrant juveniles, which the work figures leave out (tools/extract_sij_green_cards.py)."""
    path = HISTORY / "green_cards_special_immigrant_juveniles.csv"
    if not path.exists():
        problems.append("data/history/green_cards_special_immigrant_juveniles.csv does not exist")
        return
    j = pd.read_csv(path)
    name = path.name
    years = j["fiscal_year"].tolist()
    if years != list(range(years[0], years[-1] + 1)):
        problems.append(f"{name}: years are repeated or not continuous")
        return
    if ((j["sij_green_cards"] <= 0) | (j["sij_green_cards"] > j["eb4_total"])).any():
        problems.append(f"{name}: a year has no juveniles, or more juveniles than EB-4 green cards")
    long = pd.read_csv(HISTORY / "green_cards_by_class_long.csv")
    eb4 = long[long["class"] == "EB-4 special immigrants"].set_index("fiscal_year")["total"]
    # A newer yearbook without its juvenile line would put those children back among the workers.
    if years[-1] != int(long["fiscal_year"].max()):
        problems.append(f"{name}: ends in FY{years[-1]}, but green cards by class run to FY{int(long['fiscal_year'].max())}; "
                        "rerun tools/extract_sij_green_cards.py")
    for _, r in j.iterrows():
        y = int(r["fiscal_year"])
        if y not in eb4.index:
            problems.append(f"{name}: FY{y} is not in green_cards_by_class_long.csv")
            continue
        if r["sij_green_cards"] > eb4[y]:
            problems.append(f"{name}: FY{y} has {r['sij_green_cards']:,.0f} juveniles against {eb4[y]:,.0f} EB-4 green cards")
        # The two files read different editions, so small restatements are expected. FY2007-2009 are
        # larger because that edition printed Iraqi and Afghan special immigrants under EB-4; the note says so.
        gap, restated = r["eb4_total"] - eb4[y], "Iraqi" in str(r["note"])
        if not (0 < gap < 4000 if restated else abs(gap) <= 250):
            problems.append(f"{name}: FY{y} EB-4 total {r['eb4_total']:,.0f} is {gap:+,.0f} from the "
                            f"{eb4[y]:,.0f} in green_cards_by_class_long.csv")


def check_labor_queue(problems):
    """Labor certification by month, the printed pending counts and prevailing wage times."""
    names = ("perm_by_month.csv", "perm_pending_reported.csv", "prevailing_wage_by_year.csv", "perm_by_year.csv")
    missing = [n for n in names if not (HISTORY / n).exists()]
    if missing:
        problems.append(f"data/history lacks {missing}")
        return
    m = pd.read_csv(HISTORY / "perm_by_month.csv")
    months = pd.period_range(m["month"].min(), m["month"].max(), freq="M").astype(str).tolist()
    if m["month"].tolist() != months:
        problems.append("perm_by_month.csv: months are repeated, out of order or not continuous")
        return
    counts = ["received", "certified", "denied", "withdrawn", "pending_month_end"]
    if (m[counts].fillna(0) < 0).any().any():
        problems.append("perm_by_month.csv: a count is negative")
    days = m["median_days_certified"].dropna()
    if not days.between(20, 1500).all():
        problems.append("perm_by_month.csv: a median time to approval is outside 20 to 1,500 days")
    if not (m["pending_complete"] == 1).any():
        problems.append("perm_by_month.csv: no month has a complete count of applications waiting")
    # the months of a fiscal year add up to the yearly file (a handful of decisions are dated outside their file's year)
    fy = m["month"].str[:4].astype(int) + (m["month"].str[5:7].astype(int) >= 10)
    by_year = m.groupby(fy)[["certified", "denied", "withdrawn"]].sum()
    yearly = pd.read_csv(HISTORY / "perm_by_year.csv").set_index("fiscal_year")
    full = [y for y in by_year.index if y in yearly.index and (fy == y).sum() == 12]
    for y in full:
        gap = (by_year.loc[y] - yearly.loc[y, ["certified", "denied", "withdrawn"]]).abs().sum()
        if gap > 10:
            problems.append(f"perm_by_month.csv: FY{y} decisions differ from perm_by_year.csv by {gap:,.0f}")
    # the count from the case files against the count the department printed
    r = pd.read_csv(HISTORY / "perm_pending_reported.csv")
    r = r[r["stage"].isna() & r["pending"].notna()]
    if r.empty or (r["pending"] <= 0).any():
        problems.append("perm_pending_reported.csv: no totals, or a total that is not positive")
        return
    end = r[r["as_of"].str.endswith("-09-30")].drop_duplicates("as_of", keep="last")
    years = end["as_of"].str[:4].astype(int).tolist()
    if years != list(range(years[0], years[-1] + 1)):
        problems.append("perm_pending_reported.csv: a fiscal year-end count is missing")
    both = end.assign(month=end["as_of"].str[:7]).merge(m[m["pending_complete"] == 1], on="month")
    # the 2010-2016 reports give the processing center's own count, which runs lower than the case files
    both = both[both["as_of"] >= "2017"]
    if len(both) < 3:
        problems.append("perm_by_month.csv: fewer than three months can be compared with the printed pending counts")
    off = both[(both["pending_month_end"] / both["pending"] - 1).abs() > 0.03]
    for x in off.itertuples():
        problems.append(f"perm_by_month.csv: {x.pending_month_end:,.0f} waiting on {x.as_of} against the "
                        f"{x.pending:,.0f} the department printed")

    w = pd.read_csv(HISTORY / "prevailing_wage_by_year.csv")
    years = w["fiscal_year"].tolist()
    if years != list(range(years[0], years[-1] + 1)):
        problems.append("prevailing_wage_by_year.csv: years are repeated or not continuous")
    if (w["determinations"] <= 0).any():
        problems.append("prevailing_wage_by_year.csv: a year has no determinations")
    timed = w.dropna(subset=["median_days"])
    if timed.empty or pd.isna(w["median_days"].iloc[-1]):
        problems.append("prevailing_wage_by_year.csv: the latest year has no processing time")
    if not (timed["median_days"].between(5, 600).all()
            and (timed["p25_days"] <= timed["median_days"]).all() and (timed["median_days"] <= timed["p75_days"]).all()):
        problems.append("prevailing_wage_by_year.csv: a median is implausible or outside its quartiles")


def check_categories(cfg, problems):
    """The detailed class table, the Cuban Adjustment Act file and the four ways to a green card built from them."""
    name = "green_cards_detailed_classes.csv"
    d = pd.read_csv(HISTORY / name)
    years = sorted(d["fiscal_year"].unique())
    if years != list(range(years[0], years[-1] + 1)) or years[0] > 1996:
        problems.append(f"{name}: a fiscal year from 1996 on is missing")
    ref = d[d["level"] == "reference"]
    if (ref.groupby("fiscal_year").size() != 4).any():
        problems.append(f"{name}: a year does not have its four reference rows")
    lines = d[d["level"] == "line"]
    if lines["class_name"].isna().any() or not set(lines["suggested_group"]) <= set(categories.GROUPS):
        problems.append(f"{name}: a line has no class name or a group outside {categories.GROUPS}")
    # "D" marks a row where DHS withheld a cell: the total, or one of its two columns
    if ((d["withheld"] == "D") & d[["total", "adjustments", "new_arrivals"]].notna().all(axis=1)).any():
        problems.append(f"{name}: a row is marked withheld but every one of its cells carries a figure")
    both = lines[(lines["split_basis"] == "columns") & lines["withheld"].isna()
                 & lines[["adjustments", "new_arrivals", "total"]].notna().all(axis=1)]
    gap = (both["adjustments"] + both["new_arrivals"] - both["total"]).abs()
    if (gap > 15).any():       # DHS rounds each cell to the nearest 10 from fiscal 2023
        problems.append(f"{name}: adjustments and new arrivals do not add up to a line's total")
    subs = d[d["level"] == "subtotal"]
    # Unrounded editions: a subtotal is never below its lines. From fiscal 2023 every cell is rounded
    # to the nearest 10, so a subtotal over many lines can fall short by 5 a line.
    rounded = subs["fiscal_year"] >= 2023
    if (subs.loc[~rounded, "not_in_printed_lines"] < 0).any() or (subs.loc[rounded, "not_in_printed_lines"] < -50).any():
        problems.append(f"{name}: a subtotal is smaller than the lines printed under it")

    juveniles = visa_queue.juveniles()["sij_green_cards"]
    sij = lines[lines["class_name"] == categories.JUVENILES].groupby("fiscal_year")["total"].sum()
    if not sij.equals(juveniles.reindex(sij.index).astype(sij.dtype)):
        problems.append(f"{name}: juvenile lines disagree with green_cards_special_immigrant_juveniles.csv")

    cname = "green_cards_cuban_adjustment.csv"
    c = pd.read_csv(HISTORY / cname).set_index("fiscal_year")
    if list(c.index) != list(range(c.index[0], c.index[-1] + 1)):
        problems.append(f"{cname}: fiscal years are not consecutive")
    split = c.dropna(subset=["cubans_cu6", "family_not_cuban_cu7"])
    if (split["cubans_cu6"] + split["family_not_cuban_cu7"] != split["cuban_adjustment_act"]).any():
        problems.append(f"{cname}: Cubans and their non-Cuban family do not add up to the Act's total")
    rest = c["refugees_and_asylees_printed"] - c["asylees_printed"] - c["cuban_adjustment_act"]
    if (rest != c["refugees_without_cuban_adjustment"]).any() or (c["refugees_without_cuban_adjustment"] < 0).any():
        problems.append(f"{cname}: refugees without the Act is not refugees and asylees less asylees less the Act")
    act = lines[lines["class_name"] == "Cuban Adjustment Act"].groupby("fiscal_year")["total"].sum()
    if (act != c["cuban_adjustment_act"].reindex(act.index)).any():
        problems.append(f"{cname}: the Act's total disagrees with the CU6 and CU7 lines of the detailed class table")
    if c.index[-1] != years[-1]:
        problems.append(f"{cname} and {name} end in different fiscal years")

    # The four ways in: every green card is in exactly one, in every year.
    try:
        own = categories.ways(cfg)
        long = categories.long_ways(cfg)
        hum, other = categories.humanitarian_classes(cfg), categories.other_classes(cfg)
    except ValueError as e:
        problems.append(f"four ways to a green card: {e}")
        return
    parts = own[["immediate", "preferences", "employment", "humanitarian", "other"]].sum(axis=1)
    if (parts != own[categories.ALL]).any():
        problems.append("four ways to a green card: the groups do not add up to all green cards in some year")
    if ((hum.sum(axis=1) - own["humanitarian"]).abs() > 15).any() or ((other.sum(axis=1) - own["other"]).abs() > 15).any():
        problems.append("four ways to a green card: the classes on the Humanitarian or Other page do not add up to the page total")
    if (own["juveniles"] > own["moved"]).any():
        problems.append("four ways to a green card: more juveniles than EB-4 green cards moved out of employment")
    recent = long.loc[2007:, ["employment", "humanitarian", "other"]] - own.loc[2007:, ["employment", "humanitarian", "other"]]
    if (recent.abs() > 30).any().any():        # the same editions from fiscal 2007 on, apart from rounding
        problems.append("four ways to a green card: the long-run series and the yearly editions disagree after fiscal 2006")
    latest = own.index.max()
    share = own.loc[latest, "humanitarian"] / own.loc[latest, categories.ALL]
    if not 0.05 < share < 0.40:
        problems.append(f"four ways to a green card: humanitarian is {share:.0%} of FY{latest}, outside anything seen")

    # The Legal immigration page: the Act's count of Cubans must fit inside Cuba's refugee-and-asylee figure.
    countries, regions, classes = (pd.read_csv(DATA / f"legal_{n}.csv") for n in ("countries", "regions", "classes"))
    try:
        by_country, by_region, national = categories.explorer(countries, regions, classes, cfg)
    except ValueError as e:
        problems.append(f"Legal immigration page categories: {e}")
        return
    if by_country["green_cards"].sum() != countries["green_cards"].sum() or (by_country["green_cards"] < 0).any():
        problems.append("Legal immigration page categories: regrouping the country table changed its total")
    if national["total"].sum() != classes["total"].sum() or (national[["new_arrivals", "adjustments", "total"]] < 0).any().any():
        problems.append("Legal immigration page categories: regrouping the national class table changed its total")
    moved = by_country[by_country["class"] == categories.CUBAN_CLASS].groupby("fiscal_year")["green_cards"].sum()
    short = (c["cubans_cu6"].reindex(moved.index) - moved) / c["cubans_cu6"].reindex(moved.index)
    if (short > 0.02).any():
        problems.append("Legal immigration page categories: Cuba's refugee-and-asylee figure is well below the Cuban "
                        "Adjustment Act count in some year, so the Act can no longer be shown by country this way")

    # Refugees and asylees apart, for the whole country. The split must leave every yearly total as the by-country
    # table has it, and must agree with the national class table where the two overlap.
    try:
        apart = categories.national_classes(by_country)
    except (ValueError, KeyError) as e:
        problems.append(f"Legal immigration page, refugees and asylees apart: {type(e).__name__}: {e}")
        return
    name = "Legal immigration page, refugees and asylees apart"
    if not apart.groupby("fiscal_year")["green_cards"].sum().equals(by_country.groupby("fiscal_year")["green_cards"].sum()):
        problems.append(f"{name}: the national split changed a yearly total")
    wide = apart[apart["group"] == categories.HUMANITARIAN].pivot(index="fiscal_year", columns="class", values="green_cards")
    printed = classes[classes["group"] == "Refugees and asylees"].pivot(index="fiscal_year", columns="class", values="total")
    for fy in printed.index.intersection(wide.index):
        # the class table is rounded to 10 from the start; the Act's Cubans are counted there among refugees
        refugees = wide.loc[fy, categories.REFUGEE_CLASS] + wide.loc[fy, categories.CUBAN_CLASS]
        if abs(refugees - printed.loc[fy, "Refugees"]) > 10 or abs(wide.loc[fy, categories.ASYLEE_CLASS] - printed.loc[fy, "Asylees"]) > 10:
            problems.append(f"{name}: FY{fy} refugees or asylees differ from legal_classes.csv by more than rounding")
        # what is left for the smaller classes carries the rounding of every by-country cell; 4% is the most seen (2.6%) plus room
        other = classes[(classes["fiscal_year"] == fy) & (classes["group"] == "Other classes")]["total"].sum()
        if abs(wide.loc[fy, categories.SMALL_CLASS] - other) > 0.04 * other:
            problems.append(f"{name}: FY{fy} leaves {wide.loc[fy, categories.SMALL_CLASS]:,} for the smaller classes; legal_classes.csv has {other:,}")


def check_diversity(problems):
    """The diversity lottery files behind the Other immigration page."""
    p = pd.read_csv(HISTORY / "diversity_visa_program.csv").set_index("program_year")
    name = "diversity_visa_program.csv"
    if list(p.index) != list(range(p.index[0], p.index[-1] + 1)):
        problems.append(f"{name}: lottery years are not consecutive")
    e = p.dropna(subset=["entries", "selected"])
    if (e["entries"] < e["selected"]).any() or (e["entries_with_family"].dropna() < e.loc[e["entries_with_family"].notna(), "entries"]).any():
        problems.append(f"{name}: fewer entries than people selected, or fewer people than entries")
    if ((e["selected_by_state_sum"] - e["selected"]).abs() > 0.03 * e["selected"]).any():
        problems.append(f"{name}: the list by country is more than 3% away from the selected figure")
    lim = p["limit_printed"].dropna()
    if ((lim < 50000) | (lim > 55000)).any():
        problems.append(f"{name}: a stated limit is outside 50,000 to 55,000")
    v = p["visas_and_adjustments"].dropna()
    if ((v < 15000) | (v > 57000)).any():
        problems.append(f"{name}: visas issued outside 15,000 to 57,000 in some year")
    c = pd.read_csv(HISTORY / "diversity_visa_by_country.csv")
    t = c[c["measure"] == "visas_and_adjustments"]
    by = t.pivot_table(index="program_year", columns="level", values="value", aggfunc="sum")
    if (by["country"] != by["region"]).any() or (by["region"] != by["worldwide"]).any():
        problems.append("diversity_visa_by_country.csv: countries, regions and the worldwide line do not agree")
    if (by["worldwide"] != v.reindex(by.index)).any():
        problems.append("diversity_visa_by_country.csv: the worldwide line disagrees with the program file")
    if set(t.loc[t["level"] == "region", "foreign_state"]) != {r for r, _ in categories.REGIONS}:
        problems.append("diversity_visa_by_country.csv: the regions are not the six the Other immigration page expects")


def check_humanitarian(cfg, problems):
    """Refugee, asylum, juvenile and victim-visa files behind the Humanitarian page."""
    r = pd.read_csv(HISTORY / "refugee_ceilings_admissions.csv")
    name = "refugee_ceilings_admissions.csv"
    if list(r["fiscal_year"]) != list(range(int(r["fiscal_year"].iloc[0]), int(r["fiscal_year"].iloc[-1]) + 1)):
        problems.append(f"{name}: fiscal years are not consecutive")
    full = r[r["partial_year"] == 0]
    if (full["admitted"] > full["ceiling"]).any():
        problems.append(f"{name}: more refugees admitted than the ceiling in a full year")
    if r["partial_year"].iloc[:-1].any() or r["admitted"].isna().any():
        problems.append(f"{name}: a year before the last is marked partial, or an admissions figure is missing")
    n = pd.read_csv(HISTORY / "refugee_admissions_by_nationality.csv")
    s = n[n["series"] == "state_year_sheet"]
    tot = s[s["level"] == "total"].groupby("fiscal_year")["admitted"].sum()
    if (s[s["level"] == "country"].groupby("fiscal_year")["admitted"].sum().reindex(tot.index) != tot).any():
        problems.append("refugee_admissions_by_nationality.csv: countries do not add up to the year's total")
    if (tot != r.set_index("fiscal_year")["admitted"].reindex(tot.index)).any():
        problems.append("refugee_admissions_by_nationality.csv: yearly totals disagree with refugee_ceilings_admissions.csv")

    g = pd.read_csv(HISTORY / "asylum_grants_by_year.csv")
    if list(g["fiscal_year"]) != list(range(1990, int(g["fiscal_year"].iloc[-1]) + 1)):
        problems.append("asylum_grants_by_year.csv: fiscal years are not consecutive from 1990")
    if ((g["affirmative"] + g["defensive"] - g["total"]).abs() > 10).any():
        problems.append("asylum_grants_by_year.csv: affirmative and defensive grants do not add up to the total")

    a = pd.read_csv(HISTORY / "uscis_affirmative_asylum.csv")
    if a.duplicated(["series", "period_type", "period_end"]).any():
        problems.append("uscis_affirmative_asylum.csv: a series has two rows for the same period")
    e = pd.read_csv(HISTORY / "eoir_asylum.csv")
    now = e[e["series"] == "Adjudication Statistics"].pivot(index="fiscal_year", columns="measure", values="value")
    if (now["received_affirmative"] + now["received_defensive"] != now["received"]).any():
        problems.append("eoir_asylum.csv: affirmative and defensive filings do not add up to all filings")
    court = pd.read_csv(HISTORY / "eoir_court_caseload.csv")
    if list(court["fiscal_year"]) != list(range(int(court["fiscal_year"].iloc[0]), int(court["fiscal_year"].iloc[-1]) + 1)):
        problems.append("eoir_court_caseload.csv: fiscal years are not consecutive")

    for key, cap in (("u", cfg["humanitarian_limits"]["u_visa"]), ("t", cfg["humanitarian_limits"]["t_visa"])):
        fname = f"uscis_{key}_visa_petitions.csv"
        v = pd.read_csv(HISTORY / fname)
        w = v.pivot_table(index=["period_type", "fiscal_year", "quarter"], columns="applicant_type", values="received",
                          aggfunc="sum", dropna=False).dropna()
        if (w["principal"] + w["family"] != w["total"]).any():
            problems.append(f"{fname}: victims and family members do not add up to the total")
        yearly = v[(v["period_type"] == "year") & (v["applicant_type"] == "principal")].set_index("fiscal_year")["approved"]
        # the law caps approvals for victims; the U cap has been reached every year since fiscal 2010
        if (yearly.dropna() > cap * 1.02).any():
            problems.append(f"{fname}: more victims approved in a year than the legal limit of {cap:,}")
        if key == "u" and (yearly.loc[2010:] < cap).any():
            problems.append(f"{fname}: U visa approvals fell below the limit, so the page's statement that the limit is reached every year is no longer true")

    s = pd.read_csv(HISTORY / "uscis_sij_petitions.csv")
    y = s[s["period_type"] == "fiscal_year"]
    if list(y["fiscal_year"]) != list(range(2010, int(y["fiscal_year"].iloc[-1]) + 1)):
        problems.append("uscis_sij_petitions.csv: yearly rows are not consecutive from fiscal 2010")
    if y[["received", "approved", "denied", "pending"]].isna().any().any() or (y[["received", "approved"]] < 0).any().any():
        problems.append("uscis_sij_petitions.csv: a yearly count is missing or negative")
    d = pd.read_csv(HISTORY / "uscis_sij_pending_detail.csv")
    t = d.pivot_table(index="as_of", columns="row_type", values="petitions", aggfunc="sum")
    if (t["bucket"] != t["total"]).any():
        problems.append("uscis_sij_pending_detail.csv: the time-waited groups do not add up to the total pending")


def check_private_perm(cfg, problems):
    """A private tracker's figures typed into config.json, and its open-data file against our own copies of the same page."""
    p = cfg.get("perm_private_count")
    if p:
        name = "config.json perm_private_count"
        try:
            day = date.fromisoformat(p["as_of"])
            parts = [p.get(k) for k in ("in_analyst_review", "on_hold_or_in_audit", "under_appeal")]
            earlier = sorted(p.get("in_analyst_review_earlier", {}).items())
            if day > date.today():
                problems.append(f"{name}: as_of {p['as_of']} is in the future")
            if not str(p["url"]).startswith("https://") or not p["source"] or not p["what"]:
                problems.append(f"{name}: source, what and an https url are all needed; a private figure is never shown without its origin")
            if not 10000 <= int(p["waiting"]) <= 400000:
                problems.append(f"{name}: waiting {p['waiting']} is outside 10,000 to 400,000")
            if all(v is not None for v in parts) and sum(parts) != p["waiting"]:
                problems.append(f"{name}: analyst review, on hold and under appeal do not add up to waiting")
            if parts[0] is not None and not 0 < parts[0] <= p["waiting"]:
                problems.append(f"{name}: in_analyst_review is not between zero and waiting")
            if any(date.fromisoformat(d) >= day for d, _ in earlier) or any(not 10000 <= int(n) <= 400000 for _, n in earlier):
                problems.append(f"{name}: an earlier reading is dated on or after as_of, or is implausible")
        except (KeyError, ValueError, TypeError) as e:
            problems.append(f"{name}: {type(e).__name__}: {e}")

    name = "data/private/permtracker/dol-processing-times.csv"
    theirs = visa_queue.review_days_permtracker()
    if len(theirs):
        if not (DATA / "private" / "README.md").is_file():
            problems.append(f"{name}: data/private/README.md, which carries the file's licence and credit, is missing")
        _, ours = visa_queue.review_days_saved()
        both = ours.index.intersection(theirs.index)
        if len(both) < 24:
            problems.append(f"{name}: fewer than 24 months in common with our own copies of the department's page")
        # the department revises a month's figure by a day or two between readings; more than that is a misreading
        apart = (ours[both] - theirs[both]).abs()
        if (apart > 5).any():
            problems.append(f"{name}: days in analyst review differ from our own copies by more than 5 for {list(apart[apart > 5].index)}")
        if ((theirs < 30) | (theirs > 900)).any() or not theirs.index.str.fullmatch(r"\d{4}-\d{2}").all():
            problems.append(f"{name}: a figure is outside 30 to 900 days, or a month is not written YYYY-MM")


def check_processing_times(problems):
    """The Labor Department's processing-times page as the Internet Archive saved it each month."""
    name = "dol_processing_times_monthly.csv"
    t = pd.read_csv(HISTORY / name)
    if list(t["capture_month"]) != sorted(t["capture_month"]) or t["capture_month"].duplicated().any():
        problems.append(f"{name}: capture months are out of order or repeated")
    wage = t["pwd_perm_remaining_requests"].dropna()
    if ((wage < 1000) | (wage > 300000)).any():
        problems.append(f"{name}: a count of wage requests waiting is outside 1,000 to 300,000")
    for col in ("perm_as_of", "pwd_as_of", "perm_avg_days_as_of"):
        late = t[col].notna() & (t[col].str.slice(0, 7) > t["capture_month"])
        if late.any():
            problems.append(f"{name}: {col} is later than the month the page was captured")
    days = t["perm_avg_days_analyst_review"].dropna()
    if ((days < 30) | (days > 900)).any():
        problems.append(f"{name}: an average of days in analyst review is outside 30 to 900")
    q = visa_queue.perm_reported_quarterly()
    if q["dates"] != sorted(q["dates"]) or min(q["values"]) < 10000 or max(q["values"]) > 400000:
        problems.append("perm_pending_reported.csv: the quarterly counts are out of order or implausible")


def check_visas_abroad(problems):
    """State's Table VI (visas issued abroad), which the Employment-based page uses for EB-4 workers."""
    path = HISTORY / "visas_issued_abroad.csv"
    if not path.exists():
        problems.append("data/history/visas_issued_abroad.csv does not exist")
        return
    v = pd.read_csv(path)
    name = "visas_issued_abroad.csv"
    years = sorted(v["fiscal_year"].unique())
    if years != list(range(years[0], years[-1] + 1)) or years[0] > 2000:
        problems.append(f"{name}: a fiscal year from 2000 on is missing")
    if v.duplicated(["fiscal_year", "chargeability", "level", "category"]).any():
        problems.append(f"{name}: a year, place and category appears twice")
    if (v["visas"] < 0).any() or v["visas"].isna().any():
        problems.append(f"{name}: a count is negative or blank")
    wide = v.pivot_table(index=["fiscal_year", "level", "chargeability"], columns="category", values="visas", aggfunc="sum")
    main = {"F1", "F2A", "F2B", "F3", "F4", "FAMILY_TOTAL", "E1", "E2", "E3", "EW", "E4", "E5", "EMPLOYMENT_TOTAL",
            "TOTAL", "SCHEDULE_A"}
    if main - {"SCHEDULE_A"} - set(wide.columns):
        problems.append(f"{name}: missing categories {sorted(main - {'SCHEDULE_A'} - set(wide.columns))}")
        return
    wide = wide.fillna(0)
    subclasses = [c for c in wide.columns if c not in main]
    # The fourth preference is the sum of its printed sub-classes; juveniles (SL) are one of them.
    if (wide[subclasses].sum(axis=1) != wide["E4"]).any():
        problems.append(f"{name}: EB-4 does not equal the sum of its sub-classes somewhere")
    known = (wide.index.get_level_values("fiscal_year") == 2008) & (wide.index.get_level_values("chargeability") == "Fiji")
    family = wide[["F1", "F2A", "F2B", "F3", "F4"]].sum(axis=1) != wide["FAMILY_TOTAL"]
    work = wide[["E1", "E2", "E3", "EW", "E4", "E5"]].sum(axis=1) != wide["EMPLOYMENT_TOTAL"]
    if (family | (work & ~known)).any():      # State's FY2008 line for Fiji leaves out its own 6 employment visas
        problems.append(f"{name}: categories do not add up to a printed family or employment total")
    # Juveniles are in the United States by definition. If visas abroad start going to them,
    # EB-4 abroad is no longer a count of workers and the Employment-based page must change.
    world = wide.xs("worldwide", level="level")
    if "SL" not in world.columns or (world["SL"] > 25).any():
        problems.append(f"{name}: juvenile (SL) visas issued abroad are missing or no longer negligible")
    if "SQ" in wide.columns or ("SI" in world.columns and world["SI"].sum() > 0):
        problems.append(f"{name}: Iraqi and Afghan special immigrant visas have appeared inside EB-4")
    countries = wide.xs("country", level="level")
    gap = (countries.groupby("fiscal_year")[["E4", "FAMILY_TOTAL"]].sum()
           - world.groupby("fiscal_year")[["E4", "FAMILY_TOTAL"]].sum()).abs()
    if (gap > 0).any().any():
        problems.append(f"{name}: country rows do not add up to the worldwide line for EB-4 or family")
    # Visas issued abroad are part of the visa numbers used (Table V), so they cannot exceed them.
    used = pd.read_csv(HISTORY / "visa_numbers_used.csv")
    if int(used["fiscal_year"].max()) != years[-1]:
        problems.append(f"{name} and visa_numbers_used.csv end in different fiscal years")
    used_e4 = used[(used["level"] == "country") & (used["category"] == "E4")].groupby("fiscal_year")["visas"].sum()
    abroad_e4 = countries.groupby("fiscal_year")["E4"].sum()
    both = abroad_e4.index.intersection(used_e4.index)
    if (abroad_e4[both] > used_e4[both]).any():
        problems.append(f"{name}: more EB-4 visas issued abroad than EB-4 visa numbers used in some year")


REFORM = DATA / "reform"


def check_reform(problems):
    """The tables typed from the fiscal report: complete, and adding up to what the report prints."""
    files = ["fiscal_impact_options.csv", "fiscal_impact_per_immigrant.csv", "mi_plan_flow.csv",
             "mi_plan_composition.csv", "mi_plan_components.csv"]
    missing = [f for f in files if not (REFORM / f).exists()]
    if missing:
        problems.append(f"data/reform is missing {missing}")
        return
    o = pd.read_csv(REFORM / "fiscal_impact_options.csv")
    numbers = ["debt_10yr_bn", "debt_30yr_bn", "gdp_10yr_bn", "gdp_30yr_bn", "debt_to_gdp_10yr_pts",
               "debt_to_gdp_30yr_pts", "population_10yr", "population_30yr"]
    need = ["id", "group", "option", "what_changes", "in_mi_plan", "source"] + numbers
    if set(need) - set(o.columns):
        problems.append(f"fiscal_impact_options.csv: missing columns {sorted(set(need) - set(o.columns))}")
        return
    if o["id"].duplicated().any() or o["option"].duplicated().any():
        problems.append("fiscal_impact_options.csv: an option appears twice")
    if o[["id", "group", "option", "what_changes", "source"]].isna().any().any():
        problems.append("fiscal_impact_options.csv: an option lacks its name, group, description or page reference")
    if not o["in_mi_plan"].isin(["yes", "partly", "no"]).all():
        problems.append("fiscal_impact_options.csv: in_mi_plan must be yes, partly or no")
    if any(not pd.api.types.is_numeric_dtype(o[c]) for c in numbers):
        problems.append("fiscal_impact_options.csv: a figure is not a number")
    if (o["id"] == "plan_mi").sum() != 1:
        problems.append("fiscal_impact_options.csv: the report's own plan must be there exactly once")
    single = o[~o["group"].isin(["Manhattan Institute plan", "Comparison plans"])]
    if single[["debt_10yr_bn", "debt_30yr_bn"]].isna().any().any():
        problems.append("fiscal_impact_options.csv: a single option has no debt figure; the report's tables give one for each")
    # A change in debt-to-GDP beyond these bounds would be a misplaced decimal, not a result.
    if (o["debt_to_gdp_30yr_pts"].abs() > 60).any() or (o["debt_30yr_bn"].abs() > 50000).any():
        problems.append("fiscal_impact_options.csv: a debt figure is implausibly large")

    p = pd.read_csv(REFORM / "fiscal_impact_per_immigrant.csv")
    cells = p[p["kind"] == "education by age at arrival"]
    grid = cells.groupby(["age_at_arrival", "education"]).size()
    if cells.empty or (grid != 1).any() or len(grid) != cells["age_at_arrival"].nunique() * cells["education"].nunique():
        problems.append("fiscal_impact_per_immigrant.csv: the education-by-age grid has a gap or a repeated cell")
    if cells["net_fiscal_30yr_usd"].isna().any() or p[p["kind"] == "status or visa category"]["net_fiscal_30yr_usd"].isna().any():
        problems.append("fiscal_impact_per_immigrant.csv: a 30-year figure is blank")

    flow = pd.read_csv(REFORM / "mi_plan_flow.csv")
    cols = ["status_quo_per_year", "mi_plan_per_year"]
    cats, printed = flow[flow["row_type"] == "category"], flow[flow["row_type"] == "printed_total"].set_index("group")[cols]
    sums = cats.groupby("group")[cols].sum()
    for group in sums.index:
        if group not in printed.index or (sums.loc[group] != printed.loc[group]).any():
            problems.append(f"mi_plan_flow.csv: the categories under {group!r} do not add up to the report's subtotal")
    if "Total" not in printed.index or (cats[cols].sum() != printed.loc["Total"]).any():
        problems.append("mi_plan_flow.csv: the categories do not add up to the report's total")

    comp = pd.read_csv(REFORM / "mi_plan_composition.csv")
    if ((comp.groupby("dimension")[["status_quo_pct", "mi_plan_pct"]].sum() - 100).abs() > 0.1).any().any():
        problems.append("mi_plan_composition.csv: the shares of a breakdown do not sum to 100")

    parts = pd.read_csv(REFORM / "mi_plan_components.csv")
    if set(parts["related_option_id"]) - set(o["id"]):
        problems.append("mi_plan_components.csv: a part of the plan points to an option that is not in the options file")
    if list(parts["order"]) != list(range(1, len(parts) + 1)):
        problems.append("mi_plan_components.csv: the parts of the plan are not numbered 1 to n")


def check_population(t, problems):
    """U.S. population by year (data/history/us_population.csv), the divisor for shares of the population."""
    path = DATA / "history" / "us_population.csv"
    if not path.exists():
        problems.append("history/us_population.csv is missing (tools/extract_population.py writes it)")
        return
    pop = pd.read_csv(path)
    years = pop["year"].tolist()
    if years != list(range(1820, 1820 + len(years))):
        problems.append("us_population.csv: years are not consecutive from 1820")
        return
    if (pop["population"] <= 0).any():
        problems.append("us_population.csv: a population is zero or negative")
    change = pop["population"].pct_change().dropna()
    bad = pop["year"][1:][(change.values < -0.005) | (change.values > 0.037)].tolist()
    if bad:
        problems.append(f"us_population.csv: population moves by more than a real year's change in {bad[:5]}")
    # The share of the population is blank for a year without an estimate. Two
    # missing years is the normal lag; more means nobody added the new vintage.
    green = t["legal_annual.csv"]
    latest = int(green[green["series"].str.startswith("Green cards")]["year"].max())
    if years[-1] < latest - 2:
        problems.append(f"us_population.csv ends in {years[-1]} but green cards run to {latest}: add the newer "
                        "Census estimates to the archive and rerun tools/extract_population.py")
    # A green-card year at 2% of the population or more would be a unit error
    # (the record is about 1.6%, in the 1850s).
    g = green[green["series"].str.startswith("Green cards")].merge(pop, on="year")
    high = g[g["value"] / g["population"] > 0.02]["year"].tolist()
    if high:
        problems.append(f"green cards exceed 2% of the U.S. population in {high[:5]}: check the units")


def validate():
    cfg = load_config()
    problems = []
    meta_path = DATA / "meta.json"
    if not meta_path.exists():
        raise SystemExit("FAIL: data/meta.json does not exist")
    meta = json.loads(meta_path.read_text())

    tables = load(problems)
    if len(tables) == len(COLUMNS):
        check_border(tables, cfg["border"], meta["border"], problems)
        check_legal(tables, cfg["ohss"], meta["legal"], problems)
        check_population(tables, problems)

        # Guard against a broken source silently gutting the site.
        for key, table in (("border", "border_monthly.csv"), ("legal", "legal_countries.csv")):
            previous = meta.get("previous_rows", {}).get(key)
            if previous and len(tables[table]) < previous * 0.5:
                problems.append(f"{table}: row count fell from {previous} to {len(tables[table])} — "
                                "that looks like a broken source, not real change")

    check_acs(cfg["acs"], problems)
    check_microdata(problems)
    check_juveniles(problems)
    check_reform(problems)
    check_visas_abroad(problems)
    check_categories(cfg, problems)
    check_diversity(problems)
    check_humanitarian(cfg, problems)
    check_processing_times(problems)
    check_private_perm(cfg, problems)
    check_labor_queue(problems)
    check_lines(cfg, problems)

    if problems:
        print("VALIDATION FAILED:", file=sys.stderr)
        for p in problems:
            print(f"  - {p}", file=sys.stderr)
        raise SystemExit(1)

    b, l = meta["border"], meta["legal"]
    print(f"validation passed: border {b['rows']} rows ({b['first_month']} to {b['latest_month']}), "
          f"legal {l['country_rows']} country rows (to FY{l['latest_fiscal_year']})")


if __name__ == "__main__":
    validate()
