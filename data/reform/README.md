# Reform options: figures from "The Fiscal Impact of Immigration (2025 Update)"

The two CSV files in this folder hold figures transcribed from one published
report. **They are that report's model estimates. They are not official
statistics**, they do not come from a government agency, and the site's daily
pipeline does not produce or refresh them.

## Source

Daniel Di Martino, "The Fiscal Impact of Immigration (2025 Update)," Manhattan
Institute, October 2025.
<https://manhattan.institute/article/the-fiscal-impact-of-immigration-2025-update>

The report is an 80-page PDF. Page numbers in this file and in the `source`
columns are the PDF's page numbers, which match the numbers printed on the
pages. The figures were transcribed in December 2026. Table values were read
from the PDF's text layer by script and checked against the rendered pages.

## The files

| File | Rows | What a row is |
|---|---|---|
| `fiscal_impact_options.csv` | 55 | A policy option, scenario or plan the report models: 48 single options from Part 4 (pp. 42-58), the Manhattan Institute plan from Part 5 (pp. 59-63), and six plans it is compared with (pp. 63-70). |
| `fiscal_impact_per_immigrant.csv` | 52 | The effect of admitting one immigrant: 15 visa or status categories (pp. 34-37), 2 worked examples without descendants (p. 22), and the 35 education-by-age cells of Tables 7-12 (pp. 30-32). |

## What the numbers measure, as the report states it

- **Federal budget only.** The report estimates effects on federal taxes and
  federal spending. It gives no figures for state or local budgets.
- **Two horizons: 10 years and 30 years.** The report measures "the cumulative
  fiscal impact by the 10th and 30th year" (p. 4) to match the windows the
  Congressional Budget Office uses. The period is 2025-2054 (p. 5; Table 4, p. 19).
- **Nominal dollars.** No inflation adjustment and no discounting of future
  dollars (pp. 3-5). Survey amounts are put in January 2025 dollars and "all
  figures should be interpreted as nominal dollars beginning in 2025" (p. 5).
- **Baseline.** CBO's 2024-2054 economic and demographic projections (p. 15,
  endnote 11), with CBO's 2025 long-term interest rates (endnote 10) and
  present tax rates assumed to continue (p. 5). Every scenario figure is a
  difference from that baseline and from today's immigration flow, which
  Table 33 (p. 60) puts at 1,062,500 permanent immigrants a year. The report
  gives the baseline debt-to-GDP ratio in 2054 as 154% (p. 69).
- **Debt** is the change in federal debt, in billions of dollars, including
  interest on the change (p. 15).
- **GDP** is worded in the report as the size of the economy in the 10th or
  30th year ("GDP in the 10th year ... would be $2 trillion greater", p. 68;
  "by the 30th year", p. 44), in billions of dollars. It is not a running total.
- **Debt-to-GDP** is the change in the debt-to-GDP ratio. The report's tables
  label the column "Debt as % of GDP"; the text calls the change percentage
  points when it discusses the Manhattan Institute plan (pp. 63, 71).
- **Population** is the change in the number of U.S. residents. The report's
  tables give it in millions to two decimals; the CSV gives people, so values
  are exact only to the nearest 10,000.

## What is counted and what is not

Counted (Part 1, pp. 4-19):

- Federal income, payroll and excise taxes, and tax credits.
- Social Security, Medicare, Medicaid, welfare programs and other government
  income payments, higher education and prison costs (Table 6, p. 21).
- The marginal federal cost of public education, with spending on English as
  a second language assigned to immigrants and their descendants (p. 8).
- "Public goods" spending for a list of budget functions (energy, natural
  resources, agriculture, commerce and housing credit, transportation,
  community development, training and labor services, health and safety,
  administration of justice), phased in over an immigrant's first 10 years
  (pp. 13-14).
- Interest on the debt added or saved each year.
- The children and grandchildren of immigrants born in the United States
  inside the window (pp. 9-12).
- Extra capital tax revenue from a larger economy. GDP and the capital stock
  are assumed to grow in proportion to immigrants' labor income (pp. 16-17).
- Emigration (24% within 10 years, 29% within 30; Table 1, p. 7), mortality by
  education, and time spent in prison or nursing homes.
- For deportation scenarios, an assumed cost of $12,600 a person (p. 54).

Not counted:

- State and local budgets.
- Defense and other pure public goods (p. 13).
- Anything after year 30. Young immigrants' later tax payments and
  middle-aged immigrants' retirement benefits fall outside the window (p. 3).
- Effects of immigrants on other workers' wages or jobs. The report assumes
  neither substitution nor complementarity (p. 16).

## Caveats the report states about its own model

1. The short window "underestimat[es] the future contribution of young
   immigrants" and leaves out the retirement of middle-aged ones (p. 5). The
   report says there are "many drawbacks" to this window (p. 4). Because of
   it, immigrants who arrive as children show up as fiscal burdens and some
   older, less-educated immigrants as assets, which the report says would not
   hold over a lifetime (p. 26).
2. The estimates "should not be extrapolated to other countries" (p. 3).
3. The capital tax revenue estimate is "likely an overestimate" (p. 17).
4. The life-expectancy adjustment by education may overstate differences
   among immigrants (p. 6).
5. Taxes and benefits of unlawful immigrants come from data on all
   immigrants, which overstates both; the report assumes the two errors
   offset and calls the effect "ambiguous" (p. 56).
6. Legalization is assumed to add only half the legalized population, since
   many would not have been deported anyway (p. 56). A green card for someone
   already in the country is treated as admitting half an immigrant (pp. 52-53).
7. Several scenario inputs are assumed, not estimated: wage-ranking doubles
   the H-1B program's fiscal effect; EB-5 visas auction for about $500,000
   (p. 48); points-based visas are modeled as extra visas in today's
   employment categories and low-skilled visas as extra H-2B visas (p. 65).
8. The comparison plans rest on the author's reading of each proposal. For
   example the Cato plan is assumed to draw 1 million workers a year, the CAP
   plan "lacks details", and the CIS-style plan is "a rough approximation"
   (pp. 64-65).
9. The model is "supply-driven": people add to the economy because they work,
   not because they consume (p. 29).
10. Fiscal outcomes "should not be the sole criterion for immigration policy"
    (p. 71).

## How the figures were recorded

- **Sign convention.** In `fiscal_impact_options.csv`, negative debt means
  debt is lower, positive GDP means the economy is larger, negative
  debt-to-GDP means the ratio is lower. The report's tables print "Fiscal
  impact (billions)" with the opposite sign (positive means less debt), so
  the debt columns here are that column with the sign reversed. In
  `fiscal_impact_per_immigrant.csv`, a positive net fiscal figure means the
  immigrant reduces the debt, as in the report.
- **A blank cell means the report gives no figure.** Nothing was computed or
  estimated. Most results for the comparison plans appear only as bars with
  no labels (Figures 39-45), and so do many category results (Figures 24-28);
  those cells are blank.
- **`figures_from`** says whether a row's results come from a table (exact as
  printed) or from the prose (rounded, often with "about", "nearly" or
  "over"; the `notes` column quotes the qualifier).
- **Where a table and the prose disagree, the cell holds the table's value**
  and `notes` gives both. The `conflict` column marks such rows:
  `result figure` (a result differs beyond rounding), `rounding`, `people
  count`, `wording`, or `text and figure`. This is a recording rule, not a
  judgment about which value is right.
- **`in_mi_plan`** is `yes` when the Part 5 list (p. 59) contains the same
  change, `partly` when it contains the change at a different scale or with a
  different destination category (`mi_plan_note` explains), and `no`
  otherwise.
- **`author_view`** begins with one of `recommends`, `models for comparison`
  or `argues against`, followed by a few words of the report's own
  description.

### Columns of `fiscal_impact_options.csv`

| Column | Meaning |
|---|---|
| `id`, `group`, `option` | Short slug; the report's section; the report's name for the option. |
| `what_changes` | Plain-language paraphrase of the option. |
| `people_per_year` | People or visas a year the report attaches to the option. Negative means fewer admitted. Read with `people_basis`. |
| `people_total` | A one-time or backlog count (for one-off actions and cleared backlogs). |
| `people_basis`, `people_note` | What the count measures, and the report's wording and page. |
| `debt_10yr_bn`, `debt_30yr_bn` | Change in federal debt, $ billions. Negative = lower debt. |
| `gdp_10yr_bn`, `gdp_30yr_bn` | Change in GDP in year 10 and year 30, $ billions. |
| `debt_to_gdp_10yr_pts`, `debt_to_gdp_30yr_pts` | Change in debt as a percent of GDP. Negative = lower. |
| `population_10yr`, `population_30yr` | Change in U.S. population, people. |
| `gdp_per_capita_10yr_pct`, `gdp_per_capita_30yr_pct` | Percent change in GDP per person. |
| `gdp_10yr_pct`, `gdp_30yr_pct`, `population_10yr_pct`, `population_30yr_pct` | The tables' percent columns. |
| `in_mi_plan`, `mi_plan_note`, `author_view` | See above. |
| `source` | Page and table for the description and for each horizon. |
| `notes` | Caveats the report states, and any place it gives two values. |
| `figures_from`, `conflict` | See above. |

### Columns of `fiscal_impact_per_immigrant.csv`

| Column | Meaning |
|---|---|
| `group`, `kind` | The category, and whether it is a status or visa category, a worked example, or an education-by-age cell. |
| `age_at_arrival`, `age_bracket`, `education` | For education-by-age rows. The report assigns one age to each arrival bracket (p. 5). |
| `net_fiscal_10yr_usd`, `net_fiscal_30yr_usd` | Cumulative net federal fiscal effect of one immigrant, dollars. Positive = reduces the debt. |
| `gdp_10yr_usd`, `gdp_30yr_usd` | GDP effect of one immigrant in year 10 and year 30, dollars. |
| `people_10yr_per_immigrant`, `people_30yr_per_immigrant` | U.S. residents added per immigrant admitted, counting children and grandchildren born here and after deaths and emigration (Tables 9 and 12). |
| `share_remaining_30yr` | Share still in the country after 30 years, where the report states one. |
| `includes_descendants` | `yes` when children and grandchildren are counted. The report says its policy calculations and examples include them (p. 20); two examples on p. 22 leave them out. |
| `figures_from`, `source`, `notes` | As above. |

## The Manhattan Institute plan (Part 5, p. 59)

The report's own package has 17 parts:

1. End the green-card category for parents of U.S. citizens.
2. Cap refugee resettlement at 50,000 a year.
3. Treat spouses and minor children of green-card holders as immediate
   relatives, with no cap.
4. Uncap EB-1 visas and EB-2 National Interest Waiver visas.
5. Exempt U.S. STEM PhD graduates from all visa caps.
6. Create an OECD work visa for up to 10,000 college-educated workers under 35.
7. Let H-4, O-3 and TD visa holders work, and let international students and
   their spouses work off campus part-time.
8. Auction all 9,940 EB-5 green cards each year.
9. Rank the 85,000 cap-subject H-1B visas by wage.
10. End the diversity lottery and move its 55,000 green cards to EB-2.
11. End EB-3 and move its 40,040 visas to EB-2.
12. Award the 135,000 EB-2 visas in order of salary offer.
13. Turn the remaining 138,000 extended-family visas into a points system
    (education, age, English, with a preference for family ties).
14. Recapture all unused employment-based visas to clear the backlog.
15. Create a path to citizenship for DACA recipients.
16. Offer up to 10 million unlawful immigrants a permanent legal status with
    no path to citizenship, for $5,000 a year for 10 years.
17. Deport the remaining 5 million who do not qualify.

Headline results (Table 36, p. 63): GDP $720 billion larger after 10 years
and $3.9 trillion larger after 30 (+1.70% and +4.60%); debt $1.82 trillion
lower and $19.8 trillion lower; GDP per person up 1.45% and 4.37%; population
up 900,000 and 660,000 (+0.25% and +0.18%). For debt-to-GDP see the next
section.

## Where the report gives two values

These affect what the files hold. Each is also in the row's `notes`.

| Subject | One place | Another place |
|---|---|---|
| Plan's effect on debt-to-GDP | -6.20 and -28.90 (Table 36, p. 63); "almost 29 percentage points" (pp. 63, 71) | 5.4 and 27.9 lower (prose, p. 69) |
| Legalize 10 million for a fee, debt reduction | $678 billion and $902 billion (Tables 31-32) | $674 billion and $889 billion (prose, p. 58) |
| Full amnesty, 30-year debt increase | $1,233 billion (Table 32) | "$1.3 trillion" (p. 58) |
| End H-1B, 10-year debt increase | $184 billion (Table 19) | "$185 billion" (p. 44) |
| Number of DACA recipients | 550,000 (p. 55, Table 29) | 500,000 (Table 30, p. 57); 525,210 (Table 37) |
| Parents of U.S. citizens admitted a year | about 150,000 (pp. 42, 44) | 140,000 (Tables 33, 37) |
| Refugee cut under a 50,000 cap | 25,000 fewer (p. 42) | to 40,000 from 75,000 (p. 59); 110,000 to 72,000 (Table 33); -50,000 (Table 37) |
| Plan's change in yearly immigration | 1,062,500 to 950,000, "approximately a 10% reduction" (Table 33, p. 61) | drawn as close to zero in Figure 39 (p. 67); the plan's entries in Table 37 (p. 66) add up to about -21,000 a year |
| EB-5 option | bullet says "End the EB-5 visa category" (p. 45) | describes more investors; tables say "Uncap EB-5" |
| STEM PhD exemption | "green-card caps" (p. 45) | "all visa caps" (Tables 21-22, p. 59) |
| Median new H-1B salary | "about $100,000" (p. 48) | "$97,000" (same sentence) |

## Parts of the report not tabulated here

- Tables 13-18 (pp. 32-34): the effect of admitting one immigrant of each
  type every year.
- Tables 5-6 (pp. 20-21): taxes paid and benefits received, by type, for two
  example immigrants.
- Table 25 (p. 52): unused employment-based green cards by fiscal year.
- Table 28 (pp. 54-55): year-by-year effect of one deportation.
- Tables 33-35 and 37 (pp. 60, 62, 66): the plan's immigrant flow by
  category, education and age, and each plan's assumed changes.
- Figures 29-35 (pp. 37-42): results by race, region and country of origin.
- The Appendix (pp. 73-77): age and education shares of each group.

## The plan's own tables

Three more small files describe the package the report recommends in Part 5. They were typed from the pages named
in each row's `source` column.

| File | What it holds |
|---|---|
| `mi_plan_components.csv` | The 17 changes in the plan, in the order of the list on p.59, paraphrased, each with the `id` of the option in `fiscal_impact_options.csv` that models the same change alone (sometimes at a different size; see that row's `mi_plan_note`). `theme` is this site's grouping, not the report's. |
| `mi_plan_flow.csv` | Table 33 (p.60): permanent immigrants a year by category, under current law and under the plan. Rows marked `printed_total` are the subtotals and total as the table prints them; `pipeline/validate_data.py` checks that the category rows add up to them. |
| `mi_plan_composition.csv` | Tables 34 and 35 (p.62): the education and age of new permanent immigrants, in percent, under current law and under the plan. |

The category `Spouses and minor children of green-card holders` under the plan is printed as "90000" in Table 33.

## A range shared by three plans

For the Dignity Act, the U.S. Citizenship Act of 2021 and the Center for American Progress plan, the report states
the effect on debt-to-GDP only as one range for the three together, without saying which plan is which (p.69):
3.1 to 4.1 points lower after 10 years and 9 to 12.6 points lower after 30. The columns
`debt_to_gdp_10yr_pts_low`, `debt_to_gdp_10yr_pts_high`, `debt_to_gdp_30yr_pts_low` and `debt_to_gdp_30yr_pts_high`
hold that range on each of the three rows. It is the same range three times, not three estimates.

## Notes shown on the site

`page_note` is the short note the Reform options page prints under an option: where the report's text and tables
differ, where a figure is an assumption, or why a plan has blank cells. It is a plain-language summary of `notes`,
which stays the complete record with page numbers.
