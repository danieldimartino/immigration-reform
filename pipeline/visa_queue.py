"""
Green-card lines: who is waiting, how many visas the law allows, and the years between.

Used by build_site.py (step 4) for the Start here, Through work and Green card
waits pages. It reads the tables in data/history that the one-time tools wrote
from the archived USCIS, State Department, DHS and Labor Department files, and
the legal limits kept in config.json.

The projected wait for a line is

    approved petitions waiting  x  people per petition
    --------------------------------------------------
              green cards the line gets per year

People per petition is the applicant plus the spouse and children who immigrate
with them. Green cards per year is either the legal limit or what the line
actually received in the latest fiscal year.

Who shares a line comes from the Visa Bulletin of the month USCIS counted the
petitions: a country whose cut-off date is earlier than everyone else's has
reached its 7% limit and waits in a line of its own; every other country waits
together in one worldwide line, which gets what those countries do not.
"""
import pandas as pd

from common import DATA

HIST = DATA / "history"

AREAS = [("Rest of the World", "Rest of the world"), ("China", "China"), ("India", "India"),
         ("Mexico", "Mexico"), ("Philippines", "Philippines")]
LISTED = ["China", "India", "Mexico", "Philippines"]      # the countries the Visa Bulletin lists separately
SHARED = ["F2A"]        # one worldwide line: 75% of F2A visas are exempt from the per-country limit

# key, kind, code, plain name, who it is for
CATS = [
    ("EB1", "employment", "EB-1", "Priority workers",
     "People of extraordinary ability, outstanding professors and researchers, and multinational executives"),
    ("EB2", "employment", "EB-2", "Advanced-degree professionals",
     "Workers whose job needs a master's degree or higher, or who have exceptional ability"),
    ("EB3", "employment", "EB-3", "Skilled workers and professionals",
     "Workers whose job needs a bachelor's degree or at least two years of training"),
    ("EW", "employment", "EB-3 other workers", "Other workers",
     "Workers in jobs that need less than two years of training"),
    ("EB4", "employment", "EB-4", "Special immigrants",
     "Religious workers, children a court has found abused or abandoned, certain U.S. government employees abroad, and others"),
    ("EB5", "employment", "EB-5", "Investors",
     "People who invest in a U.S. business that creates at least ten jobs"),
    ("F1", "family", "F1", "Unmarried adult children of U.S. citizens",
     "Unmarried sons and daughters, 21 or older, of U.S. citizens"),
    ("F2A", "family", "F2A", "Spouses and young children of green-card holders",
     "Spouses and unmarried children under 21 of permanent residents"),
    ("F2B", "family", "F2B", "Unmarried adult children of green-card holders",
     "Unmarried sons and daughters, 21 or older, of permanent residents"),
    ("F3", "family", "F3", "Married children of U.S. citizens",
     "Married sons and daughters of U.S. citizens"),
    ("F4", "family", "F4", "Brothers and sisters of U.S. citizens",
     "Brothers and sisters of adult U.S. citizens"),
]
KIND = {c[0]: c[1] for c in CATS}
TABLE_V = {"E1": "EB1", "E2": "EB2", "E3": "EB3", "EW": "EW", "E4": "EB4", "E5": "EB5",
           "F1": "F1", "F2A": "F2A", "F2B": "F2B", "F3": "F3", "F4": "F4"}
TABLE_V_AREA = {"China - mainland born": "China", "India": "India", "Mexico": "Mexico", "Philippines": "Philippines"}
DEPENDENT_CLASS = {"EB1": "EB-1", "EB2": "EB-2", "EB3": "EB-3 skilled workers and professionals",
                   "EW": "EB-3 other workers", "EB4": "EB-4", "EB5": "EB-5",
                   "F1": "F1", "F2A": "F2A", "F2B": "F2B", "F3": "F3", "F4": "F4"}
BULLETIN_CAT = {"F1": "F1", "F2A": "F2A", "F2B": "F2B", "F3": "F3", "F4": "F4", "EB1": "EB1", "EB2": "EB2",
                "EB3": "EB3", "EB3_OTHER_WORKERS": "EW", "EB4": "EB4", "EB5_UNRESERVED": "EB5"}
BULLETIN_AREA = {"ALL OTHER": "Rest of the World", "CHINA": "China", "INDIA": "India", "MEXICO": "Mexico",
                 "PHILIPPINES": "Philippines"}
STATE_LIST_AREA = {"China": "China-mainland born", "India": "India", "Mexico": "Mexico", "Philippines": "Philippines"}
INFLOW_YEARS = [2022, 2023]   # receipt years whose I-140 petitions are almost all decided


def month_year(iso):
    return pd.Timestamp(iso).strftime("%B %Y")


def round_words(n):
    """1,804,527 -> '1.8 million'; 856,662 -> '857,000'."""
    return f"{n / 1e6:.1f} million" if n >= 1e6 else f"{round(n, -3):,.0f}"


def limits(cfg):
    lim = cfg["visa_limits"]
    return {**lim["employment"], **lim["family"]}


# ---------------------------------------------------------------- the inputs

def awaiting():
    """Every USCIS snapshot of approved petitions awaiting a visa."""
    df = pd.read_csv(HIST / "uscis_petitions_awaiting_visa.csv")
    df["petitions"] = pd.to_numeric(df["petitions"], errors="coerce")
    return df


def latest_awaiting(df):
    """{category: {area: petitions}} and the date of each kind's newest snapshot."""
    out, dates = {}, {}
    for kind, g in df.groupby("kind"):
        date = g["as_of"].max()
        dates[kind] = date
        for r in g[g["as_of"] == date].itertuples():
            if r.category != "TOTAL" and r.country != "All countries":
                out.setdefault(r.category, {})[r.country] = int(r.petitions) if pd.notna(r.petitions) else 0
    for cat in KIND:
        missing = [a for a, _ in AREAS if a not in out.get(cat, {})]
        if missing:
            raise ValueError(f"awaiting-visa table lacks {missing} for {cat}")
    return out, dates


def people_per_petition():
    """Average people admitted per principal, by category, over the latest five fiscal years on record."""
    df = pd.read_csv(HIST / "green_card_dependents.csv")
    years = sorted(df["fiscal_year"].unique())[-5:]
    df = df[df["fiscal_year"].isin(years)].groupby("class")[["principals", "total"]].sum()
    out = {}
    for cat, name in DEPENDENT_CLASS.items():
        if name not in df.index or df.loc[name, "principals"] <= 0:
            raise ValueError(f"green_card_dependents.csv has no usable class {name!r}")
        out[cat] = round(float(df.loc[name, "total"] / df.loc[name, "principals"]), 2)
    return out, f"{years[0]}–{years[-1]}"


def visas_used():
    """State's Table V as fiscal_year x category x area: the four listed countries and everyone else.

    The worldwide figure is the sum of the country rows. It equals the printed
    Grand Total everywhere except two FY2024 cells (E1 and F4) where State's
    total line does not add up; the country rows agree with the printed
    category totals there, so they are used.
    """
    df = pd.read_csv(HIST / "visa_numbers_used.csv")
    df = df[(df["level"] == "country") & df["category"].isin(TABLE_V)].assign(category=lambda d: d["category"].map(TABLE_V))
    world = df.groupby(["fiscal_year", "category"])["visas"].sum()
    parts = {}
    for name, area in TABLE_V_AREA.items():
        g = df[df["chargeability"] == name]
        if set(g["fiscal_year"]) != set(df["fiscal_year"]):
            raise ValueError(f"Table V has no row named {name!r} in some fiscal year")
        parts[area] = g.groupby(["fiscal_year", "category"])["visas"].sum()
    wide = pd.DataFrame(parts).reindex(world.index).fillna(0)
    wide["Rest of the World"] = world - wide.sum(axis=1)
    if (wide["Rest of the World"] < 0).any():
        raise ValueError("Table V: listed countries exceed the worldwide total")
    return wide[[a for a, _ in AREAS]].astype(int)


def bulletin(month=None):
    """Final Action cut-offs in one Visa Bulletin (the newest if no month): {category: {area: (value, date)}}."""
    df = pd.read_csv(HIST / "visa_bulletin_dates.csv", dtype=str)
    df = df[(df["chart"] == "final_action") & df["category"].isin(BULLETIN_CAT) & df["chargeability"].isin(BULLETIN_AREA)]
    month = month or df["bulletin_month"].max()
    out = {}
    for r in df[df["bulletin_month"] == month].itertuples():
        date = pd.Timestamp(r.cutoff_date) if isinstance(r.cutoff_date, str) and r.cutoff_date else None
        if date is None and r.value not in ("C", "U"):
            raise ValueError(f"Visa Bulletin {month}: no date for {r.category} {r.chargeability} ({r.value!r})")
        out.setdefault(BULLETIN_CAT[r.category], {})[BULLETIN_AREA[r.chargeability]] = (r.value, date)
    for cat in KIND:
        if set(out.get(cat, {})) != {a for a, _ in AREAS}:
            raise ValueError(f"Visa Bulletin {month}: {cat} does not have all five areas")
    return month, out


def own_lines(cut):
    """Listed countries whose cut-off is earlier than the rest of the world's, by category."""
    def rank(cell):       # C = no wait at all, U = closed to everyone
        value, date = cell
        return pd.Timestamp.max if value == "C" else pd.Timestamp.min if value == "U" else date
    return {cat: [] if cat in SHARED else [a for a in LISTED if rank(row[a]) < rank(row["Rest of the World"])]
            for cat, row in cut.items()}


def years_behind(cut, month):
    """How far back each cut-off is from its bulletin month: {category: {area: {years, date} or None}}."""
    start = pd.Timestamp(month + "-01")
    out = {}
    for cat, row in cut.items():
        out[cat] = {}
        for area, (value, date) in row.items():
            out[cat][area] = (None if value == "U" else {"years": 0, "date": None} if value == "C" else
                              {"years": round(max((start - date).days, 0) / 365.25, 1), "date": date.strftime("%B %Y")})
    return out


def state_registered(own):
    """People on the State Department's visa waiting list in its newest report, arranged by line (family only)."""
    df = pd.read_csv(HIST / "nvc_waiting_list.csv")
    year = df["report_year"].max()
    df = df[(df["report_year"] == year) & (df["table"] == "category_by_country")]
    out = {}
    for cat, kind in KIND.items():
        if kind != "family":
            continue
        rows = df[df["category"] == cat].set_index("country")["applicants"].to_dict()
        if "Worldwide" not in rows:
            continue
        mine = {a: rows.get(STATE_LIST_AREA[a]) for a in own[cat]}
        rest = None if any(v is None for v in mine.values()) else int(rows["Worldwide"] - sum(mine.values()))
        out[cat] = {a: (int(mine[a]) if mine.get(a) is not None else None) if a in own[cat] else rest for a, _ in AREAS}
    return out, month_year(df["as_of"].max())


def undecided_family():
    """Family petitions for relatives in the capped categories that USCIS has received but not yet decided."""
    df = pd.read_csv(HIST / "uscis_i130_by_quarter.csv")
    r = df[df["relatives"] == "All other relatives"].sort_values("quarter_end").iloc[-1]
    return {"n": int(r["pending_at_end"]), "asOf": month_year(r["quarter_end"])}


def family_pending():
    """Family petitions (Form I-130) at USCIS each quarter: pending at the end, and received and approved in it."""
    df = pd.read_csv(HIST / "uscis_i130_by_quarter.csv")
    dates = sorted(df["quarter_end"].unique())
    groups = [("All other relatives", "Relatives in the limited categories"),
              ("Immediate relatives of citizens", "Spouses, young children and parents of citizens")]
    out = []
    for key, label in groups:
        g = df[df["relatives"] == key].set_index("quarter_end")
        if sorted(g.index) != dates:
            raise ValueError(f"uscis_i130_by_quarter.csv: {key!r} is missing a quarter")
        out.append({"name": label, "pending": [int(g.loc[d, "pending_at_end"]) for d in dates],
                    "received": [int(g.loc[d, "received"]) for d in dates],
                    "approved": [int(g.loc[d, "approved"]) for d in dates]})
    return {"dates": dates, "series": out}


def inflow(own):
    """New approved I-140 petitions a year, for the lines USCIS reports by country (EB-1 and EB-2)."""
    df = pd.read_csv(HIST / "uscis_i140_by_year.csv")
    df = df[(df["measure"] == "Approved") & df["fiscal_year"].isin(INFLOW_YEARS) & df["preference"].isin(["EB1", "EB2"])]
    out = {}
    for (pref, country), g in df.groupby(["preference", "country"]):
        if country in own.get(pref, []):
            out.setdefault(pref, {})[country] = int(round(g["petitions"].mean()))
    return out, f"{INFLOW_YEARS[0]}–{INFLOW_YEARS[-1]}"


# ---------------------------------------------------------------- the estimate

def joined_third_preference(cut, own):
    """Countries where skilled workers (EB-3) and other workers wait in one line.

    Other workers are part of the third preference. Where a capped country has
    the same cut-off date for both, its 7% of the whole third preference is
    being handed out in a single queue.
    """
    return [a for a in LISTED if a in own["EB3"] and a in own["EW"] and cut["EB3"][a] == cut["EW"][a]]


def shown_wait(people, cap, pace, behind):
    """The range of years to show for a line: (low, high, basis).

    Two estimates divide the people in line by the green cards the line gets
    in a year: its share under the law, and what it actually received in the
    latest year. They are the low and high ends. When the people now reaching
    the front have already waited longer than both, the count of approved
    petitions is evidently incomplete for that line (petitions still being
    processed are not in it), and the wait those people had is shown instead:
    basis "front". templates/waits.html applies the same rule in the browser.
    """
    estimates = [people / n for n in (cap, pace) if n]
    back = behind["years"] if behind else None
    if not estimates:
        return (back, back, "front") if back else (None, None, "none")
    low, high = min(estimates), max(estimates)
    if back and back > high:
        return back, back, "front"
    return low, high, "backlog" if people else "none"


def half_up(x):
    return int(x + 0.5)        # as Math.round does in the browser


def wait_text(low, high, short=False):
    """The range in words ('182 to 254 years'), or in a few characters for a table cell ('182–254')."""
    if high is None:
        return "—" if short else "No estimate"
    if high == 0:
        return "No line"
    if high < 0.75:
        return "< 1" if short else "Less than a year"
    if high - low < max(1.0, 0.1 * high):
        n = max(half_up(high), 1)
        return f"{n:,}" if short else "About a year" if n == 1 else f"About {n:,} years"
    low, high = max(half_up(low), 1), half_up(high)
    return f"{low:,}–{high:,}" if short else f"{low:,} to {high:,} years"


def outlook(cfg):
    """Everything the wait estimate needs, plus headline figures and a flat table for download."""
    snaps = awaiting()
    count, dates = latest_awaiting(snaps)
    per, per_years = people_per_petition()
    lim, share = limits(cfg), cfg["visa_limits"]["per_country_share"]
    if len(set(dates.values())) != 1:
        raise ValueError(f"the employment and family counts are for different months: {dates}")
    count_month = max(dates.values())[:7]
    _, cut_then = bulletin(count_month)
    own = own_lines(cut_then)
    joined = joined_third_preference(cut_then, own)
    now_month, cut_now = bulletin()
    behind = years_behind(cut_now, now_month)

    used = visas_used()
    pace_years = sorted(used.index.get_level_values(0).unique())[-int(cfg["visa_limits"].get("pace_years", 1)):]
    recent = used[used.index.get_level_values(0).isin(pace_years)].groupby(level=1).mean().round().astype(int)
    pace_label = f"fiscal {pace_years[0]}" if len(pace_years) == 1 else f"fiscal years {pace_years[0]}–{pace_years[-1]}"

    queue, people, cap, pace = {}, {}, {}, {}
    for cat in KIND:
        common = [a for a, _ in AREAS if a not in own[cat]]
        per_country = round(lim[cat] * share)
        together = {"queue": sum(count[cat][a] for a in common), "cap": lim[cat] - per_country * len(own[cat]),
                    "pace": int(sum(recent.loc[cat, a] for a in common))}
        queue[cat] = {a: count[cat][a] if a in own[cat] else together["queue"] for a, _ in AREAS}
        cap[cat] = {a: per_country if a in own[cat] else together["cap"] for a, _ in AREAS}
        pace[cat] = {a: int(recent.loc[cat, a]) if a in own[cat] else together["pace"] for a, _ in AREAS}
        people[cat] = {a: round(queue[cat][a] * per[cat]) for a, _ in AREAS}
    for a in joined:       # one third-preference line for this country
        both = {"queue": count["EB3"][a] + count["EW"][a],
                "people": round(count["EB3"][a] * per["EB3"] + count["EW"][a] * per["EW"]),
                "cap": round((lim["EB3"] + lim["EW"]) * share), "pace": int(recent.loc["EB3", a] + recent.loc["EW", a])}
        for cat in ("EB3", "EW"):
            queue[cat][a], people[cat][a], cap[cat][a], pace[cat][a] = both["queue"], both["people"], both["cap"], both["pace"]

    registered, registered_as_of = state_registered(own)
    flow, flow_years = inflow(own)
    payload = {
        "asOf": {k: month_year(v) for k, v in dates.items()}, "areas": AREAS,
        "cats": [{"key": k, "kind": kind, "code": code, "name": name, "who": who} for k, kind, code, name, who in CATS],
        "limit": lim, "share": share, "count": count, "petitions": queue, "people": people, "per": per, "cap": cap, "recent": pace,
        "recentLabel": pace_label, "own": own, "joined": joined, "shared": SHARED, "inflow": flow, "inflowYears": flow_years,
        "behind": behind, "behindMonth": month_year(now_month + "-01"), "countMonth": month_year(count_month + "-01"),
        "state": registered, "stateAsOf": registered_as_of, "undecided": undecided_family(),
    }

    rows, wait = [], {}
    for k, kind, code, name, _ in CATS:
        for area, label in AREAS:
            n, b = people[k][area], behind[k][area]
            low, high, basis = shown_wait(n, cap[k][area], pace[k][area], b)
            wait.setdefault(k, {})[area] = {"low": low, "high": high, "basis": basis, "text": wait_text(low, high),
                                            "short": wait_text(low, high, short=True)}
            rows.append({
                "counted": dates[kind], "kind": kind, "category": code, "category_name": name, "born_in": label,
                "line": ("one line for the country's whole third preference, capped at 7%" if area in joined and k in ("EB3", "EW")
                         else "its own, capped at 7%" if area in own[k] else "one worldwide line" if k in SHARED
                         else "shared with every country that is not capped"),
                "approved_petitions_this_country": count[k][area], "approved_petitions_in_line": queue[k][area],
                "people_per_petition": per[k], "people_in_line": n,
                "green_cards_per_year_legal_limit": cap[k][area],
                "years_at_legal_limit": round(n / cap[k][area], 1) if cap[k][area] else "",
                "green_cards_per_year_recent": pace[k][area],
                "years_at_recent_pace": round(n / pace[k][area], 1) if pace[k][area] else "",
                "cutoff_in_latest_bulletin": "none" if b and not b["date"] else b["date"] if b else "closed",
                "years_waited_by_people_now_at_the_front": b["years"] if b else "",
                "state_department_registered": (registered.get(k) or {}).get(area) or "",
                "wait_shown_low": round(low, 1) if low is not None else "",
                "wait_shown_high": round(high, 1) if high is not None else "",
                "wait_shown": wait_text(low, high),
                "wait_shown_basis": {"backlog": "people in line divided by green cards a year", "none": "no one in line",
                                     "front": "wait of the people now at the front; the count of approved petitions is incomplete"}[basis],
            })
    table = pd.DataFrame(rows)
    payload["wait"] = wait

    total_petitions = sum(sum(count[k].values()) for k in KIND)
    printed = sum(int(snaps[(snaps["kind"] == kind) & (snaps["as_of"] == dates[kind]) & (snaps["country"] == "All countries")
                           & (snaps["category"] == "TOTAL")]["petitions"].iloc[0]) for kind in dates)
    if abs(total_petitions - printed) > 0.001 * printed:
        raise ValueError(f"the five areas add to {total_petitions:,} petitions but USCIS prints {printed:,}")
    total_people = sum(sum(count[k].values()) * per[k] for k in KIND)

    def longest(kind):
        g = table[(table["kind"] == kind) & (table["wait_shown_high"] != "")]
        r = g.sort_values("wait_shown_high", ascending=False).iloc[0]
        where = "any country that is not capped" if r["born_in"] == "Rest of the world" else "born in " + r["born_in"]
        return r["wait_shown"], f"{r['category_name']} ({r['category']}), {where}"

    eb_long, eb_what = longest("employment")
    fam_long, fam_what = longest("family")
    stats = {
        "as_of": month_year(max(dates.values())), "waiting_petitions": f"{printed:,}",
        "waiting_people": round_words(total_people),
        "eb_longest": eb_long, "eb_longest_what": eb_what, "fam_longest": fam_long, "fam_longest_what": fam_what,
        "no_line": sum(1 for k in wait for a in wait[k] if wait[k][a]["high"] == 0), "lines": int(len(table)),
        "family_limit": f"{cfg['visa_limits']['family_total']:,}",
        "employment_limit": f"{cfg['visa_limits']['employment_total']:,}",
        "recent_label": pace_label, "per_years": per_years, "bulletin": payload["behindMonth"],
        "undecided": f"{payload['undecided']['n']:,}", "undecided_as_of": payload["undecided"]["asOf"],
    }
    return payload, stats, table


def waiting_list(cfg):
    """The State Department's count of people registered for an immigrant visa abroad, each November 1."""
    df = pd.read_csv(HIST / "nvc_waiting_list.csv")
    df = df[df["table"] == "category_total"]
    wide = df.pivot_table(index="report_year", columns="category", values="applicants", aggfunc="first")
    years = list(range(int(wide.index.min()), int(wide.index.max()) + 1))
    names = {c[0]: f"{c[2]}: {c[3]}" for c in CATS}
    lim = limits(cfg)

    def series(keys):
        return [{"name": names[TABLE_V[k]], "limit": lim[TABLE_V[k]],
                 "values": [int(wide.loc[y, k]) if y in wide.index and pd.notna(wide.loc[y, k]) else None for y in years]}
                for k in keys if k in wide.columns]
    return {"years": years, "family": series(["F1", "F2A", "F2B", "F3", "F4"]),
            "employment": series(["E1", "E2", "E3", "EW", "E4", "E5"]), "missing": [y for y in years if y not in wide.index]}


# ---------------------------------------------------------------- Through work page

LONG_EB = [("EB-1 priority workers", "EB-1 priority workers"), ("EB-2 advanced-degree professionals", "EB-2 advanced degrees"),
           ("EB-3 skilled and other workers", "EB-3 skilled and other workers"), ("EB-4 special immigrants", "EB-4 special immigrants"),
           ("EB-5 investors", "EB-5 investors"), ("Employment-based, pre-1992 preferences", "Categories of the law before 1992")]
LONG_SHARE = [("Employment-based preferences", "Work"), ("Immediate relatives of citizens", "Close relatives of citizens"),
              ("Family-sponsored preferences", "Other relatives"), ("Refugees and asylees", "Refugees and asylees"),
              ("Diversity lottery", "Diversity lottery"), ("Other", "Other, including the 1986 legalization")]
EVENTS = [(1992, "1990 law takes effect: limit rises to 140,000"), (2005, "Visas unused in earlier years added"),
          (2022, "Family visas unused in the pandemic added")]
PROC = [("I-140", "Immigrant Petition (non Premium filed)", "Employer's petition (I-140), regular"),
        ("I-140", "Immigrant Petition (Premium filed)", "Employer's petition (I-140), premium"),
        ("I-485", "Employment-based adjustment applications", "Green card application (I-485), through work")]
EB_LONG_NAME = {"EB1": "EB-1 priority workers", "EB2": "EB-2 advanced-degree professionals",
                "EB3": "EB-3 skilled and other workers", "EB4": "EB-4 special immigrants", "EB5": "EB-5 investors"}


def long_classes():
    df = pd.read_csv(HIST / "green_cards_by_class_long.csv")
    return df.pivot_table(index="fiscal_year", columns="class", values="total", aggfunc="first").sort_index()


def processing():
    df = pd.read_csv(HIST / "uscis_processing_times.csv")
    years = list(range(int(df["fiscal_year"].min()), int(df["fiscal_year"].max()) + 1))
    series = []
    for form, cls, name in PROC:
        g = df[(df["form"] == form) & (df["classification"].str.strip() == cls)].set_index("fiscal_year")["median_months"]
        if g.empty:
            raise ValueError(f"no processing times for {form} / {cls}")
        series.append({"name": name, "values": [float(g[y]) if y in g.index and pd.notna(g[y]) else None for y in years]})
    return years, series


def latest_time(form, classification):
    """The newest published median for one USCIS form: (months, fiscal year)."""
    df = pd.read_csv(HIST / "uscis_processing_times.csv")
    g = df[(df["form"] == form) & (df["classification"].str.strip() == classification)].dropna(subset=["median_months"])
    if g.empty:
        raise ValueError(f"no processing times for {form} / {classification}")
    r = g.sort_values("fiscal_year").iloc[-1]
    return float(r["median_months"]), int(r["fiscal_year"])


PATH = {"EB1": ["i140", "wait", "i485"], "EB2": ["perm", "i140", "wait", "i485"], "EB3": ["perm", "i140", "wait", "i485"],
        "EW": ["perm", "i140", "wait", "i485"], "EB4": ["i360", "wait", "i485"], "EB5": ["i526", "wait", "i485"]}


def path_steps(perm_months, perm_year):
    """The steps of a case and the latest median time for each, in plain words."""
    i140, y140 = latest_time("I-140", "Immigrant Petition (non Premium filed)")
    premium, _ = latest_time("I-140", "Immigrant Petition (Premium filed)")
    i360, y360 = latest_time("I-360", "Immigrant Petition (All Classifications)")
    i526e, y526 = latest_time("I-526E", "For use by an investor who wishes to immigrate to the United States")
    i526, _ = latest_time("I-526", "For use by an investor who wishes to immigrate to the United States")
    i485, y485 = latest_time("I-485", "Employment-based adjustment applications")
    return {
        "perm": {"kind": "perm", "name": "The employer tests the job market", "months": perm_months,
                 "what": "The Labor Department certifies that no qualified U.S. worker was available for the job. "
                         "This is called labor certification, or PERM.",
                 "note": f"fiscal {perm_year} median for approved cases, from filing to decision"},
        "i140": {"kind": "petition", "name": "The employer files a petition", "months": i140,
                 "what": "USCIS decides whether the worker qualifies for the category (Form I-140). The worker's place "
                         "in line is the date the first form in the case was filed.",
                 "note": f"fiscal {y140} median; about {premium * 30:.0f} days with premium processing, for an extra fee"},
        "i360": {"kind": "petition", "name": "A petition is filed", "months": i360,
                 "what": "The worker, or a sponsor such as a religious organization, asks USCIS to confirm that the "
                         "worker qualifies (Form I-360). The filing date is the place in line.",
                 "note": f"fiscal {y360} median for every kind of I-360"},
        "i526": {"kind": "petition", "name": "The investor files a petition", "months": i526e,
                 "what": "USCIS checks the investment and the plan to create at least ten jobs (Form I-526E, for "
                         "projects run by a regional center). The filing date is the place in line.",
                 "note": f"fiscal {y526} median; {i526:.0f} months for the older Form I-526"},
        "i485": {"kind": "apply", "name": "Apply for the green card", "months": i485,
                 "what": "The applicant files Form I-485 inside the United States, or is interviewed at a consulate "
                         "abroad. A spouse and children apply at the same time.",
                 "note": f"fiscal {y485} median for applications through work"},
    }


def perm():
    """Labor certification by fiscal year: cases decided, and median months from filing to decision."""
    df = pd.read_csv(HIST / "perm_by_year.csv").set_index("fiscal_year").sort_index()
    months = (pd.to_numeric(df["median_days_certified"], errors="coerce") / 30.44).round(1).dropna()
    if months.empty:
        raise ValueError("perm_by_year.csv has no processing times; rerun tools/extract_perm.py with the large workbooks")
    return df, months


def employment_payload(cfg, outlook_payload):
    lim = limits(cfg)
    total_limit = cfg["visa_limits"]["employment_total"]
    wide = long_classes()
    years = [int(y) for y in wide.index]
    allc = wide["All green cards"]
    fy = {
        "years": years, "limit": total_limit,
        "number": [{"name": label, "values": [int(v) if pd.notna(v) else 0 for v in wide[col]]} for col, label in LONG_EB],
        "share": [{"name": label, "values": [round(float(v), 2) for v in wide[col] / allc * 100]} for col, label in LONG_SHARE],
        "events": [{"year": y, "label": label} for y, label in EVENTS if y in years],
    }
    latest = years[-1]
    eb_total = int(wide.loc[latest, "Employment-based preferences"])
    cats = []
    for k, kind, code, name, who in CATS:
        if kind != "employment" or k == "EW":
            continue
        limit = lim[k] + (lim["EW"] if k == "EB3" else 0)
        cats.append({"key": k, "code": code, "name": "Skilled and other workers" if k == "EB3" else name,
                     "who": (who + ", plus a small number of less-skilled workers." if k == "EB3" else who + "."),
                     "share": f"{limit / total_limit * 100:.1f}% of the limit: {limit:,} a year",
                     "latest": int(wide.loc[latest, EB_LONG_NAME[k]])})

    uscis_years, pseries = processing()
    perm_df, perm_months = perm()
    start = min(uscis_years[0], int(perm_months.index.min()))
    pyears = list(range(start, max(uscis_years[-1], int(perm_months.index.max())) + 1))
    for s in pseries:      # pad to the common axis
        s["values"] = [None] * (uscis_years[0] - start) + s["values"] + [None] * (pyears[-1] - uscis_years[-1])
    pseries.insert(0, {"name": "Labor certification (PERM)",
                       "values": [float(perm_months[y]) if y in perm_months.index else None for y in pyears]})
    proc = {"years": pyears, "series": pseries,
            "note": "National medians by fiscal year: half of cases finished sooner. USCIS did not publish fiscal 2020 "
                    "in these tables. Premium processing is a faster service an employer can buy for the petition. "
                    "Labor certification is the time from filing to decision for approved cases, computed from the "
                    "Labor Department's case files; it leaves out the months an employer spends recruiting and "
                    "getting a wage determination before filing."}

    used_wide = visas_used()
    uyears = sorted(int(y) for y in used_wide.index.get_level_values(0).unique())
    ucats = [("ALL", "All work categories")] + [(k, f"{code}: {name}") for k, kind, code, name, _ in CATS if kind == "employment"]
    uvalues = {}
    for k, _ in ucats[1:]:
        uvalues[k] = {label: [int(used_wide.loc[(y, k), area]) if (y, k) in used_wide.index else 0 for y in uyears]
                      for area, label in AREAS}
    uvalues["ALL"] = {label: [sum(uvalues[k][label][i] for k, _ in ucats[1:]) for i in range(len(uyears))] for _, label in AREAS}
    order = ["India", "China", "Philippines", "Mexico", "Rest of the world"]
    used = {"years": uyears, "areas": order, "cats": ucats, "values": uvalues,
            "limit": {**{k: lim[k] for k, _ in ucats[1:]}, "ALL": total_limit}}

    snaps = awaiting()
    eb = snaps[snaps["kind"] == "employment"]
    dates = sorted(eb["as_of"].unique())
    bcats = [("TOTAL", "All work categories")] + [(k, code) for k, kind, code, _, _ in CATS if kind == "employment"]
    bvalues = {}
    for k, _ in bcats:
        g = eb[eb["category"] == k]
        listed = g[g["country"].isin(LISTED)].pivot_table(index="as_of", columns="country", values="petitions", aggfunc="first")
        total = g[g["country"] == "All countries"].set_index("as_of")["petitions"]
        bvalues[k] = {c: [int(listed.loc[d, c]) if d in listed.index and c in listed.columns and pd.notna(listed.loc[d, c]) else None
                          for d in dates] for c in LISTED}
        # everyone not born in the four listed countries, so the lines add up to the total in every report
        bvalues[k]["Rest of the world"] = [
            int(total[d] - sum(v for v in (bvalues[k][c][i] for c in LISTED) if v is not None))
            if d in total.index and pd.notna(total[d]) else None for i, d in enumerate(dates)]
    backlog = {"dates": dates, "areas": order, "cats": bcats, "values": bvalues}

    i140 = pd.read_csv(HIST / "uscis_i140_by_year.csv")
    iyears = sorted(int(y) for y in i140["fiscal_year"].unique())
    countries = list(dict.fromkeys(i140["country"]))
    prefs = [("EB1", "EB-1"), ("EB2", "EB-2"), ("EB3", "EB-3 (with other workers)")]

    def by(measure):
        g = i140[i140["measure"] == measure].set_index(["country", "preference", "fiscal_year"])["petitions"]
        return {c: {p: [int(g.get((c, p, y), 0)) for y in iyears] for p, _ in prefs} for c in countries}

    petitions = {"years": iyears, "partial": iyears[-1], "countries": countries, "prefs": prefs,
                 "received": by("Received"), "approved": by("Approved")}

    inv = pd.read_csv(HIST / "uscis_eb_adjustment_inventory.csv", dtype={"priority_year": str})
    inv = inv[inv["as_of"] == inv["as_of"].max()]
    ylabels = ["Earlier"] + sorted(y for y in inv["priority_year"].unique() if y != "Earlier")
    data = {}
    for (area, cat), g in inv.groupby(["country", "category"]):
        s = g.groupby(["visa_status", "priority_year"])["applications"].sum()
        data.setdefault(area, {})[cat] = {"a": [int(s.get(("Available", y), 0)) for y in ylabels],
                                          "w": [int(s.get(("Awaiting Availability", y), 0)) for y in ylabels]}
    as_of = pd.Timestamp(inv["as_of"].iloc[0])
    inv_areas = [a for a in dict.fromkeys(["India", "China", "Philippines", "Mexico", "Rest of the World"] + sorted(data)) if a in data]
    inventory = {"asOf": f"{as_of:%B} {as_of.day}, {as_of.year}", "years": ylabels, "areas": inv_areas,
                 "cats": [(k, code) for k, kind, code, _, _ in CATS if kind == "employment"], "data": data,
                 "total": int(inv["applications"].sum())}

    dep = pd.read_csv(HIST / "green_card_dependents.csv")
    dyears = sorted(dep["fiscal_year"].unique())[-5:]
    d = dep[dep["fiscal_year"].isin(dyears) & dep["class"].isin(["EB-1", "EB-2", "EB-3", "EB-4", "EB-5"])][["principals", "total"]].sum()

    def last(values, axis):
        j = max(i for i, v in enumerate(values) if v is not None)
        return values[j], axis[j]

    perm_m, perm_y = last(pseries[0]["values"], pyears)
    i140_m, i140_y = last(pseries[1]["values"], pyears)
    prem_m, _ = last(pseries[2]["values"], pyears)
    i485_m, i485_y = last(pseries[3]["values"], pyears)
    waiting = int(eb[(eb["as_of"] == dates[-1]) & (eb["country"] == "All countries") & (eb["category"] == "TOTAL")]["petitions"].iloc[0])
    per, count = outlook_payload["per"], outlook_payload["count"]
    people = sum(sum(count[k].values()) * per[k] for k, kind, *_ in CATS if kind == "employment")
    peak = wide["Employment-based preferences"].idxmax()
    stats = {
        "fy": latest, "first_fy": years[0], "eb": f"{eb_total:,}", "eb_share": f"{eb_total / allc[latest] * 100:.0f}",
        "principal_share": f"{d['principals'] / d['total'] * 100:.0f}", "dep_years": f"{dyears[0]}–{dyears[-1]}",
        "waiting": f"{waiting:,}", "waiting_people": round_words(people), "as_of": month_year(dates[-1]),
        "limit": f"{total_limit:,}", "inv_as_of": inventory["asOf"],
        "peak_fy": int(peak), "peak": f"{int(wide.loc[peak, 'Employment-based preferences']):,}",
        "perm_time": f"About {perm_m:.0f} months", "perm_note": f"fiscal {perm_y} median for approved cases",
        "i140_time": f"About {i140_m:.0f} months" if i140_m >= 1.5 else "About a month",
        "i140_note": f"fiscal {i140_y} median; about {prem_m * 30:.0f} days with premium processing, for an extra fee",
        "i485_time": f"About {i485_m:.0f} months", "i485_note": f"fiscal {i485_y} median for applications through work",
        "perm_first": int(perm_df.index.min()), "perm_last": int(perm_df.index.max()),
    }
    # where the department's own yearly summary differs from its case file, say so on the page
    labor_notes = {2025: "For fiscal 2025 the department's summary counts 148,227 decisions, 1,171 more than its case file holds."}
    labor = {"years": [int(y) for y in perm_df.index],
             "note": " ".join(text for y, text in labor_notes.items() if y in perm_df.index),
             "series": [{"name": n, "values": [int(v) for v in perm_df[c]]}
                        for c, n in (("certified", "Approved"), ("denied", "Denied"), ("withdrawn", "Withdrawn"))]}
    payload = {"fy": fy, "cats": cats, "proc": proc, "used": used, "backlog": backlog, "i140": petitions,
               "inv": inventory, "labor": labor, "steps": path_steps(perm_m, perm_y), "path": PATH,
               "outlook": outlook_payload}
    return payload, stats


# ---------------------------------------------------------------- Start here page

GUIDE_GROUPS = [
    ("Immediate relatives of citizens", "Close relatives of U.S. citizens", "spouses, young children and parents; no yearly limit"),
    ("Family-sponsored preferences", "Other relatives", "adult children, siblings, and families of green-card holders"),
    ("Employment-based preferences", "Work", "workers, investors and their families"),
    ("Refugees and asylees", "Refugees and asylees", "people given protection, after a year in the country"),
    ("Diversity lottery", "Diversity lottery", "for countries that send few immigrants"),
    ("Other", "Other", "crime victims, parolees, people covered by special laws"),
]


def guide_payload(cfg, outlook_stats):
    wide = long_classes()
    fy = int(wide.index.max())
    total = int(wide.loc[fy, "All green cards"])
    groups = [{"name": label, "note": note, "n": int(wide.loc[fy, key]), "share": float(wide.loc[fy, key] / total * 100)}
              for key, label, note in GUIDE_GROUPS]
    if abs(sum(g["n"] for g in groups) - total) > 100:
        raise ValueError("the six groups on the Start here page do not add up to all green cards")
    legal = pd.read_csv(DATA / "legal_classes.csv")
    g = legal[legal["fiscal_year"] == legal["fiscal_year"].max()]
    dep = pd.read_csv(HIST / "green_card_dependents.csv")
    dyears = sorted(dep["fiscal_year"].unique())[-5:]
    d = dep[dep["fiscal_year"].isin(dyears) & dep["class"].isin(["EB-1", "EB-2", "EB-3", "EB-4", "EB-5"])][["principals", "total"]].sum()
    stats = dict(outlook_stats, fy=fy, total=f"{total:,}",
                 adjust_share=f"{g['adjustments'].sum() / g['total'].sum() * 100:.0f}",
                 adjust_fy=int(legal["fiscal_year"].max()),
                 eb_principal_share=f"{d['principals'] / d['total'] * 100:.0f}")
    return {"groups": groups}, stats
