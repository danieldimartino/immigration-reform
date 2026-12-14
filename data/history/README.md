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

These files feed the Start here, Through work and Green card waits pages. Each was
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
  withdrawn); the file is kept as published.
- The FY2020 workbook carries a leftover three-column working sheet, which is
  not read. The FY2025 workbook has no country or education column.
- The time measured is filing to decision. It leaves out the months an employer
  spends on recruitment and the prevailing wage determination before filing.
- Workbooks over 50 MB are not in the repository; the tool reads them from the
  author's OneDrive copy and checks each against the size in the manifest.
