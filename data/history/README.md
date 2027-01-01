# Historical Border Patrol apprehensions

Extracted from CBP's PDFs by `tools/extract_cbp_history.py` on 2026-09-29. Not refreshed by the daily pipeline.

- `usbp_apprehensions_annual.csv`: FY1925–FY2019, from
  <https://www.cbp.gov/sites/default/files/assets/documents/2021-Aug/U.S.%20Border%20Patrol%20Total%20Apprehensions%20%28FY%201925%20-%20FY%202020%29%20%28508%29.pdf>
- `usbp_apprehensions_monthly_sector.csv`: FY2000–FY2019 by Border Patrol sector, from
  <https://www.cbp.gov/sites/default/files/assets/documents/2021-Aug/U.S.%20Border%20Patrol%20Monthly%20Encounters%20%28FY%202000%20-%20FY%202020%29%20%28508%29.pdf>

FY2020 onward comes from CBP's Nationwide Encounters CSVs, which separate
Title 42 expulsions from Title 8 apprehensions; the PDFs do not.

Checks at extraction: every month's sectors add up to the PDF's monthly total; yearly sums of the monthly file against the annual file:
all years agree.

# USCIS historical processing times

Extracted by `tools/extract_uscis_processing_times.py` on 2026-12-07 from the two
pages of <https://egov.uscis.gov/processing-times/historic-pt>, which the author
printed to PDF from a browser that day (the site refuses cloud machines). The
PDFs are in `data/raw/uscis_processing_times/`. Not refreshed by the daily pipeline.

- `uscis_processing_times.csv`: national median processing time in months, one
  row per form, basis for filing and fiscal year. FY2014-FY2019 (48 rows of the
  table) and FY2021-FY2026 (52 rows); 600 figures. `as_published` keeps the cell
  as printed; `median_months` is blank where USCIS printed N/A or NA.
- `uscis_processing_times_notes.csv`: the references, notes and sources printed
  under each table. `form_footnote` and `year_footnote` in the main file point to
  the rows of kind `reference` for the same `source_file`.

Things to know before using it:

- FY2020 is on neither page. The current page covers the latest six years and
  the older page stops at FY2019.
- The two pages are separate reports, queried October 2023 and October 2026.
  USCIS says figures may differ between reports, and several forms change their
  basis for filing between them (I-90, I-130, I-600A, I-730, I-817 and others),
  so a form's series is not always continuous across FY2019 and FY2021.
- USCIS says these medians are not comparable to the times on its current
  processing-times page, which uses a different method.
- On the FY2014-2019 page, Form I-730 carries footnote mark 5, which is the
  footnote about I-130 adoptions; footnote 6, about refugees' family members,
  is the one that reads as meant for it. The mark is kept as printed.

Checks at extraction: every row has a form, a description and six figures; each
PDF's years match its heading; every footnote mark has a footnote; and all 100
rows of figures agree, in order, with a second reading of the PDFs by `pdftotext`.

# Green card lines: backlogs, limits and visas used

These files feed the Start here, Family, Employment-based, Humanitarian, Other immigration, Green card backlog and Reform options pages. Each was
read once from files held verbatim under `data/raw/`; rerun the tool named when the
archive gains a newer file. None is part of the daily run.

## USCIS backlog reports (`tools/extract_uscis_backlog.py`)

- `uscis_petitions_awaiting_visa.csv`: approved petitions whose beneficiary cannot
  get a green card because no visa number is available, by category and country of
  birth, one snapshot per report. Employment categories come from the I-140, I-360
  and I-526 report, family categories from the I-130 report.
- `uscis_i140_by_year.csv`: employer petitions (Form I-140) by the fiscal year
  received and their status now, by preference and country.
- `uscis_eb_adjustment_inventory.csv`: pending employment-based green-card
  applications (Form I-485) by country, category, year of priority date, and
  whether a visa is available.
- `uscis_i130_by_quarter.csv`: family petitions (Form I-130) received, approved,
  denied and pending each quarter, for immediate relatives and for all other
  relatives; national totals only.

Things to know:

- USCIS counts the principal beneficiary only. Spouses and children who will
  immigrate on the same petition are not in these figures, and one person can
  have more than one petition.
- "Awaiting a visa" is judged against the Final Action chart of that month's Visa
  Bulletin. A category with no cut-off date that month shows zero, so a count can
  jump when the State Department sets or removes a date.
- Petitions USCIS has not yet decided are not in the awaiting-visa counts, and
  USCIS does not publish pending family petitions by category or country. The
  family lines are therefore understated.
- USCIS withholds small cells in the I-485 inventory; they are counted in
  `withheld_cells` and left out of the sums.

## Visa numbers used (`tools/extract_visa_numbers.py`)

- `visa_numbers_used.csv`: Table V of the State Department's Report of the Visa
  Office, FY2000 to FY2024: visas issued abroad plus adjustments of status that
  counted against the yearly limits, by foreign state of chargeability and
  preference category. `level` says whether a row is a country, a region or the
  worldwide line.

Things to know:

- `E3` leaves out Other Workers, which are `EW`.
- In the FY2024 report the printed worldwide totals for E1 (47,462) and F4
  (66,326) are 268 and 2 higher than the sum of the country rows, which do agree
  with the category totals printed elsewhere in the table. The file keeps what is
  printed; `pipeline/visa_queue.py` sums the country rows.
- Country names are as printed each year and are not harmonised (Cape Verde and
  Cabo Verde, Swaziland and Eswatini).
- FY2006 and FY2007 carry a separate Schedule A column.

## Visas issued abroad (`tools/extract_visas_issued_abroad.py`)

- `visas_issued_abroad.csv`: Table VI of the same report, FY2000 to FY2024:
  family and employment preference visas issued at consulates abroad, by
  foreign state of chargeability and preference category. It is the abroad part
  of `visa_numbers_used.csv` (which adds adjustments of status inside the United
  States) and has the same columns, levels, row names and category codes. The
  fourth employment preference is also given by the sub-class State prints;
  `E4` is their total.

The sub-classes of the fourth preference, under the visa symbol each column is
headed with, and what the report's own key calls them:

| code | class | years printed |
|---|---|---|
| `SD` | ministers of religion | all |
| `SR` | certain religious workers (the group with its own limit) | all |
| `SE` | certain employees or former employees of the U.S. government abroad | all |
| `SF`, `SG`, `SH` | three groups of former Panama Canal employees | all |
| `SJ` | spouse or child of certain foreign medical graduates | all |
| `SK` | certain retired employees of international organizations and their families | all |
| `SL` | juvenile court dependents (special immigrant juveniles) | all |
| `BC` | certain international broadcasters | FY2001 on |
| `SN` | certain retired NATO civilian employees and their families | FY2001 on |
| `SI` | Iraqi and Afghan translators | FY2006 only, all zero |
| `SSC` | printed "SSC": class SS, surviving spouse or child of a U.S. government employee abroad | FY2022 on |

Each code covers the principal and the family members who come with them.

Things to know:

- Juveniles are not in it. The `SL` column holds one visa in 25 years (El
  Salvador, FY2015), because these children get their green cards by adjusting
  status. `E4` here is therefore workers and their families.
- Iraqi and Afghan special immigrants (`SI`, `SQ`) are outside `E4`. `SQ` is
  never a column; `SI` is one in FY2006 only and is zero. From FY2007 the report
  counts both under "Special Immigrants", outside the employment preferences.
- From FY2024 most U.S. government employees abroad are outside too: the
  National Defense Authorization Act for FY2024 gave them visa numbers of their
  own (2,838 visas in FY2024, counted under "Special Immigrants"), so `SE`
  drops from 733 to 45 and `E4` from 1,067 to 323.
- FY2004 and FY2005 are marked "preliminary" and their three total columns
  leave classes out (the 4th total has no broadcasters or religious workers, the
  employment total no broadcasters and no fifth preference). For those two
  years `E4`, `EMPLOYMENT_TOTAL` and `TOTAL` are the sum of the printed parts,
  not the printed totals. The sums match the final figures in a later report.
- FY2008 prints Fiji's employment total as 0 and its grand total without its 6
  employment visas, while the region and worldwide lines count them. The file
  keeps what is printed, so that year's country rows add to 6 fewer than the
  worldwide `EMPLOYMENT_TOTAL` and `TOTAL`.
- No cell should be larger than the same cell of `visa_numbers_used.csv`. None
  is for China, India, Mexico, the Philippines, any region or the world. 22
  small cells are: Hong Kong (FY2006, fifth preference and Schedule A);
  Turkmenistan (FY2008, fifth preference); in FY2009 the Cayman Islands,
  Falkland Islands and Pitcairn, where this table prints the British dependent
  areas' figures on different rows from Table V (the British Virgin Islands'
  row there is the Cayman Islands' row here); and Vatican City in FY2009 (7
  fourth preference visas against none). Both files keep what is printed.
- Names are as printed and four are spelled differently from Table V in the
  same year: "Hong Kong S.A.R." (FY2006 to FY2014; Table V has no final dot),
  "St. Pierre & Miquelon" (FY2000 to FY2003), "Cocos (Keeling) Islands"
  (FY2006) and "Modova" (FY2007 to FY2009). "China - PRC nationals adjusting
  under CSPA" is a Table V row only.
- `E3` leaves out Other Workers, which are `EW`. `SCHEDULE_A` is printed for
  FY2006 to FY2010 and is zero from FY2008.
- The reports for FY1992 to FY1999 in the archive are scans whose text layer
  misreads digits; they are not read. The table has no parts before FY2006 to
  compare the whole against.

Checks at extraction: country rows add to the region and worldwide lines in
every column of every year (FY2008 Fiji aside); every row's categories add to
its totals; the separate "Part" files of FY2006 to FY2024 give the same 147,901
cells as the whole-table files; and each year's worldwide line, sub-classes
included, equals the class totals in Table II of the same report (the FY2004
report alone differs, by 32 broadcasters that a later report restores).

## Green cards by class since FY1986 (`tools/extract_lpr_classes_history.py`)

- `green_cards_by_class_long.csv`: people who became permanent residents each
  fiscal year by class of admission, from five yearbook editions so that every
  year comes from the newest edition that prints it.
- `green_card_dependents.csv`: principals, spouses and children in each family
  and employment category, FY2005 to FY2024 except FY2012 (the table is not in
  the archive for that year). It gives the number of people per petition used in
  the wait estimate.

Things to know:

- FY1986 to FY1995 are the older "immigrants admitted" series; DHS restated
  FY1996 on, so there is a small break between FY1995 and FY1996.
- FY1989 to FY1992 "Other" is dominated by the 1986 legalization.
- The employment categories before FY1992 are those of the earlier law and are
  kept as one class, "Employment-based, pre-1992 preferences".
- DHS rounds every cell to the nearest 10 from the 2023 edition on. Cells DHS
  withheld and the tool inferred from totals are flagged in `inferred`.

## Special immigrant juveniles (`tools/extract_sij_green_cards.py`)

- `green_cards_special_immigrant_juveniles.csv`: green cards given each fiscal
  year to children a court found abused, abandoned or neglected, with the EB-4
  total printed in the same table. FY1994 to FY2024, one row a year, from
  yearbook Table 5 (to FY2004) and Table 7 (from FY2005).

The law files these children under the fourth employment preference, but they
are not workers. `visa_queue.long_classes()` takes them out of work, and
`pipeline/categories.py` counts them as humanitarian, so the Employment-based
and Start here pages leave them out and the Humanitarian page shows them.

Things to know:

- DHS prints them as "juvenile court dependents" (class codes SL1 and SL6).
- FY1992 and FY1993 are missing: the archive's first yearbook is the 1994
  edition. Juveniles were a few hundred a year then; nothing is estimated.
- `eb4_total` is the total in that year's own edition. It differs a little from
  `green_cards_by_class_long.csv`, which takes each year from a later edition.
  In FY2007 to FY2009 it is 443 to 3,131 higher, because those editions printed
  Iraqi and Afghan special immigrants under EB-4; `note` says so.
- No source counts juveniles apart in the visa backlog or in visas used by
  country, so on those charts EB-4 is shown whole and kept out of the totals.

## Green cards by country and broad class (`tools/extract_lpr_by_country_class.py`)

- `green_cards_by_country_broad_class.csv`: yearbook Table 10, people who became
  permanent residents by region and country of birth and broad class (family
  preferences, employment, immediate relatives, diversity, refugees and asylees,
  other). FY2005 to FY2024, one edition per year.

`transform.py` takes only the last two columns from it. DHS's green-cards-by-country
workbook has no sheet for refugees, asylees or the other classes, so this table
is what lets the legal-immigration page show them by country.

Things to know:

- Cells DHS withheld are empty. What a country's cells leave unexplained stays
  on the line "Not broken out by country".
- `name_printed` is the label as printed; `name` corrects three mislabeled rows
  in the FY2023 edition and is the one to join on.
- "Korea" is one row in FY2005 to FY2008 and two rows afterwards.
- Each block has a "Total" row. "All other countries" is the edition's own
  remainder, not the remainder of another table.

## Detailed classes outside family and employment (`tools/extract_lpr_detailed_classes.py`)

- `green_cards_detailed_classes.csv`: every printed line of the yearbook's
  detailed class-of-admission table (Table 5 to FY2004, Table 7 from FY2005)
  that is not an immediate relative, family preference or EB-1/2/3/5 line:
  refugees, asylees, the Cuban Adjustment Act, diversity, the 1986 legalization,
  NACARA, HRIFA, cancellation of removal, parolees, T and U visas, Iraqi and
  Afghan special immigrants and the rest, plus every line inside EB-4. FY1996
  to FY2024, each year from its own edition, with adjustments and new arrivals
  apart.
- `green_cards_cuban_adjustment.csv`: one row a year, FY1991 to FY2024: people
  who adjusted under the Cuban Adjustment Act of 1966, and the refugee and
  asylee totals printed beside them.

Nothing in the pipeline reads these two files yet.

Things to know:

- `level` is line, subtotal or reference. A subtotal repeats its lines: add
  lines, or subtotals of one depth, never both. The four reference rows of a
  year (all green cards, immediate relatives, family preferences, employment
  preferences) plus the top subtotals outside them add up to the printed total.
- `counted_in` says whether a row is outside family and employment or inside
  the employment preferences (the EB-4 lines). EB-4 rows are already in the
  employment reference row.
- `suggested_group` (humanitarian, other, employment) and `class_name` are this
  tool's, not the yearbook's. The list is `CLASSES` in the tool.
- DHS withheld many small lines in FY2003 to FY2022 (`withheld` = D, figures
  empty). To protect a cell of 1 or 2 it also withholds a second line, and in
  FY2009, 2011, 2013, 2016 and 2020 that line is "Spouses of AS6 (AS7)", 3,000
  to 13,700 asylees. Use the subtotal; `not_in_printed_lines` on each subtotal
  says how many people its printed lines leave out.
- FY1996 to FY1998 have no columns for adjustments and new arrivals. The split
  is filled only where the line or a heading above it says so (`split_basis`).
- Each year is its own edition, so totals differ from
  `green_cards_by_class_long.csv` where that file uses a later, revised edition
  (FY1996 to FY2006; the largest is FY2004, 11,741 lower here).
- In FY2007 to FY2009 Iraqi and Afghan special immigrants are printed inside
  EB-4; from FY2010 outside the employment preferences.
- The FY2024 workbook prints "0" for hyphens in a few labels ("P.L. 890732");
  `label_printed` keeps that, `class_name` is clean.
- FY1994 and FY1995 are scans and are not read for the detailed table.
- Cuban Adjustment Act: DHS prints it inside "Refugees" (codes CU6, Cubans, and
  CU7, their non-Cuban spouses and children). FY1991 to FY1995 come from the
  yearbook's table of refugees and asylees by enactment, one figure with no
  CU6/CU7 split; before FY1991 that table has decade totals only. The edition
  prints no subtotal for refugees before FY2002.
- Cuba's row in `green_cards_by_country_broad_class.csv` is not this count: it
  is refugees and asylees born in Cuba, which adds Cuban-born refugees and
  asylees and leaves out the non-Cuban family (CU7) and Cubans born elsewhere.

## Diversity visa lottery (`tools/extract_diversity_visas.py`)

- `diversity_visa_program.csv`: one row per lottery year, DV-1995 to DV-2026:
  qualified entries, people selected, the year's limit as printed, and visas
  issued plus adjustments of status.
- `diversity_visa_by_country.csv`: people selected (DV-2004 to DV-2026) and
  visas issued plus adjustments (FY1995 to FY2024) by foreign state, with the
  region and worldwide totals Table VII prints.

Entries, selected and the limit come from the results notice in the Visa
Bulletin each summer; visas come from Table VII of the Report of the Visa
Office. Nothing in the pipeline reads these two files yet.

Things to know:

- Entries are exact from DV-2012. Before that the notice prints "over 5.9
  million" and the like; `entries_printed` keeps the wording.
- `entries_with_family` (entries with spouses and children) is printed for
  DV-2011 to DV-2022 only.
- `selected` is far above the limit on purpose: many of those selected never
  finish. From DV-2023 the notice says it counts selectees with their spouses
  and children; earlier notices say only "applicants".
- `limit_printed` is the notice's: 50,000 for DV-2004 to DV-2019 (55,000 less
  up to 5,000 for NACARA), none printed for DV-2020, about 54,750 to 54,850 for
  DV-2021 to DV-2024, 51,350 and 51,850 for DV-2025 and DV-2026.
- Visas can exceed the limit (FY2022, FY2023): unused numbers are recaptured.
- State's visas and adjustments are not DHS's diversity green cards of the same
  fiscal year: DHS counts arrivals and adjustments, State counts visas.
- Names are as printed and differ between the two sources (capitals in the
  notices) and across years. Dependent areas are rows of their own.
- A dash in Table VII (`mark`) is a state that was not in that year's lottery.
- Entries by country are not here: the archive holds no table of them.

## State Department visa waiting list (`tools/extract_waiting_list.py`)

- `nvc_waiting_list.csv`: applicants registered at the National Visa Center on
  November 1 of 2009 to 2018, 2020 and 2021, by category, and for the largest
  countries in each category.

Things to know:

- These counts include family members, unlike USCIS's, but leave out everyone who
  will adjust status inside the United States, which is most employment cases.
- There is no 2019 report in the archive, and none after 2021: the State
  Department's link to its current report returned "not found" in December 2026.
- The State Department says the 2020 and 2021 counts are inflated because the
  pandemic limited visa processing.
- The reports are copies kept by cis.org; only the largest countries are listed.
- The `category_total` table repeats its components in the total rows. Do not sum it.

## Labor certification (`tools/extract_perm.py`)

- `perm_by_year.csv`: PERM applications decided each fiscal year (certified,
  denied, withdrawn) and, from FY2015, the days from receipt to decision
  (median and quartiles; `median_days_certified` is for approved cases).
- `perm_by_country.csv`: certified applications by the worker's country of
  citizenship.
- `perm_by_education.csv`: certified applications by the job's minimum education.

Things to know:

- Only yearly totals are kept. The case files name employers; no case, employer
  or person appears in these files, and none should be added.
- Workbooks before FY2015 carry no received date, so there are no durations.
- FY2024 matches the department's own summary exactly (102,036 certified, 5,031
  denied, 7,483 withdrawn). For FY2025 the case file holds 147,056 decisions and
  the department's summary counts 148,227 (138,093 certified, 3,404 denied, 6,730
  withdrawn); the file is kept as published. FY2026 again matches the summary
  exactly (159,277 certified, 5,615 denied, 6,187 withdrawn).
- The FY2020 workbook carries a leftover three-column working sheet, which is
  not read. The FY2025 and FY2026 workbooks have no country or education
  column, so those two files end with FY2024.
- From FY2026 the department links its case files under `dol.gov/media/`, not
  `/oflc/`. The manifest of 2026-12-15 lists the PERM and prevailing wage files
  from there; `tools/download_pages.py` does not yet follow that address.
- The time measured is filing to decision. It leaves out the months an employer
  spends on recruitment and the prevailing wage determination before filing.
- Workbooks over 50 MB are not in the repository; the tool reads them from the
  author's OneDrive copy and checks each against the size in the manifest.

## Labor certification by month, and prevailing wages

- `perm_by_month.csv` (`tools/extract_perm_monthly.py`): PERM applications
  received, approved, denied and withdrawn each month, the median days to
  approval, and the number still waiting at the end of the month. Decisions run
  from October 2007 to September 2026; received dates, waiting counts and
  durations start in fiscal 2015.
- `perm_pending_reported.csv` (`tools/extract_perm_pending_reported.py`): the
  pending counts the Labor Department itself printed, with the page and the
  wording each came from: applications remaining at the end of each quarter
  from December 2016 to September 2026 (PERM Selected Statistics; no edition
  was found for March and June 2017 or December 2019, and the shares by stage
  are typed in only for the September editions), quarterly active cases in
  fiscal 2009 and 2010 and
  the Atlanta processing center's pending cases for fiscal 2011 to 2016 (annual
  reports), and the shares by stage of review from the pie charts.
- `prevailing_wage_by_year.csv` (`tools/extract_prevailing_wage.py`): prevailing
  wage determinations issued for PERM each fiscal year, 2010 to 2026, and the
  days from request to determination (median and quartiles) from fiscal 2015.

Things to know:

- Only monthly and yearly totals are kept, as for the yearly PERM files: no
  case, employer or person.
- `pending_complete` is 1 only through October 2024. An application that had no
  decision when the newest case file was made (September 30, 2026) is in no
  file, so later months undercount both the applications received and those
  waiting. The tool marks a month complete when at most 1% of its count was
  decided only in the files' last six months, and tests that rule by pretending
  the files ended earlier. Complete means within about 3%, and a little low.
- Where both exist, the count from the case files is within 2% of the
  department's printed figure for each September 30 from 2017 to 2024, and
  within 2.2% at 27 of the 29 quarter-ends from December 2016 to September
  2024. The two exceptions are June 2019 (4.3% above) and June 2021, where the
  department printed 72,556, the same count as for March, and the files give
  62,714. For 2014 to 2016 it is 5,000 to 6,000 above the processing center's
  count; the reports do not say what that count leaves out.
- The department's own figures do not add up from one year-end to the next:
  157,669 remaining on September 30, 2025, plus 110,809 received, less 171,079
  processed in fiscal 2026 leaves 97,399, and it printed 90,121.
- The fiscal 2026 prevailing wage row carries the tool's "not a full year"
  note because no determination is dated before November 3, 2025; the file is
  the year-end file. October 2025 is also the month with one PERM approval.
- The 2023 total (146,179) is the sum of the two counts the page prints, one for
  each case system. The same date can appear twice, from two reports.
- The monthly rows of a fiscal year add up to `perm_by_year.csv` except four
  decisions dated outside their file's year, named in `note`.
- Prevailing wage rows are requests for PERM only, each counted once at its
  first determination; withdrawn requests are left out. The files for fiscal
  2010 to 2014 have no request date, so those years have counts and no days.
- The case files have no field that links a worker's filings or records an
  earlier place in line, so they cannot show how many applications are for
  workers changing employers.

## The department's processing-times page (`tools/extract_dol_processing_times.py`)

- `dol_processing_times_monthly.csv`: what the Labor Department's
  processing-times page printed, one row per month the Internet Archive
  captured it: the "as of" date, the filing month of the PERM applications in
  analyst review, audit review and reconsideration, the average days to a
  decision, and for PERM prevailing wage requests the receipt month being
  worked on. `source_url` is the Archive's copy each row was read from.
- `dol_processing_times_pwd_by_receipt_month.csv`: the page's table of PERM
  prevailing wage requests by the month they were received, one row per
  reading and receipt month: received, determined and average days (readings
  dated November 30, 2021 to September 30, 2023), then requests remaining
  (from the reading dated November 30, 2023).

Things to know:

- The page is https://flag.dol.gov/processingtimes from May 2020; before that
  the PERM table was on the front page of icert.doleta.gov. The department
  overwrites the page, so its history exists only in the Archive's captures,
  saved under `data/raw/dol_processing_times_wayback/` and listed with their
  hashes in `data/catalog/dol_processing_times_wayback_manifest_*.csv`.
- 81 months have a row: 75 of the 80 months from May 2020 to December 2026,
  and six months of the earlier site (April and May 2009, June 2010, January
  2012, June 2013, June 2015). On 2026-12-15 the Archive stopped answering
  (HTTP 429) before the rest were fetched; a second run later that day, 30
  seconds apart, saved four more captures before the same answer. The captures
  still to fetch (three of the current page, 98 of the earlier site) are
  marked in `data/catalog/dol_processing_times_wayback_captures_2026-12-15.csv`;
  `tools/download_dol_processing_times.py --archive` fetches them, slowly, and
  stops at the first refusal.
  July and August 2021 and October 2025 have no capture that can be read.
- The capture of January 2024 prints the first two rows of the wage-request
  table a second time at its foot, with the same figures; the repeat is left
  out and noted in the row.
- `data/private/permtracker/dol-processing-times.csv` is a private site's
  record of the same page (PERM Tracker, CC BY-NC 4.0; see
  `data/private/README.md`). It is not merged into these files. The
  Employment-based page takes from it only the months of "average days in
  analyst review" that our own copies lack, and says which; validation
  compares the two records month by month.
- Two capture months can carry the same "as of" date, when the department had
  not yet updated the page; a reading posted and replaced between two captures
  is not in the file.
- The page never printed how many PERM applications are waiting. "Remaining
  requests" are prevailing wage requests. The PERM count is in
  `perm_pending_reported.csv`.
- From the reading dated October 31, 2026 the page prints no analyst-review
  filing month, only the average days over the last 30, 90 and 180 days.
- A blank is a figure the page did not print. `note` says where a cell was
  read around a misprint (a month typed with the wrong year) or kept as
  printed although it looks wrong.

# U.S. population since 1820

Written by `tools/extract_population.py` from Census Bureau files held under
`data/raw/census_migration/`. It is the divisor when the legal-immigration page
shows green cards as a percentage of the population. Rerun the tool when a
newer vintage of the national estimates is added to the archive.

- `us_population.csv`: population on July 1 of each year, 1820 to 2025, with the
  basis of the figure and the file it came from.

Things to know:

- The basis changes over time and is recorded per row: resident population
  without Alaska and Hawaii to 1939; Armed Forces overseas added from 1940 to
  1979, and Alaska and Hawaii from 1950; resident population from 1980.
- 1820 to 1899 were read from the page image of Historical Statistics of the
  United States (series A 7); the scan's text layer drops digits.
- The 1990s use the intercensal estimates, not the older table's figures, which
  would put a false 3.5% jump at 2000.

# Humanitarian routes: refugees, asylum, U and T visas, juveniles

These files feed the Humanitarian page. Each was read once from files held
verbatim under `data/raw/`; rerun the tool named when the archive gains a newer
file. None is part of the daily run. An empty cell means the source does not
print the figure or withheld it; it never means zero. `source_file` is relative
to `data/raw` in the refugee, asylum-grant and USCIS asylum files, to
`data/raw/eoir` in the two court files and to `data/raw/uscis` in the juvenile
files (except the by-country file, which is relative to `data/raw`); the U and T
visa files give the path from the top of the repository.

## Refugees (`tools/extract_refugees.py`)

- `refugee_ceilings_admissions.csv`: one row per fiscal year, 1975 to 2027: the
  number of refugees the President authorized (`ceiling`, from FY1987) and the
  number the State Department counts as admitted.
- `refugee_admissions_by_region.csv`: admissions by region since FY1975
  (`state_cumulative`), ceiling and admissions by region since FY2001
  (`state_year_sheet`), and the final ceilings by area for FY1987 to FY2004
  (`yearbook_ceiling`). `series` tells them apart; do not add series together.
- `refugee_admissions_by_nationality.csv`: admissions by nationality, FY1990 to
  FY2027. FY2001 on comes from State's yearly sheets (exact counts); FY1990 to
  FY2000 from the 2004 yearbook, with its marks. `level` is total, region,
  subregion or country.
- `refugee_admissions_by_month.csv`: refugees admitted each month, October 2000
  to October 2026.

Admissions come from the State Department's Refugee Admissions Report as of
October 31, 2026 (`rpc/`); ceilings before FY2001 from the yearbook table of
"authorized admissions" in the 1994, 2000 and 2004 editions.

Things to know:

- Ceilings for FY1980 to FY1986 are not in the archive: its first yearbook is
  the 1994 edition, whose table starts in FY1987. Nothing is estimated.
- FY1987 to FY1989 ceilings are read from a scanned page. The yearly totals of
  that page equal the 2000 edition's spreadsheet for the five years both print.
  For FY1987 the areas printed add to 66,000 and the total is 70,000.
- FY1989 to FY1995: the ceiling included places for Amerasians (15,000 in 1990
  and 1991, 18,500 in 1992). The yearbook table leaves them out and its note
  gives the full level; `ceiling` is the full level and `ceiling_table_row`
  the line as printed. State's admissions for FY1989 to FY2019 include
  Amerasian immigrants.
- "Admitted" here is State's count. The yearbook's own arrivals series (the
  "Refugee arrivals" line in `data/legal_annual.csv`) leaves out Amerasians from
  FY1992: it is lower by 17,000 in FY1992, by 240 to 5,300 a year in FY1993 to
  FY2002 and by under 300 a year in FY2003 to FY2019; in FY2020 to FY2024 it is
  26 to 54 higher. The two agree for FY1980 to FY1991. Use State's count next
  to the ceiling.
- FY2024 and FY2025 give each region a range ("30,000 - 50,000"): `ceiling` is
  empty for those regions and `ceiling_low` / `ceiling_high` hold the ends.
  FY2020 was divided by category of refugee, not region. The FY2026 and FY2027
  sheets print a yearly ceiling (17,500) and none by region; no other file in
  the archive states those two ceilings.
- The yearbook prints final ceilings, after mid-year changes; State's sheets
  print them as they stood. For FY2001 to FY2004 the yearly totals agree and
  four regional figures differ; both are kept, each in its own series.
- FY2027 holds October 2026 only (`partial_year` = 1). Months after the report
  date are left out of the monthly file, not written as 0.
- State's report says a court settlement makes some arrivals from FY2020 on
  count against the FY2018 ceiling. It does not say how many.
- FY1990 to FY1995 by nationality come from INS records and do not add to
  State's totals (FY1990: 109,078 against 122,066). In those rows `mark` is D
  (withheld), NA (not available) or X (not applicable) where the count is empty.
- Region names differ by source: State's cumulative table keeps the former
  Soviet Union and Kosovo apart from Europe; the yearly sheets do so only for
  FY2001 to FY2003; the yearbook's by-country table uses continents.

Checks at extraction: countries add to regions, regions to the grand total and
months to the year in all 27 yearly sheets; every yearly total equals the
cumulative table; the areas of each yearbook ceiling add to its total except
FY1987; the table line plus the places for Amerasians equals the level the note
states in all seven years.

## People granted asylum (`tools/extract_asylum_grants.py`)

- `asylum_grants_by_year.csv`: individuals granted asylum each fiscal year, 1990
  to 2024: by a USCIS asylum officer (`affirmative`), by an immigration judge
  (`defensive`) and the total. From yearbook Table 16, 2024 edition.
- `asylum_grants_by_nationality.csv`: the same two routes by region and country
  of nationality, FY1996 to FY2024 (yearbook Tables 17 and 19; the 2024 edition
  for FY2015 on, the 2014 edition for FY2005 to FY2014, the 2005 edition
  before).

Things to know:

- These are people, including the spouse and children granted asylum with the
  applicant. Applications and cases are in the two sections below.
- DHS revises every year in every edition. FY2023 affirmative grants were
  22,300 in the 2023 edition and 19,420 in the 2024 edition; FY2022 went from
  14,134 to 12,620 in two editions. `total_lowest_printed`,
  `total_highest_printed` and `note` give the range across the 20 editions held.
- The 2024 edition rounds every cell to the nearest 10, so `total` can differ
  from the two routes added by up to 10. The `*_2022_edition` columns are the
  figures of the last unrounded edition: an older count, not a more exact one.
- The by-nationality rows carry the totals of their own edition, which differ
  from the yearly file for 22 route-years (FY2012 affirmative: 17,400 against
  16,870).
- `mark` is D (withheld), X (not applicable) or NA; the count is then empty.
  In the 2024 edition "All other countries" includes every country under 10.
- Nothing before FY1990. A grant of asylum is not a green card.

Checks at extraction: every edition runs from 1990 to its own year; the two
routes add to the total exactly in all 441 year-rows of the unrounded editions;
regions and countries add to each table's total, and that total equals Table 16
of the same edition.

## Affirmative asylum at USCIS (`tools/extract_uscis_asylum.py`)

Applications for asylum filed with a USCIS asylum office (Form I-589) by people
who are not in removal proceedings: how many were received, how many were
completed and how, and how many were waiting. Asylum asked for in immigration
court is not here.

- `uscis_affirmative_asylum.csv`: one row per series and period (month, quarter
  or fiscal year): received, reopened, completed, approved, denied, referred to
  an immigration judge, closed, and pending at the end of the period, each as
  printed, with a `note`.
- `uscis_affirmative_asylum_by_nationality.csv`: fiscal 2014 to 2024 by
  nationality (total and 26 lines): cases filed, granted, denied, referred,
  closed, and filed cases still undecided on January 31, 2025; rounded to the
  nearest 10.

Six series, never spliced: `yearbook_cases` (fiscal 1973-2004),
`yearbook_pending` (1995-1999), `asylum_office_workload` (monthly, February
2010-September 2019), `all_forms_quarterly` (fiscal 2013 Q1 on),
`asylum_division_monthly` (fiscal 2022, 2023 and October-December 2024) and
`ohss_asylum_workload` (fiscal 2014-2024).

Things to know:

- The unit is the application ("case"). One application can cover a spouse and
  children, so these are not counts of people.
- `*` in `terminated` is USCIS's mark for 1 to 9.
- The series disagree where they overlap, and the run prints every overlap. The
  quarterly report is a snapshot that is never revised: for fiscal 2022 it shows
  195,279 received where the later monthly workbook shows 240,617 and OHSS 245,230.
- For the backlog use the monthly series to September 2019 and the quarterly
  report after. The quarterly report's pending for June 2013-March 2014 and
  December 2016 does not fit the monthly series; the `note` column says so.
- "Denied" leaves out referrals to an immigration judge through fiscal 2019
  (`denied`) and includes them from fiscal 2020 (`denied_or_referred`). Total
  completions, which add closed cases, are printed from fiscal 2021.
- In the quarterly report, year-end pending for fiscal 2013-2020 is on the
  fourth-quarter row; the fiscal-year row has it from fiscal 2021.
- The OHSS "pending" figure is not a backlog: it counts each filing year's cases
  still undecided on one later date. It is in the nationality file only.
- Nothing covers fiscal 2005-2009 or October 2009-January 2010. April-June 2011
  and the fiscal 2024 monthly workbook are not in the archive.
- Fiscal years end September 30 (June 30 before 1977; July-September 1976 is a
  separate `transition_quarter` row).

## Immigration courts: asylum and caseload (`tools/extract_eoir_asylum.py`)

- `eoir_court_caseload.csv`: one row per fiscal year, FY1983 to FY2026: new cases
  and total completions at the immigration courts, cases pending on September 30
  (FY2017 on), and, in a separate column, the pending count the Statistics
  Yearbooks printed for FY2009 to FY2016.
- `eoir_asylum.csv`: asylum at the immigration courts, one row per series,
  measure and fiscal year: applications received (affirmative, defensive),
  decisions by outcome, the grant rate where EOIR printed one, and applications
  pending at year end (FY2017 on).

Read from EOIR's adjudication statistics (five PDFs, data generated October 22,
2026) and its Statistics Yearbooks for FY2000, FY2001 and FY2003 to FY2016. The
FY2015 and FY2016 yearbooks were added on 2026-12-15
(`data/catalog/eoir_humanitarian_manifest_2026-12-15.csv`).

Things to know:

- EOIR counts cases, applications and decisions, not people.
- `eoir_asylum.csv` holds three series that are not the same measure:
  yearbooks to the FY2012 edition (FY1996 to FY2012), yearbooks from the FY2013
  edition, which EOIR says use "a new methodology" (FY2009 to FY2016), and the
  current tables (FY2017 to FY2026). FY2009 to FY2012 are in both yearbook
  series: FY2012 has 44,282 completions and 11,978 grants in the old one, 33,576
  and 10,575 in the new. No year is in both the yearbooks and the current
  tables; receipts go from 65,218 (FY2016) to 146,933 (FY2017).
- The outcome lists differ. Yearbooks: granted, denied, withdrawn, abandoned,
  other. Current tables: granted, denied, abandoned, not adjudicated, withdrawn,
  administrative closure, for initial case completions only.
- The grant rate is printed only in the yearbooks: grants / (grants + denials).
- The two pending-case columns are different counts. The yearbooks show 518,545
  for September 30, 2016 and the current table 975,999 a year later, in a year
  with 295,259 new cases and 163,074 completions. Neither source explains the
  difference of about 325,000. Do not draw them as one line.
- The yearly change in pending cases is 11,000 to 35,000 more than new cases
  minus completions. The change in pending asylum applications is not explained
  by applications filed minus asylum decisions at all (FY2025: -16,466 against
  +612,905).
- Each yearbook edition restated earlier years; the newest edition of each
  series is kept and older figures are in `note`. FY2014 receipts were 41,920 in
  the FY2014 edition and 55,184 in the FY2016 edition.
- EOIR regenerates the current tables, so every year in them changes with each
  release. FY2026 is a full year generated 22 days after it ended.
- FY1996 to FY1998 receipts are read from chart labels in the FY2000 edition and
  have no affirmative / defensive split. The FY2002 file holds only tables by
  court and is not read.
- There is no count of pending asylum applications before FY2017 and none of
  pending court cases before FY2009.

Checks at extraction: every table's parts add up to its printed total; figures
printed in two tables of an edition agree; all 539 rows were found again by
word positions; pdftotext confirmed 447 on one line and, for the other 92,
every figure on the page.

## U and T visas (`tools/extract_u_t_visas.py`)

- `uscis_u_visa_petitions.csv`: petitions for U status (Form I-918, victims of
  serious crimes who helped the police) received, approved, denied and pending.
  Fiscal years 2009 to 2025, quarters from FY2013 Q1 to FY2026 Q3, and FY2026 to
  date. Three rows per period: the victims (`principal`), their family members
  (`family`) and the total as printed.
- `uscis_t_visa_petitions.csv`: the same for T status (Form I-914, victims of
  trafficking). Fiscal years 2002 to 2025 and the same quarters.
- `uscis_u_visa_bona_fide.csv`: "bona fide determinations" on pending U
  petitions, granted and found ineligible, FY2021 on. A grant gives a work
  permit and deferred action while the petitioner waits for a visa under the cap.

Yearly rows come from the newest report (FY2026 Q3). Quarterly rows come from the
last report of their own fiscal year, because a report prints quarters only for
the year it is in. `edition` and `source_file` say which.

Things to know:

- The law allows 10,000 U visas and 5,000 T visas a year, counting victims only;
  family members are outside the limit. USCIS has used all 10,000 U visas every
  year since FY2010 (approvals read 10,000 to 10,077 because of what it calls
  slight overages). The T limit has never been reached. The tool's docstring
  quotes the files that state each limit.
- These are petitions, not people admitted and not green cards.
- The newest quarter is incomplete when first printed, and the next report raises
  it: U petitions from victims in FY2026 Q1 were printed as 4,860, then 7,838,
  then 10,658. A fourth quarter is never reprinted, so FY2025 Q4 and the FY2025
  total are probably too low. Nothing is adjusted.
- USCIS restates old years: the U series in the FY2019 Q1 report, the T series in
  FY2019 Q2. `note` gives the lowest and highest figure printed for a period, and
  `editions_printing` how many reports print it.
- T visas for FY2002 to FY2007 come from a 2013 report, on the basis used before
  that restatement, and have no pending count. The family series breaks at FY2008.
- Four quarters need not add up to the yearly row, which is a later restatement.
  They do add up to the total printed in their own report.
- Pending is a count on the last day of the period. USCIS says it cannot be
  worked out from receipts and decisions, and it cannot: the gap is a few hundred
  in most years and several thousand in FY2025.
- `marks` records cells USCIS withheld (D, H) or printed as a dash; the number is
  left empty, never set to 0. The reports' key reads a dash as zero. Where a
  later report withholds a figure an earlier one printed, the figure is not copied.
- "Denied" included terminated and withdrawn petitions in reports through
  FY2021 Q4, so in the quarterly rows for FY2013 to FY2021.
- U pending for 31 March 2026 is printed in round hundreds; kept as printed.
- No report in the archive prints the U waiting list.

Checks at extraction: 60 reports held both as a spreadsheet and as a PDF agree in
all 8,904 cells; quarters add up to each report's own total; victims plus family
equal the printed total in every row kept; and the totals for FY2025, FY2026 Q3
and FY2026 to date equal the I-914 and I-918 lines of USCIS's separate all-forms
quarterly reports.

## Special immigrant juvenile petitions (`tools/extract_sij_petitions.py`)

- `uscis_sij_petitions.csv`: Form I-360 petitions for special immigrant juvenile
  status received, approved, denied and pending at the end of the period. Yearly
  rows FY2010 to FY2025 and quarterly rows FY2017 Q1 to FY2026 Q3; `period_type`
  tells them apart. From USCIS's quarterly report, 37 editions.
- `uscis_sij_petitions_by_country.csv`: petitions received by the child's country
  of birth: the ten largest countries each year FY2016 to FY2024, three groups
  (Central America, Mexico, all other) FY2012 to FY2024, and 15 countries for
  FY2014 to FY2024 together.
- `uscis_sij_pending_detail.csv`: pending petitions on the last day of each
  quarter by how long they had waited, December 2022 to June 2026.

Things to know:

- A petition approved is not a green card. Approval lets the child apply for one,
  and those green cards count against the EB-4 limit. From FY2010 to FY2024 USCIS
  approved 275,571 petitions and 88,440 juveniles received green cards
  (`green_cards_special_immigrant_juveniles.csv`). No source counts approved
  juveniles waiting for a visa apart from the rest of EB-4.
- `pending` is petitions USCIS has not decided. It is not a running balance: USCIS
  says closures and transfers are left out, so last period's pending plus received
  minus approved and denied does not give this period's.
- Yearly rows come from the newest edition. Each edition prints only its own
  year's quarters, so quarterly rows come from that year's fourth-quarter edition.
  USCIS later restated FY2017 (22,161 received against 20,914 for its quarters),
  FY2018 and FY2021; use the yearly row for totals. `note` records every period
  that editions print differently.
- Editions before FY2019 printed a much lower pending for FY2010 to FY2012 (35
  against 1,294 for FY2010). The 2013 table says that figure counts the year's
  petitions still undecided when the table was made. Those figures are not used.
- Editions to FY2021 describe `denied` as "denied, terminated, or withdrawn";
  later ones say "denied". The figures for earlier years did not change.
- No cell is withheld in any edition held. If one ever is, the number is left
  empty and the measure is named in `withheld`.
- The country figures come from one USCIS report (July 2025, Fraud Detection and
  National Security Directorate); only its counting tables are used. It prints the
  largest countries only and no yearly total. Its group sums are within 1.6% of the
  quarterly report's receipts, except FY2014 (3.5% lower).
- The first length-of-time bucket was "60 or fewer days" until December 2023 and
  is two buckets from then on. A total can differ from `pending` in the main file
  where USCIS later revised the quarter (March 2024: 14,522 then, 15,034 now).
- Nine editions (FY2019 Q3 to FY2021 Q3) exist only as PDF. Where a csv and a PDF
  of one edition both exist, all 840 figures agree.
