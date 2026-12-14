"""
STEP 4 — render the site from the data.

Two pages, each from its own template, plus the CSVs for download:

  templates/index.html   -> site/index.html    legal immigration
  templates/border.html  -> site/border.html   border encounters
  data/*.csv             -> site/data/*.csv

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
import visa_queue
from common import DATA, SITE, TEMPLATES, load_config

BORDER_DIMS = ["agency", "border", "demographic", "nationality", "encounter_type"]
SECTOR_DIMS = ["agency", "border", "office", "encounter_type"]
COUNTRY_DIMS = ["country", "group", "class"]
REGION_DIMS = ["region", "group", "class"]
DOWNLOADS = ["border_monthly.csv", "border_sectors.csv", "border_annual.csv",
             "legal_annual.csv", "legal_classes.csv", "legal_countries.csv",
             "legal_regions.csv", "legal_nonimmigrants.csv", "acs_areas.csv"]
MICRO = DATA / "microdata"
GROUP_COLS = ["n", "population", "pct_of_immigrants", "pct_naturalized", "pct_recent", "pct_female", "pct_children",
              "pct_bachelors", "pct_less_hs", "pct_limited_english", "pct_employed", "pct_in_labor_force",
              "pct_homeowner", "pct_insured", "pct_medicaid", "median_age", "median_income",
              "median_fulltime_wage", "median_years_in_us"]
GROUP_MEASURES = [
    ("pct_naturalized", "Naturalized U.S. citizens", "%", "of the group"),
    ("pct_recent", "Arrived 2010 or later", "%", "of the group"),
    ("median_years_in_us", "Median years in the U.S.", "yrs", ""),
    ("median_age", "Median age", "yrs", ""),
    ("pct_female", "Women", "%", "of the group"),
    ("pct_children", "Children under 18", "%", "of the group"),
    ("pct_bachelors", "Bachelor's degree or higher", "%", "age 25+"),
    ("pct_less_hs", "No high-school diploma", "%", "age 25+"),
    ("pct_limited_english", "Speak English less than \"very well\"", "%", "age 5+"),
    ("pct_employed", "Employed", "%", "age 16–64"),
    ("pct_in_labor_force", "In the labor force", "%", "age 16–64"),
    ("median_income", "Median personal income", "$", "age 16+ with income"),
    ("median_fulltime_wage", "Median full-time wage", "$", "full-time, year-round"),
    ("pct_homeowner", "Live in an owned home", "%", "in households"),
    ("pct_insured", "Have health insurance", "%", "of the group"),
    ("pct_medicaid", "Covered by Medicaid", "%", "of the group"),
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


def legal_payload(cfg, meta):
    annual = pd.read_csv(DATA / "legal_annual.csv")
    classes = pd.read_csv(DATA / "legal_classes.csv")
    countries = pd.read_csv(DATA / "legal_countries.csv")
    regions = pd.read_csv(DATA / "legal_regions.csv")
    nonimm = pd.read_csv(DATA / "legal_nonimmigrants.csv")
    years = sorted(countries["fiscal_year"].unique())
    latest = int(years[-1])

    green = annual[annual["series"].str.startswith("Green cards")].set_index("year")["value"]
    natz = annual[annual["series"] == "Naturalizations"].set_index("year")["value"]
    refugees = annual[annual["series"] == "Refugee arrivals"].set_index("year")["value"]
    by_group = countries[countries["fiscal_year"] == latest].groupby("group")["green_cards"].sum()
    top = countries[(countries["fiscal_year"] == latest) & (countries["country"] != "Not broken out by country")] \
        .groupby("country")["green_cards"].sum().sort_values(ascending=False)
    family = int(by_group.get("Immediate relatives of citizens", 0) + by_group.get("Family-sponsored preferences", 0))
    stats = {
        "fy": latest,
        "green": int(green[latest]), "green_change": pct(green[latest], green.get(latest - 1)),
        "natz": int(natz[latest]), "natz_change": pct(natz[latest], natz.get(latest - 1)),
        "refugees": int(refugees[latest]), "refugees_change": pct(refugees[latest], refugees.get(latest - 1)),
        "family_share": round(family / green[latest] * 100, 1),
        "employment_share": round(by_group.get("Employment-based preferences", 0) / green[latest] * 100, 1),
        "top_country": top.index[0], "top_country_n": int(top.iloc[0]),
        "top_country_share": round(top.iloc[0] / green[latest] * 100, 1),
        "green_peak_year": int(green.idxmax()), "green_peak": int(green.max()),
    }
    payload = {
        "annual": {s: [[int(y), int(v)] for y, v in g[["year", "value"]].values]
                   for s, g in annual.groupby("series")},
        "classes": [[int(r.fiscal_year), r.group, r._3, int(r.new_arrivals), int(r.adjustments), int(r.total)]
                    for r in classes.itertuples()],
        "years": [int(y) for y in years],
        "countries": pack(countries, COUNTRY_DIMS, years, "fiscal_year", "green_cards"),
        "regions": pack(regions, REGION_DIMS, years, "fiscal_year", "green_cards"),
        "nonimmigrants": [[int(r.fiscal_year), r.category, r.visa, "" if pd.isna(r.code) else r.code,
                           int(r.admissions)] for r in nonimm.itertuples()],
        "events": cfg["events"],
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
               "measures": [{"key": k, "label": l, "unit": u, "who": w} for k, l, u, w in GROUP_MEASURES],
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
    "cbo": ("Congressional Budget Office", "Demographic outlook"),
    "ussc": ("Sentencing Commission", "Immigration offense reports"),
    "bjs": ("Bureau of Justice Statistics", "Immigration-related justice statistics"),
}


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
    stats = {"measures": len(out), "series": int((m["status"] == "ok").sum()),
             "month": month_label(last_u["Foreign born"][0]),
             "unemp_fb": last_u["Foreign born"][1], "unemp_nb": last_u["Native born"][1],
             "lf_fb": round(last_l["Foreign born"][1] / 1000, 1), "lf_share": round(share, 1)}
    return {"measures": out}, stats


def library_payload():
    """Every file in the archive, from the manifests, and USCIS's historical processing times."""
    files, counts = [], {}
    for path in sorted(CATALOG.glob("*_manifest_*.csv")):
        key = path.name.split("_manifest_")[0]
        source, what = COLLECTIONS.get(key, (key, ""))
        m = pd.read_csv(path, dtype=str, encoding="utf-8-sig").fillna("")
        if "size_bytes" not in m.columns and "size_bytes_approx" in m.columns:
            m["size_bytes"] = m["size_bytes_approx"]
        for col in ("title", "url", "filename", "ext", "source_page", "size_bytes"):
            if col not in m.columns:
                m[col] = ""
        if "status" in m.columns:
            m = m[m["status"].isin(["ok", "too_large"])]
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

    legal, legal_stats = legal_payload(cfg["legal"], meta["legal"])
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
    work_based, work_based_stats = visa_queue.employment_payload(cfg, outlook)
    n8 = render(env, "employment.html", "employment.html", page=cfg["employment"], info={}, stats=work_based_stats,
                data=work_based, **common)
    guide, guide_stats = visa_queue.guide_payload(cfg, outlook_stats)
    n9 = render(env, "guide.html", "guide.html", page=cfg["guide"], info={}, stats=guide_stats, data=guide, **common)
    print(f"built site/employment.html ({n8 / 1e6:.2f} MB) and site/guide.html ({n9 / 1e6:.2f} MB)")
    for name in ("adjustment_filing_dates.csv", "visa_bulletin_dates.csv", "uscis_filing_chart_choice.csv",
                 "visa_final_action_history.csv", "uscis_petitions_awaiting_visa.csv", "uscis_i140_by_year.csv",
                 "uscis_eb_adjustment_inventory.csv", "visa_numbers_used.csv", "green_cards_by_class_long.csv",
                 "green_card_dependents.csv", "nvc_waiting_list.csv", "perm_by_year.csv", "perm_by_country.csv",
                 "uscis_i130_by_quarter.csv"):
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
    for name in ("acs_groups.csv", "acs_group_areas.csv", "cps_annual.csv"):
        shutil.copy(MICRO / name, SITE / "data" / name)
    for asset in ("favicon.svg", "preview.png", "apple-touch-icon.png"):
        src = TEMPLATES / asset
        if src.exists():
            shutil.copy(src, SITE / asset)

    print(f"built site/index.html ({n1 / 1e6:.2f} MB), site/border.html ({n2 / 1e6:.2f} MB), "
          f"site/map.html ({n3 / 1e6:.2f} MB), site/groups.html ({n4 / 1e6:.2f} MB) "
          f"and site/waits.html ({n5 / 1e6:.2f} MB)")


if __name__ == "__main__":
    build()
