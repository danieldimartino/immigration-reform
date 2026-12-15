"""
The four ways to a green card as this site groups them: family, employment,
humanitarian and other. Used by step 4 (build_site.py) and checked by step 3.

DHS groups its classes of admission differently in three places:

  * special immigrant juveniles are inside DHS's fourth employment preference;
    here they are humanitarian, because they are children a court has found
    abused, abandoned or neglected, not workers;
  * green cards under the Cuban Adjustment Act are inside DHS's "refugees";
    here they are their own humanitarian class;
  * DHS's "other" holds relief laws, crime victims and Iraqi and Afghan allies
    (humanitarian here) beside the leftovers of the 1986 legalization and a few
    small classes (other here). The diversity lottery is "other" here.

Which detailed class goes where is the `suggested_group` column of
data/history/green_cards_detailed_classes.csv (written by
tools/extract_lpr_detailed_classes.py). `class_groups` in config.json moves a
class without touching that file.
"""
import pandas as pd

import visa_queue
from common import DATA

HIST = DATA / "history"
GROUPS = ("employment", "humanitarian", "other")
ALL, IMMEDIATE, PREFERENCES, EMPLOYMENT = ("All green cards", "Immediate relatives of U.S. citizens",
                                           "Family-sponsored preferences", "Employment-based preferences")
INSIDE = "employment_preferences"        # `counted_in` of the lines DHS prints under the fourth employment preference
JUVENILES = "Special immigrant juveniles"

# The humanitarian classes the pages name, beyond refugees, asylees and the Cuban
# Adjustment Act (which come from their own file) and juveniles. What is left is
# shown as "Other humanitarian laws".
HUMANITARIAN_CLASSES = [
    ("Iraqi and Afghan allies", ["Iraqi and Afghan special immigrants"]),
    ("Crime victims (U visa)", ["Victims of crimes (U visa)"]),
    ("Trafficking victims (T visa)", ["Victims of human trafficking (T visa)"]),
    ("Relief from deportation", ["Cancellation of removal or suspension of deportation",
                                 "Cancellation of removal, battered spouses and children (VAWA)",
                                 "Cancellation of removal, NACARA section 203", "Suspension of deportation, crewmen"]),
    ("1990s laws for Nicaraguans, Cubans and Haitians", ["NACARA section 202 (Nicaraguans and Cubans)",
                                                         "Haitian Refugee Immigration Fairness Act (HRIFA)"]),
    ("Parolees given residence by law", ["Parolees, Soviet and Indochinese", "Parolees, Indochinese",
                                         "Parolees, Polish and Hungarian", "Haitian parolees (Help HAITI Act of 2010)"]),
]
OTHER_HUMANITARIAN = "Other humanitarian laws"
OTHER_CLASSES = [
    ("Diversity lottery", ["Diversity lottery", "Diversity transition (1990 Act)"]),
    ("1986 legalization", ["1986 legalization (IRCA)", "1986 legalization, late applicants",
                           "1986 legalization, spouses and children"]),
    ("Children born abroad to residents", ["Children born abroad to permanent residents",
                                           "Children born after the parent's visa was issued"]),
]
EVERYTHING_ELSE = "Everything else"


def detailed(cfg):
    """DHS's detailed class table with a `group` column: the file's suggestion unless config moves the class."""
    d = pd.read_csv(HIST / "green_cards_detailed_classes.csv")
    moves = cfg.get("class_groups", {})
    unknown = set(moves) - set(d["class_name"].dropna())
    if unknown:
        raise ValueError(f"config class_groups names classes that are not in the detailed class table: {sorted(unknown)}")
    if set(moves.values()) - set(GROUPS):
        raise ValueError(f"config class_groups: a group must be one of {GROUPS}")
    d["group"] = d["class_name"].map(moves).fillna(d["suggested_group"])
    return d


def cuban():
    """Refugees, asylees and Cuban Adjustment Act green cards by fiscal year (1991 on)."""
    return pd.read_csv(HIST / "green_cards_cuban_adjustment.csv").set_index("fiscal_year")


def class_totals(d, names):
    """Green cards in the named classes by fiscal year.

    DHS withholds some lines; the people in them are still in the printed
    subtotal above, whose `not_in_printed_lines` says how many. A subtotal that
    belongs to one class carries that class's name, so its gap is added back.
    """
    lines = d[(d["level"] == "line") & d["class_name"].isin(names)].groupby("fiscal_year")["total"].sum()
    gaps = d[(d["level"] == "subtotal") & d["class_name"].isin(names)].groupby("fiscal_year")["not_in_printed_lines"].sum()
    return lines.add(gaps, fill_value=0)


def ways(cfg):
    """Green cards by fiscal year in the four ways, each year from its own yearbook (fiscal 1996 on).

    Columns: All green cards, immediate, preferences, employment, humanitarian,
    other, plus `juveniles` and `moved` (every EB-4 line counted outside
    employment, juveniles included).
    """
    d = detailed(cfg)
    ref = d[d["level"] == "reference"].pivot(index="fiscal_year", columns="class_name", values="total")
    lines, subs = d[d["level"] == "line"], d[d["level"] == "subtotal"]
    inside = lines["counted_in"] == INSIDE
    # A class outside the preferences that the file calls employment (a few dozen people in the 1990s) stays in "other",
    # so that employment here is always DHS's employment preferences less the lines moved out of them.
    moved = lines[inside & (lines["group"] != "employment")].groupby("fiscal_year")["total"].sum()
    humanitarian = (lines[lines["group"] == "humanitarian"].groupby("fiscal_year")["total"].sum()
                    .add(subs[subs["group"] == "humanitarian"].groupby("fiscal_year")["not_in_printed_lines"].sum(), fill_value=0))
    out = pd.DataFrame({ALL: ref[ALL], "immediate": ref[IMMEDIATE], "preferences": ref[PREFERENCES]})
    out["moved"] = moved.reindex(out.index).fillna(0)
    out["employment"] = ref[EMPLOYMENT] - out["moved"]
    out["humanitarian"] = humanitarian.reindex(out.index).fillna(0)
    out["other"] = out[ALL] - out["immediate"] - out["preferences"] - out["employment"] - out["humanitarian"]
    out["juveniles"] = class_totals(d, [JUVENILES]).reindex(out.index).fillna(0)
    if (out[["employment", "humanitarian", "other"]] < 0).any().any():
        raise ValueError("the four ways to a green card do not fit inside the yearly total in some year")
    return out.astype(int)


def long_ways(cfg):
    """The four ways since 1986, for share-of-all charts.

    Totals, family and employment are the long table's (visa_queue.long_classes,
    juveniles already out of employment). Humanitarian is refugees and asylees
    plus juveniles plus, from fiscal 1996, the smaller humanitarian classes of
    the detailed table. Before 1996 those smaller classes cannot be separated
    and stay in "other", which in 1989 to 1992 is mostly the 1986 legalization.
    """
    wide = visa_queue.long_classes()
    sij = visa_queue.juveniles()["sij_green_cards"].reindex(wide.index).fillna(0)
    own = ways(cfg)
    asylum = cuban()["refugees_and_asylees_printed"]
    # Humanitarian green cards beyond refugees, asylees and juveniles. The long table is DHS's later, revised count,
    # which already has the Iraqi and Afghan lines of fiscal 2007 to 2009 outside the employment preferences.
    extra = (own["humanitarian"] - asylum.reindex(own.index) - own["juveniles"]).reindex(wide.index).fillna(0)
    out = pd.DataFrame({ALL: wide[ALL], "immediate": wide["Immediate relatives of citizens"],
                        "preferences": wide["Family-sponsored preferences"],
                        "employment": wide["Employment-based preferences"],
                        "humanitarian": wide["Refugees and asylees"] + sij + extra})
    out["other"] = out[ALL] - out[["immediate", "preferences", "employment", "humanitarian"]].sum(axis=1)
    if (out < 0).any().any():
        raise ValueError("the long-run four ways do not fit inside the yearly total in some year")
    return out


SHARE_SERIES = [("employment", "Work"), ("immediate", "Close relatives of citizens"), ("preferences", "Other relatives"),
                ("humanitarian", "Humanitarian"), ("other", "Other, including the lottery and the 1986 legalization")]


def share_series(cfg, years):
    """Each way in as a percentage of all green cards, for the given fiscal years (work first)."""
    w = long_ways(cfg)
    if set(years) - set(w.index):
        raise ValueError("the share chart asks for fiscal years the long-run table does not have")
    w = w.loc[years]
    return [{"name": label, "values": [round(float(v), 2) for v in w[col] / w[ALL] * 100]} for col, label in SHARE_SERIES]


GUIDE = [("immediate", "Close relatives of U.S. citizens", "spouses, young children and parents; no yearly limit", "family.html"),
         ("preferences", "Other relatives", "adult children, siblings, and families of green-card holders", "family.html"),
         ("employment", "Work", "workers, investors and their families", "employment.html"),
         ("humanitarian", "Humanitarian", "refugees, asylees, Cubans, abused or abandoned children, crime victims, wartime allies",
          "humanitarian.html"),
         ("other", "Other", "the diversity lottery and a few small classes", "other.html")]


def guide_groups(cfg):
    """The latest year's green cards by way in, for the Start here page."""
    w = ways(cfg)
    row = w.loc[w.index.max()]
    return [{"name": label, "note": note, "href": href, "n": int(row[col]), "share": float(row[col] / row[ALL] * 100)}
            for col, label, note, href in GUIDE]


def humanitarian_classes(cfg):
    """Humanitarian green cards by class and fiscal year (1996 on), adding up to ways()['humanitarian']."""
    d = detailed(cfg)
    own, c = ways(cfg), cuban()
    out = pd.DataFrame({"Refugees": c["refugees_without_cuban_adjustment"], "Cuban Adjustment Act": c["cuban_adjustment_act"],
                        "Asylees": c["asylees_printed"]}).reindex(own.index)
    out[JUVENILES] = own["juveniles"]
    for label, names in HUMANITARIAN_CLASSES:
        out[label] = class_totals(d[d["group"] == "humanitarian"], names).reindex(own.index).fillna(0)
    out[OTHER_HUMANITARIAN] = own["humanitarian"] - out.sum(axis=1)
    if (out < -15).any().any():       # DHS rounds each cell to the nearest 10 from fiscal 2023
        raise ValueError("the humanitarian classes add up to more than the humanitarian total in some year")
    return out.clip(lower=0).astype(int)


def other_classes(cfg):
    """Green cards outside family, employment and humanitarian by class and fiscal year (1996 on)."""
    d = detailed(cfg)
    own = ways(cfg)
    rest = d[(d["group"] != "humanitarian") & (d["counted_in"] != INSIDE)]
    out = pd.DataFrame({label: class_totals(rest, names).reindex(own.index).fillna(0) for label, names in OTHER_CLASSES})
    out[EVERYTHING_ELSE] = own["other"] - out.sum(axis=1)
    if (out < -15).any().any():
        raise ValueError("the classes on the Other immigration page add up to more than its total in some year")
    return out.clip(lower=0).astype(int)


WHAT = {    # one plain sentence for each small class that still gives out green cards
    "Diversity lottery": "Winners of the yearly lottery for people from countries that send few immigrants, with their spouses and children.",
    "1986 legalization (IRCA)": "People who had lived here unlawfully since before 1982, or did farm work, and were legalized by the Immigration Reform and Control Act of 1986.",
    "1986 legalization, late applicants": "People allowed by a later law to apply late for the 1986 legalization.",
    "1986 legalization, spouses and children": "Spouses and children of people legalized under the 1986 act.",
    "Children born abroad to permanent residents": "Babies born abroad to a green-card holder during a temporary trip out of the country.",
    "Children born after the parent's visa was issued": "Babies born after a parent's immigrant visa was issued and before the family arrived.",
    "American Indians born in Canada": "People born in Canada with at least half American Indian ancestry, who have a right to live in the United States.",
    "Foreign government officials (section 13)": "Diplomats and their families who cannot return home; the law allows 50 a year.",
    "Born in the United States to foreign diplomats": "Children born here to accredited diplomats, who are not citizens at birth.",
    "Registry (residents since before 1972)": "People who have lived in the United States continuously since before January 1, 1972.",
    "Private bills": "People given a green card by an act of Congress that names them.",
    "Presumed lawfully admitted": "People whose lawful admission long ago is presumed because the record is missing.",
}


def small_classes(cfg, fiscal_year):
    """Every class on the Other immigration page in one fiscal year, largest first: [name, green cards, what it is]."""
    d = detailed(cfg)
    rest = d[(d["fiscal_year"] == fiscal_year) & (d["group"] != "humanitarian") & (d["counted_in"] != INSIDE)]
    names = rest.loc[rest["level"] == "line", "class_name"].dropna().unique()
    s = pd.Series({name: class_totals(rest, [name]).get(fiscal_year, 0) for name in names}).sort_values(ascending=False)
    return [[name, int(v), WHAT.get(name, "")] for name, v in s.items() if v > 0]


# ---------------------------------------------------------------- Legal immigration page

# DHS's table by country of birth is coarser than its national table: one figure for all of EB-4 (workers and
# juveniles), one for refugees and asylees together, one for every remaining small class. The explorer's
# categories follow what can be told apart by country.
FAMILY_1, FAMILY_2 = "Immediate relatives of citizens", "Family-sponsored preferences"
WORK, EB4_MIXED = "Employment-based (EB-1, EB-2, EB-3, EB-5)", "EB-4: workers and juveniles together"
HUMANITARIAN, OTHER = "Humanitarian", "Other, including the diversity lottery"
EXPLORER_GROUPS = [FAMILY_1, FAMILY_2, WORK, EB4_MIXED, HUMANITARIAN, OTHER]
EB4_CLASS, ASYLUM_CLASS, CUBAN_CLASS = "Special immigrants and juveniles (EB-4)", "Refugees and asylees", "Cuban Adjustment Act"
# Refugees and asylees are two classes only for the whole country. By country or region of birth DHS, and the INS
# before it, have printed one figure for both in every yearbook since 1989, so ASYLUM_CLASS stays in the tables by place.
REFUGEE_CLASS, ASYLEE_CLASS = "Refugees", "Asylees"
SMALL_CLASS, WITHHELD = "Smaller classes, mostly humanitarian", "Not broken out by country"
BY_COUNTRY = {      # (DHS group, DHS class) in legal_countries.csv -> (category, class) in the explorer
    "Special immigrants (EB-4)": (EB4_MIXED, EB4_CLASS), "Refugees and asylees": (HUMANITARIAN, ASYLUM_CLASS),
    "Other classes": (HUMANITARIAN, SMALL_CLASS), WITHHELD: (HUMANITARIAN, WITHHELD), "Diversity lottery": (OTHER, "Diversity lottery"),
}
DHS_GROUPS = {"Immediate relatives of citizens": FAMILY_1, "Family-sponsored preferences": FAMILY_2,
              "Employment-based preferences": WORK}
CUBA, CUBA_REGION = "Cuba", "North America"


def _regroup(df, place):
    """Rename DHS's groups and classes to the explorer's, and split the Cuban Adjustment Act out of Cuba's row."""
    df = df.copy()
    known = df["class"].isin(BY_COUNTRY)
    mapped = df.loc[known, "class"].map(BY_COUNTRY)
    if set(df.loc[~known, "group"]) - set(DHS_GROUPS):
        raise ValueError(f"the green-card tables have a class this site does not place: {sorted(set(df.loc[~known, 'group']))}")
    df.loc[~known, "group"] = df.loc[~known, "group"].map(DHS_GROUPS)
    df.loc[known, "group"] = [g for g, _ in mapped]
    df.loc[known, "class"] = [c for _, c in mapped]
    # Cubans who got a green card under the Act are counted by DHS among "refugees". By place of birth the
    # Act is not named, so Cuba's refugee-and-asylee figure is split: the Act's count of Cubans, and the rest.
    act = cuban()["cubans_cu6"]
    key = CUBA if place == "country" else CUBA_REGION
    rows = df[(df[place] == key) & (df["class"] == ASYLUM_CLASS)]
    if set(df["fiscal_year"]) - set(rows["fiscal_year"]) or set(rows["fiscal_year"]) - set(act.index):
        raise ValueError(f"no refugee-and-asylee row for {key}, or no Cuban Adjustment Act count, in some fiscal year")
    moved = rows.assign(green_cards=[min(int(n), int(act[y])) for y, n in zip(rows["fiscal_year"], rows["green_cards"])])
    df.loc[rows.index, "green_cards"] = rows["green_cards"] - moved["green_cards"]
    return pd.concat([df, moved.assign(**{"class": CUBAN_CLASS})], ignore_index=True)


def explorer(countries, regions, classes, cfg):
    """The three green-card tables as the Legal immigration page shows them.

    Returns (countries, regions, national), the last one as
    fiscal_year, group, class, new_arrivals, adjustments, total with the page's
    category and class names. Refugees and asylees stay two classes there,
    because nationally DHS counts them apart.
    """
    by_country, by_region = _regroup(countries, "country"), _regroup(regions, "region")
    d, c = detailed(cfg), cuban()
    lines = d[d["level"] == "line"]

    def split(names):       # arrivals and adjustments of one detailed class, by fiscal year
        g = lines[lines["class_name"].isin(names)].groupby("fiscal_year")[["new_arrivals", "adjustments", "total"]].sum()
        return g.astype(int)

    nat = classes.copy()
    known = nat["group"].isin(DHS_GROUPS) & (nat["class"] != "Special immigrants (EB-4)")
    nat.loc[known, "group"] = nat.loc[known, "group"].map(DHS_GROUPS)
    nat.loc[nat["class"] == "Special immigrants (EB-4)", ["group", "class"]] = [EB4_MIXED, EB4_CLASS]
    apart = nat["group"] == "Refugees and asylees"
    if set(nat.loc[apart, "class"]) != {REFUGEE_CLASS, ASYLEE_CLASS}:
        raise ValueError("legal_classes.csv no longer lists refugees and asylees as two classes")
    nat.loc[apart, "group"] = HUMANITARIAN
    nat.loc[nat["group"] == "Other classes", ["group", "class"]] = [HUMANITARIAN, SMALL_CLASS]
    nat.loc[nat["group"] == "Diversity lottery", "group"] = OTHER
    if set(nat["group"]) - set(EXPLORER_GROUPS):
        raise ValueError(f"legal_classes.csv has a group this site does not place: {sorted(set(nat['group']) - set(EXPLORER_GROUPS))}")
    nat = nat.groupby(["fiscal_year", "group", "class"], as_index=False)[["new_arrivals", "adjustments", "total"]].sum()
    # the Act's Cubans move from refugees to their own class; all of them adjust status inside the country
    out = []
    for r in nat.itertuples(index=False):
        if r[2] != REFUGEE_CLASS:
            out.append(list(r))
            continue
        n = int(c.loc[r.fiscal_year, "cubans_cu6"])
        if n > r.adjustments:
            raise ValueError(f"FY{r.fiscal_year}: more Cuban Adjustment Act green cards than refugee adjustments")
        out.append([r.fiscal_year, r.group, REFUGEE_CLASS, r.new_arrivals, r.adjustments - n, r.total - n])
        out.append([r.fiscal_year, r.group, CUBAN_CLASS, 0, n, n])
    national = pd.DataFrame(out, columns=["fiscal_year", "group", "class", "new_arrivals", "adjustments", "total"])
    return by_country, by_region, national


def national_classes(by_country):
    """Green cards by category and class for the whole country, every year of the by-country table.

    Each class is the sum of the by-country table, so the totals are the same
    whichever way the page breaks them down. Humanitarian is the exception
    inside its own total: by country DHS prints refugees and asylees as one
    figure and withholds a few cells, while its national table of detailed
    classes counts refugees and asylees apart and withholds nothing. So the
    by-country lines (refugees and asylees together, the smaller classes, the
    withheld cells) become refugees, asylees and the smaller classes. Refugees
    and asylees are the printed national counts, refugees less the Cubans of
    the Cuban Adjustment Act; the smaller classes are what is left.

    Returns fiscal_year, group, class, green_cards.
    """
    t = by_country.groupby(["fiscal_year", "group", "class"], as_index=False)["green_cards"].sum()
    inside = t["group"] == HUMANITARIAN
    if set(t.loc[inside, "class"]) - {ASYLUM_CLASS, SMALL_CLASS, WITHHELD, CUBAN_CLASS}:
        raise ValueError("the by-country table has a humanitarian class the national split does not expect")
    c = cuban()
    rows = []
    for fy, whole in t[inside].groupby("fiscal_year")["green_cards"].sum().items():
        asylees, act = int(c.loc[fy, "asylees_printed"]), int(c.loc[fy, "cubans_cu6"])
        refugees = int(c.loc[fy, "refugees_and_asylees_printed"]) - asylees - act
        small = int(whole) - refugees - asylees - act
        if min(refugees, asylees, act, small) < 0:
            raise ValueError(f"FY{fy}: refugees, asylees and the Cuban Adjustment Act do not fit inside the humanitarian total")
        rows += [[fy, HUMANITARIAN, REFUGEE_CLASS, refugees], [fy, HUMANITARIAN, ASYLEE_CLASS, asylees],
                 [fy, HUMANITARIAN, CUBAN_CLASS, act], [fy, HUMANITARIAN, SMALL_CLASS, small]]
    out = pd.concat([t[~inside], pd.DataFrame(rows, columns=list(t.columns))], ignore_index=True)
    return out.sort_values(["fiscal_year", "group", "class"], ignore_index=True)


def eb4_split(cfg, fiscal_year):
    """EB-4 green cards in one year: workers with their families, and juveniles."""
    own = ways(cfg).loc[fiscal_year]
    d = detailed(cfg)
    eb4 = d[(d["level"] == "line") & (d["counted_in"] == INSIDE) & (d["fiscal_year"] == fiscal_year)]["total"].sum()
    return {"workers": int(eb4 - own["moved"]), "juveniles": int(own["juveniles"])}


# ---------------------------------------------------------------- Other immigration page

REGIONS = [("Africa", "Africa"), ("Europe", "Europe"), ("Asia", "Asia"),
           ("South America, Central America, and the Caribbean", "Latin America and the Caribbean"),
           ("Oceania", "Oceania"), ("North America", "North America")]


def diversity():
    program = pd.read_csv(HIST / "diversity_visa_program.csv").set_index("program_year")
    places = pd.read_csv(HIST / "diversity_visa_by_country.csv")
    return program, places


def other_payload(cfg):
    own, classes = ways(cfg), other_classes(cfg)
    years = [int(y) for y in own.index]
    latest = years[-1]
    program, places = diversity()

    lottery = program[program["entries"].notna()]
    lyears = [int(y) for y in lottery.index]
    num = lambda s: [None if pd.isna(v) else int(v) for v in s]
    visas = program["visas_and_adjustments"].dropna()
    by_region = places[(places["measure"] == "visas_and_adjustments") & (places["level"] == "region")]
    ryears = sorted(int(y) for y in by_region["program_year"].unique())
    region = by_region.pivot(index="program_year", columns="foreign_state", values="value").reindex(ryears).fillna(0)
    if set(region.columns) != {r for r, _ in REGIONS}:
        raise ValueError(f"the diversity visa table has regions this page does not expect: {sorted(region.columns)}")

    def top(measure, year, n=12):
        g = places[(places["measure"] == measure) & (places["level"] == "country") & (places["program_year"] == year)]
        g = g.dropna(subset=["value"]).sort_values("value", ascending=False)
        labels = dict(REGIONS)
        return {"year": int(year), "total": int(g["value"].sum()),
                "rows": [[r.foreign_state.title() if r.foreign_state.isupper() else r.foreign_state,
                          labels.get(r.region, r.region), int(r.value)] for r in g.head(n).itertuples()]}

    last_visas, last_lottery = int(visas.index.max()), lyears[-1]
    selected_year = int(places[places["measure"] == "selected"]["program_year"].max())
    dv = {"years": lyears, "entries": num(lottery["entries"]), "selected": num(lottery["selected"]),
          "limit": num(lottery["limit_printed"]), "withFamily": num(lottery["entries_with_family"]),
          "visas": [None if y not in visas.index else int(visas[y]) for y in lyears],
          "visaYears": [int(y) for y in visas.index], "visaValues": [int(v) for v in visas],
          "regions": {"years": ryears, "names": [label for _, label in REGIONS],
                      "values": [[int(region.loc[y, r]) for r, _ in REGIONS] for y in ryears]},
          "topVisas": top("visas_and_adjustments", last_visas), "topSelected": top("selected", selected_year)}

    lot_dhs = int(classes.loc[latest, "Diversity lottery"])
    stats = {"fy": latest, "first_fy": years[0], "other": f"{int(own.loc[latest, 'other']):,}",
             "other_share": f"{own.loc[latest, 'other'] / own.loc[latest, ALL] * 100:.0f}",
             "lottery": f"{lot_dhs:,}", "lottery_share": f"{lot_dhs / own.loc[latest, 'other'] * 100:.0f}",
             "dv_year": last_lottery, "entries": visa_queue.round_words(int(lottery.loc[last_lottery, "entries"])),
             "selected": f"{int(lottery.loc[last_lottery, 'selected']):,}",
             "dv_limit": f"{int(lottery.loc[last_lottery, 'limit_printed']):,}",
             "chance": f"{lottery.loc[last_lottery, 'selected'] / lottery.loc[last_lottery, 'entries'] * 100:.1f}",
             "state_fy": last_visas, "state_visas": f"{int(visas[last_visas]):,}"}
    payload = {"years": years,
               "classes": [{"name": name, "values": [int(v) for v in classes[name]]} for name in classes.columns],
               "share": [round(float(v), 2) for v in own["other"] / own[ALL] * 100],
               "small": {"fy": latest, "rows": small_classes(cfg, latest)}, "dv": dv}
    return payload, stats


# ---------------------------------------------------------------- Humanitarian page

CHART_CLASSES = [      # at most seven colors: the classes of humanitarian_classes() as the chart groups them
    ("Refugees", ["Refugees"]), ("Cuban Adjustment Act", ["Cuban Adjustment Act"]), ("Asylees", ["Asylees"]),
    ("Abused or abandoned children", [JUVENILES]), ("Iraqi and Afghan allies", ["Iraqi and Afghan allies"]),
    ("Crime and trafficking victims", ["Crime victims (U visa)", "Trafficking victims (T visa)"]),
]
CHART_REST = "Relief from deportation and other laws"


def _hist(name, **kw):
    return pd.read_csv(HIST / name, low_memory=False, **kw)


def _ints(values):
    return [None if pd.isna(v) else int(v) for v in values]


def refugees():
    """State's count of refugees admitted against the President's ceiling, and where they came from."""
    r = _hist("refugee_ceilings_admissions.csv")
    full, part = r[r["partial_year"] == 0], r[r["partial_year"] == 1]
    out = {"years": _ints(full["fiscal_year"]), "admitted": _ints(full["admitted"]), "ceiling": _ints(full["ceiling"])}
    if len(part):
        p = part.iloc[-1]
        out["partial"] = {"fy": int(p["fiscal_year"]), "admitted": int(p["admitted"]), "asOf": visa_queue.month_year(p["admitted_as_of"]),
                          "ceiling": None if pd.isna(p["ceiling"]) else int(p["ceiling"])}
    n = _hist("refugee_admissions_by_nationality.csv")
    n = n[(n["series"] == "state_year_sheet") & (n["partial_year"] == 0)]
    by_year = {}
    for fy, g in n.groupby("fiscal_year"):
        total = g.loc[g["level"] == "total", "admitted"]
        c = g[(g["level"] == "country") & g["admitted"].notna()].sort_values("admitted", ascending=False)
        if len(total) != 1:
            raise ValueError(f"refugees by nationality FY{fy}: expected one total row")
        by_year[int(fy)] = {"total": int(total.iloc[0]), "rows": [[r.nationality, int(r.admitted)] for r in c.head(8).itertuples()]}
    out["nationality"] = by_year
    return out


def asylum():
    """Asylum granted by route, the largest nationalities, and applications waiting at USCIS and in court."""
    g = _hist("asylum_grants_by_year.csv")
    n = _hist("asylum_grants_by_nationality.csv")
    fy = int(n["fiscal_year"].max())
    c = n[(n["fiscal_year"] == fy) & (n["level"] == "country") & ~n["name"].isin(["All other countries", "Unknown"])]
    c = c.pivot_table(index="name", columns="route", values="granted", aggfunc="sum").fillna(0)
    c = c.loc[c.sum(axis=1).sort_values(ascending=False).index].head(10)
    a = _hist("uscis_affirmative_asylum.csv")
    a = a[a["pending_end"].notna() & a["period_end"].notna()]
    monthly = a[(a["series"] == "asylum_office_workload") & (a["period_type"] == "month")].set_index("period_end")["pending_end"]
    quarterly = a[(a["series"] == "all_forms_quarterly") & (a["period_type"] == "quarter")].set_index("period_end")["pending_end"]
    e = _hist("eoir_asylum.csv")
    court = e[(e["series"] == "Adjudication Statistics")].pivot(index="fiscal_year", columns="measure", values="value")
    first = int(monthly.index.min()[:4]) + (1 if monthly.index.min()[5:7] > "09" else 0)
    years = list(range(first, int(court.index.max()) + 1))
    uscis = []
    for y in years:      # the monthly office reports run to September 2019, the quarterly all-forms report after
        key = f"{y}-09-30"
        uscis.append(int(monthly[key]) if key in monthly.index else int(quarterly[key]) if key in quarterly.index else None)
    last_q = quarterly.index.max()
    caseload = _hist("eoir_court_caseload.csv").set_index("fiscal_year")
    cfy = int(court.index.max())
    return {"years": _ints(g["fiscal_year"]), "affirmative": _ints(g["affirmative"]), "defensive": _ints(g["defensive"]),
            "top": {"fy": fy, "rows": [[name, int(r.get("affirmative", 0)), int(r.get("defensive", 0))] for name, r in c.iterrows()]},
            "pending": {"years": years, "uscis": uscis, "court": [int(court.loc[y, "pending"]) if y in court.index else None for y in years],
                        "uscisLatest": {"n": int(quarterly[last_q]), "asOf": visa_queue.month_year(last_q)},
                        "court_fy": cfy, "courtFiled": int(court.loc[cfy, "received"]), "courtGranted": int(court.loc[cfy, "granted"]),
                        "courtDenied": int(court.loc[cfy, "denied"]), "allCases": int(caseload.loc[cfy, "pending_cases"])}}


def juvenile_petitions(cfg, outlook):
    """Juvenile petitions at USCIS beside the green cards juveniles received, and the EB-4 line they wait in."""
    s = _hist("uscis_sij_petitions.csv")
    y = s[s["period_type"] == "fiscal_year"].set_index("fiscal_year")
    q = s[s["period_type"] == "quarter"].sort_values("period_end").iloc[-1]
    cards = visa_queue.juveniles()["sij_green_cards"]
    years = _ints(y.index)
    both = [v for v in years if v in cards.index]
    d = _hist("uscis_sij_pending_detail.csv")
    d = d[d["as_of"] == d["as_of"].max()]
    late = d[(d["row_type"] == "bucket") & (d["days_min"] >= 180)]["petitions"].sum()
    c = _hist("uscis_sij_petitions_by_country.csv")
    cy = c[(c["table"] == "Table 20") & (c["first_fiscal_year"] == c["last_fiscal_year"])]
    cfy = int(cy["last_fiscal_year"].max())
    cy = cy[cy["last_fiscal_year"] == cfy].sort_values("petitions_received", ascending=False)
    wait = outlook["wait"]["EB4"]["Rest of the World"]
    return {"years": years, "received": _ints(y["received"]), "approved": _ints(y["approved"]),
            "cards": [int(cards[v]) if v in cards.index else None for v in years],
            "sumYears": [both[0], both[-1]], "sumApproved": int(y.loc[both, "approved"].sum()), "sumCards": int(cards[both].sum()),
            "pending": {"n": int(q["pending"]), "asOf": visa_queue.month_year(q["period_end"]), "late": int(late)},
            "countries": {"fy": cfy, "total": int(y.loc[cfy, "received"]), "rows": [[r.country, int(r.petitions_received)] for r in cy.itertuples()]},
            "line": {"petitions": int(outlook["petitions"]["EB4"]["Rest of the World"]), "people": int(outlook["people"]["EB4"]["Rest of the World"]),
                     "limit": int(outlook["limit"]["EB4"]) if isinstance(outlook["limit"], dict) else int(cfg["visa_limits"]["employment"]["EB4"]),
                     "wait": wait["text"], "asOf": outlook["asOf"]["employment"]}}


def victim_visas(cfg):
    """U visas (crime victims) and T visas (trafficking victims): petitions from victims, approvals and the pile waiting."""
    out = {}
    for key, name, cap in (("u", "U visa", cfg["humanitarian_limits"]["u_visa"]), ("t", "T visa", cfg["humanitarian_limits"]["t_visa"])):
        v = _hist(f"uscis_{key}_visa_petitions.csv")
        y = v[v["period_type"] == "year"].pivot(index="fiscal_year", columns="applicant_type", values=["received", "approved", "pending"])
        q = v[v["period_type"] == "quarter"]
        q = q[q["period_end"] == q["period_end"].max()].set_index("applicant_type")
        years = _ints(y.index)
        last = years[-1]
        out[key] = {"name": name, "cap": int(cap), "years": years,
                    "received": _ints(y[("received", "principal")]), "approved": _ints(y[("approved", "principal")]),
                    "pending": _ints(y[("pending", "principal")]), "pendingFamily": _ints(y[("pending", "family")]),
                    "latest": {"asOf": visa_queue.month_year(q["period_end"].iloc[0]), "principal": int(q.loc["principal", "pending"]),
                               "family": int(q.loc["family", "pending"])},
                    "lastApproved": int(y.loc[last, ("approved", "principal")]), "lastReceived": int(y.loc[last, ("received", "principal")])}
    return out


def humanitarian_payload(cfg, outlook):
    own, classes = ways(cfg), humanitarian_classes(cfg)
    years = [int(y) for y in own.index]
    latest = years[-1]
    named = [n for _, names in CHART_CLASSES for n in names]
    chart = [{"name": label, "values": _ints(classes[names].sum(axis=1))} for label, names in CHART_CLASSES]
    chart.append({"name": CHART_REST, "values": _ints(classes.drop(columns=named).sum(axis=1))})
    c = cuban()
    ref, asy, sij, vic = refugees(), asylum(), juvenile_petitions(cfg, outlook), victim_visas(cfg)
    payload = {"years": years, "chart": chart, "share": [round(float(v), 2) for v in own["humanitarian"] / own[ALL] * 100],
               "classes": [{"name": n, "values": _ints(classes[n])} for n in classes.columns],
               "cuban": {"years": _ints(c.index), "values": _ints(c["cuban_adjustment_act"])},
               "refugees": ref, "asylum": asy, "juveniles": sij, "victims": vic}
    hum = int(own.loc[latest, "humanitarian"])
    rfy = ref["years"][-1]
    u = vic["u"]
    stats = {"fy": latest, "first_fy": years[0], "humanitarian": f"{hum:,}", "share": f"{hum / own.loc[latest, ALL] * 100:.0f}",
             "cuban": f"{int(c.loc[latest, 'cuban_adjustment_act']):,}", "cuban_share": f"{c.loc[latest, 'cuban_adjustment_act'] / hum * 100:.0f}",
             "refugees_printed": f"{int(c.loc[latest, 'refugees_and_asylees_printed'] - c.loc[latest, 'asylees_printed']):,}",
             "refugees_own": f"{int(c.loc[latest, 'refugees_without_cuban_adjustment']):,}",
             "refugee_fy": rfy, "refugees_admitted": f"{ref['admitted'][-1]:,}",
             "refugee_ceiling": f"{ref['ceiling'][-1]:,}" if ref["ceiling"][-1] else "not set",
             "refugee_first": ref["years"][0],
             "asylum_waiting": visa_queue.round_words(asy["pending"]["uscisLatest"]["n"] + asy["pending"]["court"][-1]),
             "asylum_uscis": f"{asy['pending']['uscisLatest']['n']:,}", "asylum_uscis_as_of": asy["pending"]["uscisLatest"]["asOf"],
             "asylum_court": f"{asy['pending']['court'][-1]:,}", "court_fy": asy["pending"]["court_fy"],
             "grants_fy": asy["years"][-1], "grants_first": asy["years"][0],
             "eb4_petitions": f"{sij['line']['petitions']:,}", "eb4_wait": sij["line"]["wait"], "eb4_limit": f"{sij['line']['limit']:,}",
             "line_as_of": sij["line"]["asOf"], "sij_first": sij["years"][0], "sij_last": sij["years"][-1],
             "u_cap": f"{u['cap']:,}", "t_cap": f"{vic['t']['cap']:,}", "u_first": u["years"][0], "victims_as_of": u["latest"]["asOf"],
             "cuban_first": int(c.index.min())}
    return payload, stats
