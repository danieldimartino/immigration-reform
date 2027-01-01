"""
STEP 4 — render the site from the data.

One page per template in templates/, plus the CSVs for download:

  templates/<page>.html  -> site/<page>.html
  data/*.csv and the data/history files each page offers -> site/data/*.csv

Which green-card class belongs to family, employment, humanitarian or other
is decided in categories.py; the line estimates are in visa_queue.py.

The site folder is generated output: edit the templates, not the result.

Each page's explorer runs in the browser, so its data is embedded in it. To
keep pages small, each text column is stored once as a list of distinct
values and every row refers to them by position.
"""
import json
import shutil

import pandas as pd
from jinja2 import Environment, FileSystemLoader
from markupsafe import Markup, escape

import acs
import categories
import visa_queue
from common import DATA, SITE, TEMPLATES, load_config

BORDER_DIMS = ["agency", "border", "demographic", "nationality", "encounter_type"]
SECTOR_DIMS = ["agency", "border", "office", "encounter_type"]
COUNTRY_DIMS = ["country", "group", "class"]
REGION_DIMS = ["region", "group", "class"]
NATIONAL_DIMS = ["group", "class"]
DOWNLOADS = ["border_monthly.csv", "border_sectors.csv", "border_annual.csv",
             "legal_annual.csv", "legal_classes.csv", "legal_countries.csv",
             "legal_regions.csv", "legal_nonimmigrants.csv", "acs_areas.csv"]
MICRO = DATA / "microdata"
GROUP_COLS = ["n", "population", "pct_of_immigrants", "pct_naturalized", "pct_recent", "pct_female", "pct_children",
              "pct_bachelors", "pct_less_hs", "pct_limited_english", "pct_employed", "pct_in_labor_force",
              "pct_homeowner", "pct_insured", "pct_medicaid", "median_age", "median_income",
              "median_fulltime_wage", "median_years_in_us",
              "pct_edu_hs", "pct_edu_some_college", "pct_edu_bachelors", "pct_edu_graduate",
              "pct_age_18_29", "pct_age_30_39", "pct_age_40_49", "pct_age_50_59", "pct_age_60_plus"]
# key, label, unit, who is counted, section of the profile table. pct_children and pct_less_hs are
# the first rung of the age and education breakdowns (pct_age_0_17 and pct_edu_less_hs repeat them).
GROUP_MEASURES = [
    ("pct_naturalized", "Naturalized U.S. citizens", "%", "of the group", "Citizenship and arrival"),
    ("pct_recent", "Arrived 2010 or later", "%", "of the group", "Citizenship and arrival"),
    ("median_years_in_us", "Median years in the U.S.", "yrs", "", "Citizenship and arrival"),
    ("median_age", "Median age", "yrs", "", "Age and sex"),
    ("pct_children", "Under 18", "%", "of the group", "Age and sex"),
    ("pct_age_18_29", "Age 18 to 29", "%", "of the group", "Age and sex"),
    ("pct_age_30_39", "Age 30 to 39", "%", "of the group", "Age and sex"),
    ("pct_age_40_49", "Age 40 to 49", "%", "of the group", "Age and sex"),
    ("pct_age_50_59", "Age 50 to 59", "%", "of the group", "Age and sex"),
    ("pct_age_60_plus", "Age 60 and over", "%", "of the group", "Age and sex"),
    ("pct_female", "Women", "%", "of the group", "Age and sex"),
    ("pct_less_hs", "No high-school diploma", "%", "age 25+", "Education and English"),
    ("pct_edu_hs", "High-school diploma only", "%", "age 25+", "Education and English"),
    ("pct_edu_some_college", "Some college or associate's degree", "%", "age 25+", "Education and English"),
    ("pct_edu_bachelors", "Bachelor's degree only", "%", "age 25+", "Education and English"),
    ("pct_edu_graduate", "Graduate or professional degree", "%", "age 25+", "Education and English"),
    ("pct_bachelors", "Bachelor's degree or higher", "%", "age 25+", "Education and English"),
    ("pct_limited_english", "Speak English less than \"very well\"", "%", "age 5+", "Education and English"),
    ("pct_employed", "Employed", "%", "age 16–64", "Work and income"),
    ("pct_in_labor_force", "In the labor force", "%", "age 16–64", "Work and income"),
    ("median_income", "Median personal income", "$", "age 16+ with income", "Work and income"),
    ("median_fulltime_wage", "Median full-time wage", "$", "full-time, year-round", "Work and income"),
    ("pct_homeowner", "Live in an owned home", "%", "in households", "Home and health coverage"),
    ("pct_insured", "Have health insurance", "%", "of the group", "Home and health coverage"),
    ("pct_medicaid", "Covered by Medicaid", "%", "of the group", "Home and health coverage"),
]


def pack(df, dims, periods, period_col, value_col):
    """Dictionary-encode a table: {"dims": {col: [values]}, "rows": [[period, codes..., n]]}."""
    lookup = {c: sorted(df[c].unique()) for c in dims}
    index = {c: {v: i for i, v in enumerate(vals)} for c, vals in lookup.items()}
    period_ix = {p: i for i, p in enumerate(periods)}
    rows = [[period_ix[r[period_col]], *[index[c][r[c]] for c in dims], int(r[value_col])]
            for r in df.to_dict("records")]
    return {"dims": lookup, "rows": rows}


def month_label(m):
    return pd.Period(m, freq="M").strftime("%B %Y")


def pct(new, old):
    return None if not old else round((new - old) / old * 100, 1)


def border_payload(cfg, meta):
    df = pd.read_csv(DATA / "border_monthly.csv")
    sectors = pd.read_csv(DATA / "border_sectors.csv")
    annual = pd.read_csv(DATA / "border_annual.csv")
    months = sorted(df["month"].unique())

    # Headline figures, from the CSV era where every month is complete.
    monthly = df.groupby("month")["encounters"].sum()
    latest = monthly.index.max()
    year_ago = str(pd.Period(latest, freq="M") - 12)
    fy = int(df["fiscal_year"].max())
    fy_months = df.loc[df["fiscal_year"] == fy, "month"].unique()
    prior_months = [str(pd.Period(m, freq="M") - 12) for m in fy_months]
    fytd, prior = int(monthly[fy_months].sum()), int(monthly.reindex(prior_months).sum())
    stats = {
        "latest_month": month_label(latest), "latest": int(monthly[latest]),
        "latest_change": pct(monthly[latest], monthly.get(year_ago)),
        "fy": fy, "fytd": fytd, "fytd_change": pct(fytd, prior),
        "peak_month": month_label(monthly.idxmax()), "peak": int(monthly.max()),
        "total": int(monthly.sum()),
    }
    payload = {
        "months": months,
        "main": pack(df, BORDER_DIMS, months, "month", "encounters"),
        "sectors": pack(sectors, SECTOR_DIMS, months, "month", "encounters"),
        "annual": [[int(r.fiscal_year), r.series, int(r.value), bool(r.partial)]
                   for r in annual.itertuples()],
        "detailFrom": meta["detail_from_month"],
        "events": cfg["events"],
        "annualEvents": cfg["annual_events"],
    }
    return payload, stats


def legal_payload(cfg, meta, site_cfg):
    annual = pd.read_csv(DATA / "legal_annual.csv")
    classes = pd.read_csv(DATA / "legal_classes.csv")
    countries = pd.read_csv(DATA / "legal_countries.csv")
    regions = pd.read_csv(DATA / "legal_regions.csv")
    nonimm = pd.read_csv(DATA / "legal_nonimmigrants.csv")
    population = pd.read_csv(DATA / "history" / "us_population.csv")
    years = sorted(countries["fiscal_year"].unique())
    latest = int(years[-1])
    # DHS's classes regrouped into this site's categories; the CSV files stay as DHS publishes them.
    countries, regions, classes = categories.explorer(countries, regions, classes, site_cfg)
    # the whole country by class, where refugees and asylees are counted apart (by country they are one figure)
    national = categories.national_classes(countries)
    apart = national[national["fiscal_year"] == latest].set_index("class")["green_cards"]
    ways = categories.ways(site_cfg).loc[latest]
    eb4 = categories.eb4_split(site_cfg, latest)
    cuban = categories.cuban().loc[latest]

    green = annual[annual["series"].str.startswith("Green cards")].set_index("year")["value"]
    natz = annual[annual["series"] == "Naturalizations"].set_index("year")["value"]
    refugees = annual[annual["series"] == "Refugee arrivals"].set_index("year")["value"]
    top = countries[(countries["fiscal_year"] == latest) & (countries["country"] != "Not broken out by country")] \
        .groupby("country")["green_cards"].sum().sort_values(ascending=False)
    family = int(ways["immediate"] + ways["preferences"])
    stats = {
        "fy": latest,
        "green": int(green[latest]), "green_change": pct(green[latest], green.get(latest - 1)),
        "natz": int(natz[latest]), "natz_change": pct(natz[latest], natz.get(latest - 1)),
        "refugees": int(refugees[latest]), "refugees_change": pct(refugees[latest], refugees.get(latest - 1)),
        "family_share": round(family / green[latest] * 100, 1),
        "employment_share": round(ways["employment"] / green[latest] * 100, 1),
        "humanitarian_share": round(ways["humanitarian"] / green[latest] * 100, 1),
        "other_share": round(ways["other"] / green[latest] * 100, 1),
        "eb4_workers": int(eb4["workers"]), "eb4_juveniles": int(eb4["juveniles"]),
        "cuban_act": int(cuban["cuban_adjustment_act"]), "cuban_cubans": int(cuban["cubans_cu6"]),
        "cuban_family": int(cuban["family_not_cuban_cu7"]),
        "refugee_cards": int(apart[categories.REFUGEE_CLASS]), "asylee_cards": int(apart[categories.ASYLEE_CLASS]),
        "top_country": top.index[0], "top_country_n": int(top.iloc[0]),
        "top_country_share": round(top.iloc[0] / green[latest] * 100, 1),
        "green_peak_year": int(green.idxmax()), "green_peak": int(green.max()),
    }
    payload = {
        "annual": {s: [[int(y), int(v)] for y, v in g[["year", "value"]].values]
                   for s, g in annual.groupby("series")},
        "classes": [[int(r.fiscal_year), r.group, r._3, int(r.new_arrivals), int(r.adjustments), int(r.total)]
                    for r in classes.itertuples()],
        "groups": categories.EXPLORER_GROUPS,
        "years": [int(y) for y in years],
        "countries": pack(countries, COUNTRY_DIMS, years, "fiscal_year", "green_cards"),
        "regions": pack(regions, REGION_DIMS, years, "fiscal_year", "green_cards"),
        "national": pack(national, NATIONAL_DIMS, years, "fiscal_year", "green_cards"),
        "nonimmigrants": [[int(r.fiscal_year), r.category, r.visa, "" if pd.isna(r.code) else r.code,
                           int(r.admissions)] for r in nonimm.itertuples()],
        "events": cfg["events"],
        # Census Bureau estimate for July 1 of each year, for shares of the population.
        "population": [[int(r.year), int(r.population)] for r in population.itertuples()],
    }
    return payload, stats


def map_payload():
    df = pd.read_csv(DATA / "acs_areas.csv", dtype={"code": str, "state": str})
    df["code"] = df["code"].fillna("")          # the national row has no code
    cols = acs.VALUE_COLUMNS

    def num(v):
        return None if pd.isna(v) else (int(v) if float(v).is_integer() else float(v))

    levels = {lvl: [[r.code, *[num(getattr(r, c)) for c in cols]] for r in g.itertuples()]
              for lvl, g in df.groupby("level")}
    us = df[df["level"] == "us"].iloc[0]
    top = df[df["level"] == "state"].sort_values("pct_foreign_born", ascending=False).iloc[0]
    stats = {
        "vintage": int(us["vintage"]),
        "us_pct": round(float(us["pct_foreign_born"]), 1),
        "us_foreign_born": int(us["foreign_born"]),
        "us_naturalized": round(float(us["pct_naturalized"]), 1),
        "us_recent": round(float(us["pct_recent"]), 1),
        "top_state": acs.STATE_NAMES.get(top["code"], top["code"]),
        "top_state_pct": round(float(top["pct_foreign_born"]), 1),
        "top_state_n": int(top["foreign_born"]),
    }
    payload = {
        "vintage": stats["vintage"],
        "columns": ["code"] + cols,
        "measures": [{"key": k, "label": l, "unit": u, "desc": d} for k, l, u, d in acs.MEASURES],
        "levels": levels,
        "stateNames": acs.STATE_NAMES,
    }
    return payload, stats


def num(v):
    return None if pd.isna(v) else (int(v) if float(v).is_integer() else float(v))


def groups_payload():
    g = pd.read_csv(MICRO / "acs_groups.csv", dtype={"code": str})
    g["code"] = g["code"].fillna("")
    g["region"] = g["region"].fillna("")
    rows = [[r.level, r.code, r.group, r.region, *[num(getattr(r, c)) for c in GROUP_COLS]] for r in g.itertuples()]
    us = g[g["level"] == "us"].set_index("group")
    all_imm = us.loc["All immigrants"]
    countries = us[~us.index.isin(["All immigrants", "U.S.-born"])]
    stats = {
        "groups": int(len(countries)),
        "immigrants": int(all_imm["population"]),
        "top": countries["population"].idxmax(), "top_pct": round(float(countries["pct_of_immigrants"].max()), 1),
        "most_educated": countries[countries["population"] >= 100_000]["pct_bachelors"].idxmax(),
        "most_educated_pct": round(float(countries[countries["population"] >= 100_000]["pct_bachelors"].max()), 1),
        "naturalized": round(float(all_imm["pct_naturalized"]), 1),
    }
    payload = {"columns": ["level", "code", "group", "region"] + GROUP_COLS,
               "measures": [{"key": k, "label": l, "unit": u, "who": w, "section": s} for k, l, u, w, s in GROUP_MEASURES],
               "rows": rows, "stateNames": acs.STATE_NAMES}
    return payload, stats


def map_extras():
    """Birthplace layers for the map and the CPS trend, from the microdata aggregates."""
    a = pd.read_csv(MICRO / "acs_group_areas.csv", dtype={"code": str})
    a = a[a["group"] != "All residents"]
    layers = {}
    for (group, level), g in a.groupby(["group", "level"]):
        layers.setdefault(group, {})[level] = [[r.code, num(r.population), num(r.pct_of_residents), num(r.pct_of_immigrants)]
                                               for r in g.itertuples()]
    c = pd.read_csv(MICRO / "cps_annual.csv")
    cps = {"years": [int(y) for y in c["year"]],
           "series": {col: [num(v) for v in c[col]] for col in c.columns if col not in ("year", "records")}}
    return {"groupAreas": layers, "cps": cps}


WAIT_CATS = [("F1", "F1: unmarried adult children of citizens"), ("F2A", "F2A: spouses and children of residents"),
             ("F2B", "F2B: unmarried adult children of residents"), ("F3", "F3: married children of citizens"),
             ("F4", "F4: siblings of citizens"), ("EB1", "EB-1: priority workers"),
             ("EB2", "EB-2: advanced degrees"), ("EB3", "EB-3: skilled workers and professionals"),
             ("EB3_OTHER_WORKERS", "EB-3: other workers"), ("EB4", "EB-4: special immigrants")]
WAIT_AREAS = [("ALL OTHER", "Rest of the world"), ("CHINA", "China"), ("INDIA", "India"),
              ("MEXICO", "Mexico"), ("PHILIPPINES", "Philippines")]


def waits_payload():
    """Years between each bulletin month and the cut-off date that governed filing for adjustment."""
    df = pd.read_csv(DATA / "history" / "adjustment_filing_dates.csv", dtype=str).fillna("")
    df = df[df["category"].isin([c for c, _ in WAIT_CATS]) & df["chargeability"].isin([a for a, _ in WAIT_AREAS])]
    months = sorted(df["month"].unique())
    start = pd.to_datetime(df["month"] + "-01")
    cut = pd.to_datetime(df["filing_cutoff_date"], errors="coerce")
    wait = ((start - cut).dt.days / 365.25).clip(lower=0).round(2)
    wait[df["filing_value"] == "C"] = 0.0
    df = df.assign(wait=wait)
    ix = {m: i for i, m in enumerate(months)}
    waits, printed, chart = {}, {}, {}
    for (c, a), g in df.groupby(["category", "chargeability"]):
        w, p, ch = [None] * len(months), [""] * len(months), ["-"] * len(months)
        for r in g.itertuples():
            i = ix[r.month]
            w[i] = None if pd.isna(r.wait) else float(r.wait)
            p[i] = r.filing_value
            ch[i] = {"final_action": "A", "dates_for_filing": "F", "either": "E"}.get(r.uscis_chart, "-")
        waits.setdefault(c, {})[a] = w
        printed.setdefault(c, {})[a] = p
        chart.setdefault(c, {})[a] = "".join(ch)
    latest = months[-1]
    now = df[(df["month"] == latest) & df["wait"].notna()]
    longest = now.sort_values("wait", ascending=False).iloc[0]
    names, cats = dict(WAIT_AREAS), dict(WAIT_CATS)
    india = now[(now["category"] == "EB2") & (now["chargeability"] == "INDIA")]["wait"]
    stats = {
        "latest": month_label(latest), "first": month_label(months[0]), "months": len(months),
        "longest": round(float(longest["wait"]), 1), "longest_cat": cats[longest["category"]].split(":")[0],
        "longest_area": names[longest["chargeability"]],
        "india_eb2": None if india.empty else round(float(india.iloc[0]), 1),
        "current": int((now["wait"] == 0).sum()), "cells": int(len(now)),
    }
    payload = {"months": months, "cats": WAIT_CATS, "areas": WAIT_AREAS, "waits": waits, "printed": printed,
               "chart": chart}
    return payload, stats


def glossary_term(cfg):
    """term("priority date") in a template -> the word with its plain-language explanation attached."""
    words = cfg["glossary"]

    def term(key, text=None):
        return Markup('<span class="term" tabindex="0" data-tip="{}">{}</span>').format(words[key], text or key)
    return term


CATALOG = DATA / "catalog"
COLLECTIONS = {     # manifest name prefix -> (source shown on the Data library page, what it holds)
    "uscis_data_library": ("USCIS", "Immigration and citizenship data: quarterly form receipts, approvals and backlogs"),
    "uscis_reports": ("USCIS", "Reports and studies"),
    "uscis_processing_times": ("USCIS", "Historical processing times"),
    "uscis_filing_charts": ("USCIS", "Adjustment of status filing charts"),
    "state_visas": ("State Department", "Visa statistics: Report of the Visa Office, monthly issuances, refusal rates"),
    "state_visas_bulletin": ("State Department", "Visa Bulletin pages"),
    "state_visas_bulletin_files": ("State Department", "Visa Bulletin PDFs and cut-off date histories"),
    "state_visas_hand_saved": ("State Department", "Immigrant visa tables saved by hand"),
    "state_visas_hathitrust": ("State Department", "1990s Visa Bulletins, scanned (HathiTrust)"),
    "state_visas_report_archive_org": ("State Department", "Report of the Visa Office 1992-1999, scanned (Internet Archive)"),
    "state_visas_waiting_list_cis": ("State Department", "Immigrant visa waiting list reports (copies kept by cis.org)"),
    "dol_oflc": ("Labor Department", "Foreign labor certification disclosure data"),
    "dol_processing_times_wayback": ("Labor Department", "Processing-times page, monthly copies kept by the Internet Archive"),
    "eoir_humanitarian": ("Immigration courts (EOIR)", "Statistics Yearbooks, fiscal 2015 and 2016"),
    "bls_foreign_born_fred": ("Bureau of Labor Statistics", "Labor force series by nativity (via FRED)"),
    "bls_foreign_born_hand_saved": ("Bureau of Labor Statistics", "Foreign-born workers news release"),
    "ohss": ("DHS statistics office", "Immigration statistics reports and tables"),
    "ohss_yearbook": ("DHS statistics office", "Yearbook of Immigration Statistics"),
    "cbp": ("Customs and Border Protection", "Encounters and enforcement statistics"),
    "ice": ("Immigration and Customs Enforcement", "Enforcement and removal statistics"),
    "eoir": ("Immigration courts (EOIR)", "Adjudication statistics"),
    "dhs_overstay": ("DHS", "Entry/exit overstay reports"),
    "orr": ("Office of Refugee Resettlement", "Refugee and unaccompanied children data"),
    "rpc": ("Refugee Processing Center", "Refugee admissions reports"),
    "sevis": ("ICE student program (SEVIS)", "International student data"),
    "census_migration": ("Census Bureau", "Migration and foreign-born tables"),
    "census_population": ("Census Bureau", "National population estimates since 1790"),
    "cbo": ("Congressional Budget Office", "Demographic outlook"),
    "ussc": ("Sentencing Commission", "Immigration offense reports"),
    "bjs": ("Bureau of Justice Statistics", "Immigration-related justice statistics"),
}


PRIME_COLS = ["population", "labor_force", "employed", "unemployed", "pct_employed", "pct_in_labor_force",
              "pct_unemployed", "share_of_employed"]


REFORM = DATA / "reform"
# The report's name for each group of options, and what this site calls it.
REFORM_GROUPS = [
    ("Flow restrictions", "Fewer immigrants"),
    ("Flow expansions", "More immigrants"),
    ("Flow reforms", "Same number, chosen differently"),
    ("One-off expansions", "One-time green cards"),
    ("Deportations", "Deportations"),
    ("Amnesty or legalization", "Legal status for people here unlawfully"),
]
REFORM_PLANS = ["Manhattan Institute plan", "Comparison plans"]
OWN_PLAN = "plan_mi"


def money_bn(v):
    """Billions of dollars in words, without a sign."""
    a = abs(v)
    return f"${a / 1000:.1f} trillion" if a >= 1000 else f"${a:,.0f} billion"


def reform_payload(cfg, outlook, outlook_stats):
    """The options modeled in the fiscal report, beside the backlog arithmetic."""
    def n(v):
        return None if pd.isna(v) else round(float(v), 2)

    def text(v):
        return "" if pd.isna(v) else str(v)

    def people(r):
        basis, year, total = text(r.people_basis), r.people_per_year, r.people_total
        if basis.startswith("change in annual admissions") and pd.notna(year):
            return f"{abs(int(year)):,} {'more' if year > 0 else 'fewer'} a year"
        if basis.startswith("visas moved") and pd.notna(year):
            return f"{int(year):,} visas a year, total unchanged"
        if basis.startswith("people affected"):
            who = year if pd.notna(year) else total
            return f"{int(who):,} people affected, total unchanged" if pd.notna(who) else "total unchanged"
        if basis == "one-time total" and pd.notna(total):
            return f"{int(total):,} people, one time"
        if basis == "people waiting abroad" and pd.notna(total):
            return f"{int(total):,} waiting abroad"
        return ""

    o = pd.read_csv(REFORM / "fiscal_impact_options.csv")
    labels = dict(REFORM_GROUPS)
    unknown = set(o["group"]) - set(labels) - set(REFORM_PLANS)
    if unknown:
        raise ValueError(f"fiscal_impact_options.csv has groups this page does not place: {sorted(unknown)}")
    options = []
    for r in o.itertuples():
        package = r.group in REFORM_PLANS
        row = {"id": r.id, "name": r.option, "group": labels.get(r.group, r.group), "package": package,
               "own": r.id == OWN_PLAN, "what": r.what_changes, "people": people(r),
               "debt10": n(r.debt_10yr_bn), "debt30": n(r.debt_30yr_bn), "gdp10": n(r.gdp_10yr_bn), "gdp30": n(r.gdp_30yr_bn),
               "ratio10": n(r.debt_to_gdp_10yr_pts), "ratio30": n(r.debt_to_gdp_30yr_pts),
               "pop10": n(r.population_10yr), "pop30": n(r.population_30yr),
               "plan": r.in_mi_plan, "planNote": text(r.mi_plan_note),
               "notes": text(r.page_note)}
        if pd.notna(r.debt_to_gdp_30yr_pts_low):
            row["ratio30range"] = [float(r.debt_to_gdp_30yr_pts_low), float(r.debt_to_gdp_30yr_pts_high)]
        options.append(row)

    p = pd.read_csv(REFORM / "fiscal_impact_per_immigrant.csv")
    kinds = p[p["kind"] == "status or visa category"]
    per = [{"name": r.group, "fiscal30": n(r.net_fiscal_30yr_usd), "gdp30": n(r.gdp_30yr_usd)} for r in kinds.itertuples()]
    cells = p[p["kind"] == "education by age at arrival"]
    ages = sorted(int(a) for a in cells["age_at_arrival"].unique())
    schooling = list(dict.fromkeys(cells["education"]))
    by = cells.set_index(["age_at_arrival", "education"])["net_fiscal_30yr_usd"]
    matrix = {"ages": ages, "brackets": [cells[cells["age_at_arrival"] == a]["age_bracket"].iloc[0] for a in ages],
              "schooling": schooling, "values": [[n(by[(a, s)]) for s in schooling] for a in ages]}

    flow = pd.read_csv(REFORM / "mi_plan_flow.csv")
    total = flow[(flow["row_type"] == "printed_total") & (flow["category"] == "Total")].iloc[0]
    comp = pd.read_csv(REFORM / "mi_plan_composition.csv")
    parts = pd.read_csv(REFORM / "mi_plan_components.csv").sort_values("order")
    plan = {"components": [{"theme": r.theme, "what": r.what_the_plan_does, "option": r.related_option_id} for r in parts.itertuples()],
            "flow": [[r.group, r.category, int(r.status_quo_per_year), int(r.mi_plan_per_year)]
                     for r in flow[flow["row_type"] == "category"].itertuples()],
            "flowTotal": [int(total["status_quo_per_year"]), int(total["mi_plan_per_year"])],
            "composition": {d: [[r.category, float(r.status_quo_pct), float(r.mi_plan_pct)] for r in g.itertuples()]
                            for d, g in comp.groupby("dimension", sort=False)}}

    single = o[~o["group"].isin(REFORM_PLANS)].dropna(subset=["debt_30yr_bn"])
    best, worst = single.loc[single["debt_30yr_bn"].idxmin()], single.loc[single["debt_30yr_bn"].idxmax()]
    own = o[o["id"] == OWN_PLAN].iloc[0]
    stats = dict(outlook_stats, n_options=int((~o["group"].isin(REFORM_PLANS)).sum()), n_groups=len(REFORM_GROUPS),
                 n_plans=int(o["group"].isin(REFORM_PLANS).sum()),
                 best_name=best["option"], best_value=money_bn(best["debt_30yr_bn"]),
                 worst_name=worst["option"], worst_value=money_bn(worst["debt_30yr_bn"]),
                 plan_debt30=money_bn(own["debt_30yr_bn"]), n_parts=len(parts))
    payload = {"report": cfg["reform"]["report"], "groups": [label for _, label in REFORM_GROUPS], "options": options,
               "perImmigrant": per, "matrix": matrix, "plan": plan, "outlook": outlook}
    return payload, stats


def work_payload():
    """BLS labor-force series by nativity, paired so each measure shows foreign born beside native born."""
    import re
    man = sorted(CATALOG.glob("bls_foreign_born_fred_manifest_*.csv"))[-1]
    m = pd.read_csv(man, dtype=str).fillna("")
    measures = {}
    for r in m[m["status"] == "ok"].itertuples():
        title, _, unit = r.title.rpartition(" (")
        unit = unit.rstrip(")")
        who = "Foreign born" if re.search(r"foreign born", title, re.I) and "percent of native" not in title.lower() \
            else "Native born" if re.search(r"native born", title, re.I) and "percent of native" not in title.lower() \
            else "Foreign born as % of native born"
        name = re.sub(r"\s*[-:]\s*(Foreign|Native) Born(?=\s*(,|:|$))", "", title, flags=re.I).strip()
        name = re.sub(r"^(.*?), (Men|Women)$", r"\1: \2", name)
        if who.startswith("Foreign born as"):
            name = re.sub(r"Earnings of foreign born as percent of native born:\s*", "", name) + ": foreign-born earnings as % of native-born"
        s = pd.read_csv(DATA / "raw" / "bls_foreign_born" / r.local_path)
        s.columns = ["date", "value"]
        s = s.dropna()
        freq = "Monthly" if "Monthly" in unit else "Annual"
        key = name + " | " + unit
        measures.setdefault(key, {"name": name, "unit": unit.split(",")[0], "freq": freq, "series": {}})
        measures[key]["series"][who] = [[d[:7] if freq == "Monthly" else d[:4], float(v)] for d, v in s.values]
    out = sorted(measures.values(), key=lambda x: (x["freq"] != "Monthly", x["name"]))
    fb = next(x for x in out if x["name"].startswith("Unemployment Rate"))
    lf = next(x for x in out if x["name"].startswith("Civilian Labor Force Level"))
    last_u = {k: v[-1] for k, v in fb["series"].items()}
    last_l = {k: v[-1] for k, v in lf["series"].items()}
    share = last_l["Foreign born"][1] / (last_l["Foreign born"][1] + last_l["Native born"][1]) * 100
    # prime-age employment by nativity and sex, aggregated from the March CPS by tools/extract_microdata.py
    p = pd.read_csv(MICRO / "cps_prime_age.csv")
    years = sorted(int(y) for y in p["year"].unique())
    prime = {"years": years, "series": {}}
    for (nativity, sex), g in p.groupby(["nativity", "sex"]):
        g = g.set_index("year").reindex(years)
        prime["series"][f"{nativity}|{sex}"] = {c: [num(v) for v in g[c]] for c in PRIME_COLS}
    latest = p[p["year"] == years[-1]].set_index(["nativity", "sex"])
    now = latest["pct_employed"]
    stats = {"measures": len(out), "series": int((m["status"] == "ok").sum()),
             "prime_year": years[-1], "prime_first": years[0],
             "prime_fb": f"{now[('Foreign-born', 'All')]:.1f}", "prime_nb": f"{now[('U.S.-born', 'All')]:.1f}",
             "prime_fb_men": f"{now[('Foreign-born', 'Men')]:.1f}", "prime_nb_men": f"{now[('U.S.-born', 'Men')]:.1f}",
             "prime_fb_women": f"{now[('Foreign-born', 'Women')]:.1f}", "prime_nb_women": f"{now[('U.S.-born', 'Women')]:.1f}",
             "prime_share": f"{latest.loc[('Foreign-born', 'All'), 'share_of_employed']:.1f}",
             "month": month_label(last_u["Foreign born"][0]),
             "unemp_fb": last_u["Foreign born"][1], "unemp_nb": last_u["Native born"][1],
             "lf_fb": round(last_l["Foreign born"][1] / 1000, 1), "lf_share": round(share, 1)}
    return {"measures": out, "prime": prime}, stats


def library_payload():
    """Every file in the archive, from the manifests, and USCIS's historical processing times."""
    files, counts = [], {}
    newest = {}        # a later manifest of the same collection lists everything the earlier one did
    for path in sorted(CATALOG.glob("*_manifest_*.csv")):
        newest[path.name.split("_manifest_")[0]] = path
    for key, path in sorted(newest.items()):
        source, what = COLLECTIONS.get(key, (key, ""))
        m = pd.read_csv(path, dtype=str, encoding="utf-8-sig").fillna("")
        if "size_bytes" not in m.columns and "size_bytes_approx" in m.columns:
            m["size_bytes"] = m["size_bytes_approx"]
        for col in ("title", "url", "filename", "ext", "source_page", "size_bytes"):
            if col not in m.columns:
                m[col] = ""
        if "status" in m.columns:
            m = m[m["status"].isin(["ok", "too_large"])]
        if not (m["ext"] == "html").all():      # saved web pages are left out, unless the pages are the collection
            m = m[m["ext"] != "html"]
        for r in m.itertuples():
            size = int(r.size_bytes) if r.size_bytes.isdigit() else 0
            ext = r.ext or (r.filename.rsplit(".", 1)[-1].lower() if "." in r.filename else "")
            files.append([key, (r.title or r.filename)[:160], ext, size, r.url or r.source_page])
        counts[key] = [source, what, int(len(m))]
    keys = sorted(counts)
    kix = {k: i for i, k in enumerate(keys)}
    for f in files:
        f[0] = kix[f[0]]
    p = pd.read_csv(DATA / "history" / "uscis_processing_times.csv", dtype=str).fillna("")
    times = {}
    for r in p.itertuples():
        label = f"{r.form}: {r.form_description}"
        times.setdefault(label, {}).setdefault(r.classification, []).append(
            [int(r.fiscal_year), float(r.median_months) if r.median_months else None])
    sources = sorted({v[0] for v in counts.values()})
    stats = {"files": len(files), "collections": len(keys), "sources": len(sources),
             "gb": round(sum(f[3] for f in files) / 1e9, 1), "forms": len(times)}
    return {"collections": [[k, *counts[k]] for k in keys], "files": files, "times": times}, stats


def render(env, template, out, **ctx):
    html = env.get_template(template).render(**ctx)
    (SITE / out).write_text(html, encoding="utf-8")
    return len(html)


def build():
    cfg = load_config()
    meta = json.loads((DATA / "meta.json").read_text())
    env = Environment(loader=FileSystemLoader(TEMPLATES), autoescape=True)
    # "</" cannot appear inside an inline <script>; JSON allows "<\/".
    env.filters["scriptjson"] = lambda obj: json.dumps(obj, separators=(",", ":")).replace("</", "<\\/")
    env.globals["term"] = glossary_term(cfg)

    SITE.mkdir(exist_ok=True)
    (SITE / "data").mkdir(exist_ok=True)

    legal, legal_stats = legal_payload(cfg["legal"], meta["legal"], cfg)
    border, border_stats = border_payload(cfg["border"], meta["border"])
    common = dict(cfg=cfg, meta=meta, sources=meta["sources"])

    n1 = render(env, "index.html", "index.html", page=cfg["legal"], info=meta["legal"],
                stats=legal_stats, data=legal, **common)
    n2 = render(env, "border.html", "border.html", page=cfg["border"], info=meta["border"],
                stats=border_stats, data=border,
                first_label=month_label(meta["border"]["first_month"]),
                detail_label=month_label(meta["border"]["detail_from_month"]),
                latest_label=month_label(meta["border"]["latest_month"]), **common)

    map_data, map_stats = map_payload()
    map_data.update(map_extras())
    n3 = render(env, "map.html", "map.html", page=cfg["map"], info=meta.get("acs", {}),
                stats=map_stats, data=map_data, **common)
    groups_data, groups_stats = groups_payload()
    n4 = render(env, "groups.html", "groups.html", page=cfg["groups"], info=meta.get("acs", {}),
                stats=groups_stats, data=groups_data, **common)

    outlook, outlook_stats, estimates = visa_queue.outlook(cfg)
    waits, waits_stats = waits_payload()
    waits["outlook"] = outlook
    waits["nvc"] = visa_queue.waiting_list(cfg)
    waits["i130"] = visa_queue.family_pending()
    n5 = render(env, "waits.html", "waits.html", page=cfg["waits"], info={}, stats={**waits_stats, **outlook_stats},
                data=waits, **common)
    estimates.to_csv(SITE / "data" / "green_card_wait_estimates.csv", index=False)
    reform, reform_stats = reform_payload(cfg, outlook, outlook_stats)
    n10 = render(env, "reform.html", "reform.html", page=cfg["reform"], info={}, stats=reform_stats, data=reform, **common)
    for name in ("fiscal_impact_options.csv", "fiscal_impact_per_immigrant.csv", "mi_plan_flow.csv",
                 "mi_plan_composition.csv", "mi_plan_components.csv"):
        shutil.copy(REFORM / name, SITE / "data" / name)
    work_based, work_based_stats = visa_queue.employment_payload(cfg, outlook)
    work_based["fy"]["share"] = categories.share_series(cfg, work_based["fy"]["years"])
    n8 = render(env, "employment.html", "employment.html", page=cfg["employment"], info={}, stats=work_based_stats,
                data=work_based, **common)
    family, family_stats = visa_queue.family_payload(cfg, outlook, outlook_stats)
    n11 = render(env, "family.html", "family.html", page=cfg["family"], info={}, stats=family_stats, data=family, **common)
    other, other_stats = categories.other_payload(cfg)
    n12 = render(env, "other.html", "other.html", page=cfg["other"], info={}, stats=other_stats, data=other, **common)
    humanitarian, humanitarian_stats = categories.humanitarian_payload(cfg, outlook)
    n13 = render(env, "humanitarian.html", "humanitarian.html", page=cfg["humanitarian"], info={}, stats=humanitarian_stats,
                 data=humanitarian, **common)
    print(f"built site/humanitarian.html ({n13 / 1e6:.2f} MB) and site/other.html ({n12 / 1e6:.2f} MB)")
    guide, guide_stats = visa_queue.guide_payload(cfg, outlook_stats, categories.guide_groups(cfg))
    n9 = render(env, "guide.html", "guide.html", page=cfg["guide"], info={}, stats=guide_stats, data=guide, **common)
    print(f"built site/employment.html ({n8 / 1e6:.2f} MB), site/family.html ({n11 / 1e6:.2f} MB) and "
          f"site/guide.html ({n9 / 1e6:.2f} MB)")
    for name in ("adjustment_filing_dates.csv", "visa_bulletin_dates.csv", "uscis_filing_chart_choice.csv",
                 "visa_final_action_history.csv", "uscis_petitions_awaiting_visa.csv", "uscis_i140_by_year.csv",
                 "uscis_eb_adjustment_inventory.csv", "visa_numbers_used.csv", "visas_issued_abroad.csv", "green_cards_by_class_long.csv",
                 "green_card_dependents.csv", "nvc_waiting_list.csv", "perm_by_year.csv", "perm_by_country.csv",
                 "uscis_i130_by_quarter.csv", "us_population.csv", "perm_by_month.csv", "perm_pending_reported.csv", "dol_processing_times_monthly.csv",
                 "prevailing_wage_by_year.csv", "green_cards_special_immigrant_juveniles.csv",
                 "green_cards_detailed_classes.csv", "green_cards_cuban_adjustment.csv", "diversity_visa_program.csv",
                 "diversity_visa_by_country.csv", "refugee_ceilings_admissions.csv", "refugee_admissions_by_nationality.csv",
                 "asylum_grants_by_year.csv", "asylum_grants_by_nationality.csv", "uscis_affirmative_asylum.csv", "eoir_asylum.csv",
                 "eoir_court_caseload.csv", "uscis_sij_petitions.csv", "uscis_sij_petitions_by_country.csv",
                 "uscis_u_visa_petitions.csv", "uscis_t_visa_petitions.csv"):
        shutil.copy(DATA / "history" / name, SITE / "data" / name)

    work, work_stats = work_payload()
    n6 = render(env, "work.html", "work.html", page=cfg["work"], info={}, stats=work_stats, data=work, **common)
    library, library_stats = library_payload()
    n7 = render(env, "library.html", "library.html", page=cfg["library"], info={}, stats=library_stats,
                data=library, **common)
    shutil.copy(DATA / "history" / "uscis_processing_times.csv", SITE / "data" / "uscis_processing_times.csv")
    print(f"built site/work.html ({n6 / 1e6:.2f} MB) and site/library.html ({n7 / 1e6:.2f} MB)")

    for name in DOWNLOADS:
        shutil.copy(DATA / name, SITE / "data" / name)
    for name in ("acs_groups.csv", "acs_group_areas.csv", "cps_annual.csv", "cps_prime_age.csv"):
        shutil.copy(MICRO / name, SITE / "data" / name)
    for asset in ("favicon.svg", "preview.png", "apple-touch-icon.png"):
        src = TEMPLATES / asset
        if src.exists():
            shutil.copy(src, SITE / asset)

    print(f"built site/index.html ({n1 / 1e6:.2f} MB), site/border.html ({n2 / 1e6:.2f} MB), "
          f"site/map.html ({n3 / 1e6:.2f} MB), site/groups.html ({n4 / 1e6:.2f} MB), "
          f"site/waits.html ({n5 / 1e6:.2f} MB) and site/reform.html ({n10 / 1e6:.2f} MB)")


if __name__ == "__main__":
    build()
