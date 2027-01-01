# Aggregates from IPUMS microdata

Produced by `tools/extract_microdata.py` on 2026-12-15. The microdata
stays in OneDrive and is never committed; only these aggregates are, as the IPUMS
terms of use allow for published statistics.

- `acs_groups.csv`: characteristics of immigrants by country of birth (groups with at
  least 25,000 residents nationally; state rows need 5,000 residents and
  100 records), with "All immigrants" and "U.S.-born" for comparison. Source:
  IPUMS USA, American Community Survey 2020–2024 five-year sample, person weights.
- `acs_group_areas.csv`: population of every profiled group by state, and of the
  25 largest groups by metro area and PUMA (counts under 200 omitted).
- `cps_annual.csv`: the foreign-born population by year, citizenship, recency of
  arrival and region of birth. Source: IPUMS CPS, March supplement (ASEC) 1994–2025.
- `cps_prime_age.csv`: employment of people aged 25 to 54, one row per year,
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
United States in the survey year or the 5 calendar years before it. The CPS
records year of arrival in bands, mostly of two years. In odd survey years the bands
meet that cut-off exactly. In even survey years one band straddles it (for 2024, the
2018–2019 band) and half of it is counted, which assumes arrivals were spread evenly
over the two years; even-year figures are to that extent estimates.

**Birthplace in 1994 and 1995.** The 1994 file records no birthplace in Africa or
Oceania, so `born_africa` and `born_oceania` are zero that year and
3.1 million immigrants (14%) are in `born_other_or_not_specified`; that
column is still 1.6 million in 1995. Region figures for those two years are not
comparable with later ones.

**A break in 2001.** The 2001 file has a much larger sample than the 2000 file, and
total population steps up 2.0% in that one year, about twice the usual, which
points to new population controls. The foreign-born count rises 12%. Read
2000 to 2001 as a break in the series, not as growth.

**Prime-age employment.** `cps_prime_age.csv` covers the civilian population aged
25 to 54. Members of the armed forces are left out of every column, as in the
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
survey records behind the row; every row has at least 100.

Citations:
Steven Ruggles, Sarah Flood, Matthew Sobek, et al. IPUMS USA: Version 15.0 [dataset].
Minneapolis, MN: IPUMS, 2024. https://doi.org/10.18128/D010.V15.0
Sarah Flood, Miriam King, Renae Rodgers, et al. IPUMS CPS: Version 12.0 [dataset].
Minneapolis, MN: IPUMS, 2024. https://doi.org/10.18128/D030.V12.0

Groups profiled (132): Afghanistan, Africa, Ns/nec, Albania, Algeria, Argentina, Armenia, Asia, Nec/ns, Australia, Austria, Azerbaijan, Bahamas, Bangladesh, Barbados, Belgium, Belize/british Honduras, Bhutan, Bolivia, Bosnia, Brazil, Bulgaria, Burma (myanmar), Byelorussia, Cambodia (kampuchea), Cameroon, Canada, Cape Verde, Caribbean, Ns, Chile, China, Colombia, Congo, Costa Rica, Croatia, Cuba, Czech Republic, Denmark, Dominica, Dominican Republic, Eastern Africa, Nec/ns, Ecuador, Egypt/united Arab Rep, El Salvador, England, Eritrea, Ethiopia, Europe, Ns, Fiji, Former Yugoslavia, France, Germany, Ghana, Greece, Grenada, Guatemala, Guyana/british Guiana, Haiti, Honduras, Hong Kong, Hungary, India, Indonesia, Iran, Iraq, Ireland, Israel/palestine, Italy, Ivory Coast, Jamaica, Japan, Jordan, Kazakhstan, Kenya, Kuwait, Laos, Lebanon, Liberia, Lithuania, Macedonia, Malaysia, Mexico, Micronesia, Moldavia, Morocco, Nepal, Netherlands, New Zealand, Nicaragua, Nigeria, Other Ussr/russia, Pakistan, Panama, Peru, Philippines, Poland, Portugal, Republic of Georgia, Romania, Saudi Arabia, Scotland, Senegal, Serbia, Sierra Leone, Singapore, Somalia, South Africa (union Of), South Korea, Spain, Sri Lanka (ceylon), St. Lucia, Sudan, Sweden, Switzerland, Syria, Taiwan, Tanzania, Thailand, Togo, Trinidad and Tobago, Turkey, Uganda, Ukraine, United Arab Emirates, United Kingdom (not specified), Uruguay, Ussr, Ns, Uzbekistan, Venezuela, Vietnam, Western Africa, Ns, Yemen Arab Republic (north), Zaire, Zimbabwe
