"""
The Census Bureau's ACS 5-year summary file: which tables, rows and
geographies the map uses, and how the measures are computed from them.

The summary file is a set of public pipe-delimited files, one per table,
with a row for every geography in the country (no API key needed). Each
table's columns are named <table>_E<line> (estimate) and <table>_M<line>
(margin of error); the line numbers are documented in the "table shells"
file, and transform.py checks the labels there against ROWS below before
trusting them, so a re-numbered table stops the run instead of mislabelling
a measure.
"""

DATA_URL = "{base}/data/5YRData/acsdt5y{vintage}-{table}.dat"
SHELLS_URL = "{base}/documentation/ACS{vintage}5YR_Table_Shells.txt"

# GEO_ID prefixes: summary level, then a delineation code, then "US".
LEVELS = {
    "us": "0100000US",
    "state": "0400000US",
    "metro": "310M700US",      # metropolitan and micropolitan statistical areas
    "puma": "795P200US",       # 2020 public use microdata areas
}

# Sentinel codes the Census uses in place of an estimate.
NOT_AVAILABLE = {-222222222, -333333333, -555555555, -666666666, -888888888, -999999999}

# B05013 lists these eighteen bands for males (lines 3-20) and again for females (lines 22-39).
FIVE_YEAR_AGES = ["Under 5 years", "5 to 9 years", "10 to 14 years", "15 to 19 years", "20 to 24 years",
                  "25 to 29 years", "30 to 34 years", "35 to 39 years", "40 to 44 years", "45 to 49 years",
                  "50 to 54 years", "55 to 59 years", "60 to 64 years", "65 to 69 years", "70 to 74 years",
                  "75 to 79 years", "80 to 84 years", "85 years and over"]

# Table -> {line: label the shells file must show}. Every line listed is read.
ROWS = {
    "B05002": {1: "Total:", 13: "Foreign-born:", 14: "Naturalized U.S. citizen", 21: "Not a U.S. citizen",
               15: "Europe", 16: "Asia", 17: "Africa", 18: "Oceania", 19: "Latin America", 20: "Northern America",
               22: "Europe", 23: "Asia", 24: "Africa", 25: "Oceania", 26: "Latin America", 27: "Northern America"},
    "B05005": {4: "Foreign-born:", 9: "Foreign-born:", 14: "Foreign-born:", 19: "Foreign-born:"},
    "B16005": {24: "Foreign born:",
               28: 'Speak English "well"', 29: 'Speak English "not well"', 30: 'Speak English "not at all"',
               33: 'Speak English "well"', 34: 'Speak English "not well"', 35: 'Speak English "not at all"',
               38: 'Speak English "well"', 39: 'Speak English "not well"', 40: 'Speak English "not at all"',
               43: 'Speak English "well"', 44: 'Speak English "not well"', 45: 'Speak English "not at all"'},
    "B06009": {25: "Foreign born:", 26: "Less than high school graduate",
               27: "High school graduate (includes equivalency)", 28: "Some college or associate's degree",
               29: "Bachelor's degree", 30: "Graduate or professional degree"},
    "B06012": {17: "Foreign born:", 18: "Below 100 percent of the poverty level"},
    "B06011": {1: "Total:", 5: "Foreign born"},
    "B06001": {49: "Foreign born:", 50: "Under 5 years", 51: "5 to 17 years"},
    "B05013": {1: "Total:", 2: "Male:", 21: "Female:",
               **{3 + i: label for i, label in enumerate(FIVE_YEAR_AGES)},
               **{22 + i: label for i, label in enumerate(FIVE_YEAR_AGES)}},
    "B06002": {5: "Foreign born"},
}
TABLES = list(ROWS)

# Age bands of the foreign-born, as B05013 lines (male, then female). Its bands
# break at 15 and 20, not 18, so "under 18" is B06001 lines 50 and 51, and
# "18 to 29" is everyone under 30 here less those under 18 there. The two
# tables count the same people, which makes the difference exact;
# age_tables_disagree() is how transform.py makes sure before using it.
AGE_LINES = {
    "under_15": (3, 4, 5, 22, 23, 24),
    "under_20": (3, 4, 5, 6, 22, 23, 24, 25),
    "under_30": (3, 4, 5, 6, 7, 8, 22, 23, 24, 25, 26, 27),
    "30_to_39": (9, 10, 28, 29),
    "40_to_49": (11, 12, 30, 31),
    "50_to_59": (13, 14, 32, 33),
    "60_plus": (15, 16, 17, 18, 19, 20, 34, 35, 36, 37, 38, 39),
}

# The measures shown on the map, in menu order. `unit` is "%", "$", "years" or "".
MEASURES = [
    ("pct_foreign_born", "Immigrant share of population", "%",
     "Foreign-born residents as a percent of all residents"),
    ("foreign_born", "Immigrant population", "",
     "Number of foreign-born residents"),
    ("pct_naturalized", "Naturalized citizens", "%",
     "Share of immigrants who are naturalized U.S. citizens"),
    ("pct_recent", "Arrived 2010 or later", "%",
     "Share of immigrants who entered the country in 2010 or later"),
    ("pct_latin_america", "Born in Latin America", "%",
     "Share of immigrants born in Mexico, Central America, South America or the Caribbean"),
    ("pct_asia", "Born in Asia", "%", "Share of immigrants born in Asia"),
    ("pct_europe", "Born in Europe", "%", "Share of immigrants born in Europe"),
    ("pct_africa", "Born in Africa", "%", "Share of immigrants born in Africa"),
    ("pct_limited_english", "Limited English", "%",
     "Share of immigrants age 5+ who speak English less than \"very well\""),
    ("pct_less_hs", "Less than high school", "%",
     "Share of immigrants age 25+ without a high school diploma"),
    ("pct_hs_only", "High school diploma only", "%",
     "Share of immigrants age 25+ whose highest schooling is a high school diploma or its equivalent"),
    ("pct_some_college", "Some college or associate's degree", "%",
     "Share of immigrants age 25+ with some college or an associate's degree, but no bachelor's degree"),
    ("pct_bachelors", "Bachelor's degree or higher", "%",
     "Share of immigrants age 25+ with a bachelor's degree or higher"),
    ("pct_graduate", "Graduate or professional degree", "%",
     "Share of immigrants age 25+ with a master's, professional or doctoral degree"),
    ("pct_poverty", "In poverty", "%",
     "Share of immigrants living below the poverty line"),
    ("median_income", "Median income of immigrants", "$",
     "Median income in the past 12 months, people age 15+ with income"),
    ("pct_under_18", "Under 18", "%",
     "Share of immigrants who are under age 18"),
    ("pct_18_to_29", "Age 18 to 29", "%",
     "Share of immigrants who are age 18 to 29"),
    ("pct_30_to_39", "Age 30 to 39", "%",
     "Share of immigrants who are age 30 to 39"),
    ("pct_40_to_49", "Age 40 to 49", "%",
     "Share of immigrants who are age 40 to 49"),
    ("pct_50_to_59", "Age 50 to 59", "%",
     "Share of immigrants who are age 50 to 59"),
    ("pct_60_plus", "Age 60 and over", "%",
     "Share of immigrants who are age 60 or over"),
    ("median_age", "Median age of immigrants", "years",
     "Median age of immigrants in years: half are older, half are younger"),
]
MEASURE_KEYS = [m[0] for m in MEASURES]
VALUE_COLUMNS = ["population", "foreign_born"] + [k for k in MEASURE_KEYS if k != "foreign_born"]
COLUMNS = ["level", "code", "state"] + VALUE_COLUMNS + ["vintage"]

STATE_NAMES = {
    "01": "Alabama", "02": "Alaska", "04": "Arizona", "05": "Arkansas", "06": "California",
    "08": "Colorado", "09": "Connecticut", "10": "Delaware", "11": "District of Columbia",
    "12": "Florida", "13": "Georgia", "15": "Hawaii", "16": "Idaho", "17": "Illinois",
    "18": "Indiana", "19": "Iowa", "20": "Kansas", "21": "Kentucky", "22": "Louisiana",
    "23": "Maine", "24": "Maryland", "25": "Massachusetts", "26": "Michigan", "27": "Minnesota",
    "28": "Mississippi", "29": "Missouri", "30": "Montana", "31": "Nebraska", "32": "Nevada",
    "33": "New Hampshire", "34": "New Jersey", "35": "New Mexico", "36": "New York",
    "37": "North Carolina", "38": "North Dakota", "39": "Ohio", "40": "Oklahoma", "41": "Oregon",
    "42": "Pennsylvania", "44": "Rhode Island", "45": "South Carolina", "46": "South Dakota",
    "47": "Tennessee", "48": "Texas", "49": "Utah", "50": "Vermont", "51": "Virginia",
    "53": "Washington", "54": "West Virginia", "55": "Wisconsin", "56": "Wyoming", "72": "Puerto Rico",
}


def level_of(geo_id):
    for level, prefix in LEVELS.items():
        if geo_id.startswith(prefix):
            return level
    return None


def estimate(value):
    """A summary-file cell as a number, or None where the Census prints a sentinel."""
    if value in (None, ""):
        return None
    v = float(value)
    return None if v in NOT_AVAILABLE or v < 0 else v


def share(num, den):
    return None if not den or num is None else round(num / den * 100, 2)


def age_counts(t):
    """Foreign-born residents in each AGE_LINES band, plus under 18 and 18 to 29."""
    age, young = t["B05013"], t["B06001"]
    n = {name: sum(age[i] or 0 for i in lines) for name, lines in AGE_LINES.items()}
    n["under_18"] = (young[50] or 0) + (young[51] or 0)
    n["18_to_29"] = n["under_30"] - n["under_18"]
    return n


def age_tables_disagree(t):
    """
    Why the age bands of one geography cannot be trusted, or None if they can.
    "18 to 29" subtracts a B06001 count from a B05013 count, which is exact
    only while both tables count the same foreign-born population, and the
    children B06001 counts must fit between B05013's under-15s and under-20s.
    """
    total, other = t["B05013"][1], t["B06001"][49]
    if total != other:
        return f"B05013 counts {total} foreign-born residents, B06001 counts {other}"
    if total is None:
        return None
    n = age_counts(t)
    if not n["under_15"] <= n["under_18"] <= n["under_20"]:
        return (f"B06001 has {n['under_18']} under 18, B05013 has {n['under_15']} under 15 "
                f"and {n['under_20']} under 20")
    return None


def compute(t):
    """
    Measures for one geography. `t[table][line]` is the estimate (or None).
    Returns population, foreign-born count and every MEASURE_KEYS value.
    """
    b = t["B05002"]
    fb = b[13]
    regions = {name: (b[i] or 0) + (b[j] or 0) for name, i, j in
               (("europe", 15, 22), ("asia", 16, 23), ("africa", 17, 24),
                ("latin_america", 19, 26))}
    entered = t["B05005"]
    entered_total = sum(v or 0 for v in (entered[4], entered[9], entered[14], entered[19]))
    lang = t["B16005"]
    limited = sum(lang[i] or 0 for i in (28, 29, 30, 33, 34, 35, 38, 39, 40, 43, 44, 45))
    edu, pov, inc = t["B06009"], t["B06012"], t["B06011"]
    ages, all_ages = age_counts(t), t["B05013"][1]
    return {
        "population": b[1],
        "foreign_born": fb,
        "pct_foreign_born": share(fb, b[1]),
        "pct_naturalized": share(b[14], fb),
        "pct_recent": share(entered[4], entered_total),
        "pct_latin_america": share(regions["latin_america"], fb),
        "pct_asia": share(regions["asia"], fb),
        "pct_europe": share(regions["europe"], fb),
        "pct_africa": share(regions["africa"], fb),
        "pct_limited_english": share(limited, lang[24]),
        "pct_less_hs": share(edu[26], edu[25]),
        "pct_hs_only": share(edu[27], edu[25]),
        "pct_some_college": share(edu[28], edu[25]),
        "pct_bachelors": share((edu[29] or 0) + (edu[30] or 0), edu[25]),
        "pct_graduate": share(edu[30], edu[25]),
        "pct_poverty": share(pov[18], pov[17]),
        "median_income": inc[5],
        "pct_under_18": share(ages["under_18"], all_ages),
        "pct_18_to_29": share(ages["18_to_29"], all_ages),
        "pct_30_to_39": share(ages["30_to_39"], all_ages),
        "pct_40_to_49": share(ages["40_to_49"], all_ages),
        "pct_50_to_59": share(ages["50_to_59"], all_ages),
        "pct_60_plus": share(ages["60_plus"], all_ages),
        "median_age": t["B06002"][5],
    }
