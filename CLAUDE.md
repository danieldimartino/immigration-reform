# Working in this repository

This is a small data site: a pipeline that refreshes a dataset on a schedule,
and a static page built from it, published to GitHub Pages. It was created from
the MI data-site template and lives in the author's own GitHub account.

## Layout

```
config.json           every setting a person edits by hand
data/history/         committed one-time extractions from PDFs: CBP's historical
                      Border Patrol figures; USCIS historical processing times
data/border_*.csv     generated — border encounters, monthly / by sector / annual
data/legal_*.csv      generated — green cards, classes, countries, regions,
                      nonimmigrant admissions, long-run annual series
data/acs_areas.csv    generated once per ACS vintage — foreign-born measures by
                      state, metro area and PUMA (committed; see acs.py)
data/microdata/       committed aggregates from IPUMS microdata (never the
                      microdata itself): group profiles, group areas, CPS trend,
                      prime-age employment by nativity and sex
data/private/         the only files not from a government agency: openly licensed
                      files from private compilers, each with its licence and credit
                      in data/private/README.md (PERM Tracker's record of the Labor
                      Department's processing-times page, CC BY-NC 4.0). A private
                      site's own figures are never stored: the few quoted on a page
                      are typed into config.json (perm_private_count) with a link
data/meta.json        generated — row counts, update date, coverage, provenance
data/raw/             gitignored scratch space for downloads
data/raw/uscis/       committed exception — the USCIS Data Library, downloaded
                      verbatim (2,022 files); never edit; see download_log.csv
data/raw/ohss_yearbook/  committed exception — every Yearbook of Immigration
                      Statistics file (1994–2024), verbatim, by edition; never edit
data/raw/<collection>/  committed exceptions — files downloaded verbatim by
                      tools/download_pages.py, one folder per source; never edit:
                      uscis_reports, ice, cbp, eoir, ohss, orr, rpc, sevis,
                      dhs_overstay, census_migration, ussc, bjs
data/raw/dol_oflc/    committed — DOL foreign labor certification disclosure files
                      under 50 MB (443 files); the 65 larger ones (6.6 GB) are
                      listed in the manifest as too_large and not stored
data/raw/bls_foreign_born/fred/  committed — BLS labor series by nativity (138),
                      one CSV per series as FRED serves it; bls.gov refuses cloud
                      machines; refreshed, not appended, by tools/download_fred.py
data/raw/bls_foreign_born/hand_saved/  committed — the 2025 foreign-born workers news
                      release, printed to PDF from bls.gov by the author; never edit
data/raw/uscis_processing_times/  committed — the two USCIS historical processing-times
                      pages, printed to PDF by the author (the site refuses cloud
                      machines); never edit
data/raw/state_visas/ committed — State Department visa data, read from travel.state.gov
                      through the author's browser (the site refuses the download
                      tool) and saved verbatim; never edit. pages/ holds every Visa
                      Bulletin page, December 2001 to December 2026 (304 pages; from October 2015 each has both
                      the Final Action Dates and Dates for Filing charts).
                      content/dam/visas/ holds 1,610 files: Report of the Visa Office
                      FY2000–FY2024, monthly immigrant and nonimmigrant issuances,
                      nonimmigrant detail, workload, refusal-rate and waiver tables,
                      PDF bulletins, and final action date histories FY1992–FY2023.
                      third_party_cis/ holds 12 annual immigrant visa waiting list
                      reports (2009-2018, 2020, 2021) as copies kept by cis.org, and
                      third_party_archive_org/ holds Report of the Visa Office scans
                      (1992-1999) from the Internet Archive: State's site
                      no longer carries either; each has its own manifest.
                      third_party_hathitrust/ holds HathiTrust's machine-read text of
                      scanned 1990s Visa Bulletins (so far October 1991 to April 1995);
                      tools/extract_visa_bulletin_scans.py reads the tables from it into
                      data/history/visa_bulletin_scan_dates.csv
                      hand_saved/ holds 18 PDFs the author saved earlier. Three
                      manifests: state_visas, state_visas_bulletin, state_visas_bulletin_files
data/raw/uscis_filing_charts/  committed — USCIS "Adjustment of Status Filing Charts"
                      pages, one per month since 2016: which bulletin chart USCIS
                      accepted for filing adjustment that month; never edit
data/history/visa_bulletin_dates.csv, uscis_filing_chart_choice.csv,
  adjustment_filing_dates.csv  committed — extracted from the two collections above
                      by tools/extract_visa_bulletin.py: every cut-off date in every
                      bulletin, the chart USCIS accepted each month, and the two
                      joined into the cut-off that governed filing for adjustment
                      (October 1991 on; October to December 2015 use the chart
                      USCIS announced then, as AILA reprinted it)
data/history/visa_final_action_history.csv  committed — State's eleven final action
                      date history PDFs (FY1992 to FY2023) read by
                      tools/extract_visa_history.py and checked against the
                      bulletins; the only source held before December 2001
data/history/uscis_petitions_awaiting_visa.csv, uscis_i140_by_year.csv,
  uscis_eb_adjustment_inventory.csv, uscis_i130_by_quarter.csv  committed — USCIS's
                      backlog reports read from data/raw/uscis by
                      tools/extract_uscis_backlog.py: approved petitions with no visa
                      available (workers only, by category and country, every report),
                      I-140 petitions by year received, pending employment-based
                      I-485s by priority-date year, and family petitions by quarter
data/history/visa_numbers_used.csv  committed — green cards counted against the
                      limits, by country and category, FY2000–2024 (Report of the
                      Visa Office, Table V), read by tools/extract_visa_numbers.py
data/history/green_cards_by_class_long.csv, green_card_dependents.csv  committed —
                      green cards by class since FY1986 and principals / spouses /
                      children by category since FY2005, read from the yearbooks in
                      data/raw/ohss_yearbook by tools/extract_lpr_classes_history.py
data/history/green_cards_special_immigrant_juveniles.csv  committed — green cards to
                      juveniles filed under EB-4 (FY1994 on), read by
                      tools/extract_sij_green_cards.py; visa_queue.long_classes() moves
                      them from work to "Other", so the work figures leave them out
data/history/green_cards_by_country_broad_class.csv  committed — yearbook Table 10
                      (FY2005 on), read by tools/extract_lpr_by_country_class.py; step 2
                      takes refugees, asylees and other classes by country from it
data/history/us_population.csv  committed — U.S. population on July 1 since 1820,
                      from Census files in data/raw/census_migration, written by
                      tools/extract_population.py; the divisor for "% of population"
data/history/nvc_waiting_list.csv  committed — State's November visa waiting list
                      (2009–2018, 2020, 2021), read by tools/extract_waiting_list.py
data/history/perm_by_year.csv, perm_by_country.csv, perm_by_education.csv  committed —
                      yearly totals from the Labor Department's PERM case files, read
                      by tools/extract_perm.py. Aggregates only: never write a case,
                      an employer name or anything that identifies a person
data/history/perm_by_month.csv, perm_pending_reported.csv  committed — PERM applications
                      received, decided and still waiting each month, with the median
                      days to approval (tools/extract_perm_monthly.py), and the pending
                      counts the department printed, typed in and checked against the
                      PDFs by tools/extract_perm_pending_reported.py. Aggregates only
data/history/prevailing_wage_by_year.csv  committed — prevailing wage determinations
                      for PERM by fiscal year and the days each took;
                      tools/extract_prevailing_wage.py. Aggregates only, as above
data/raw/cbo/         committed — 9 CBO files saved through a browser (cbo.gov
                      refuses the download tool): The Demographic Outlook: 2026 to
                      2056 with its figure data, and every edition of the
                      Demographic Projections (2021–2026); never edit. The author
                      chose these; no other CBO files are wanted
data/catalog/         one manifest per download: URL, status, size, SHA-256
pipeline/fetch.py     step 1 — download CBP CSVs and OHSS Excel workbooks
pipeline/transform.py step 2 — clean and shape it (most work happens here)
pipeline/ohss.py      reader for the OHSS workbook layout, used by step 2
pipeline/acs.py       ACS tables, rows and measures for the map, used by steps 1–4
pipeline/validate_data.py  step 3 — refuse to publish something broken
pipeline/build_site.py     step 4 — render templates/ into site/
pipeline/visa_queue.py     the green-card line estimate and the data for the Start here,
                      Family, Employment-based, Green card backlog and Reform options
                      pages, used by step 4; reads data/history and the limits in
                      config.json (visa_limits)
pipeline/categories.py     which green-card class counts as family, employment,
                      humanitarian or other, and the data for the Humanitarian and
                      Other immigration pages; juveniles and the Cuban Adjustment Act
                      are moved here, never in the CSVs. `class_groups` in config.json
                      moves a class to another group
templates/base.html   shared frame, styles, nav and footer — EDIT THESE
templates/_lib.js     shared chart and table code
templates/index.html  the legal-immigration page
templates/border.html the border-encounters page
templates/map.html    the immigrant map (Leaflet + Census TIGERweb boundaries)
templates/groups.html immigrant profiles by country of birth
templates/guide.html  "Start here": how legal immigration works, in plain language;
                      its word list is the glossary block of config.json
templates/family.html "Family": who can sponsor a relative, green cards through
                      family, where they were born, and the family backlog
templates/employment.html  "Employment-based": green cards through work, how
                      the caps work, share of all immigration, steps and processing
                      times, labor certification, backlog, petitions, pending cases.
                      Special immigrant juveniles are never counted here
templates/humanitarian.html  "Humanitarian": refugees, asylum, the Cuban Adjustment
                      Act, special immigrant juveniles, U and T visas, wartime allies
templates/other.html  "Other immigration": the diversity lottery and the small
                      classes that are not family, employment or humanitarian
templates/waits.html  "Green card backlog": family and work lines side by side,
                      projected years to clear each line (people in line ÷ green cards
                      a year), State's waiting list, and the look-back chart of
                      cut-off dates
templates/reform.html "Reform options": the options of the author's fiscal-impact
                      report (data/reform/, transcribed with page citations) and the
                      backlog estimate under different rules; new options belong
                      here, not on waits.html
templates/work.html   "Immigrant workforce": prime-age employment by nativity and
                      sex (CPS microdata) first, then the BLS series for all ages
templates/library.html USCIS processing times and a searchable index of every archived file
tools/extract_microdata.py  one-time aggregation of the OneDrive microdata
tools/extract_cbp_history.py  one-time PDF extraction (not part of the daily run)
tools/extract_uscis_processing_times.py  same, for the printed USCIS pages
tools/extract_visa_bulletin.py  one-time extraction of Visa Bulletin cut-off dates and
                      USCIS chart choices into data/history (stdlib only)
tools/extract_visa_history.py  same, for State's final action date history PDFs
                      (needs pdfplumber); run it before extract_visa_bulletin.py
tools/extract_uscis_backlog.py  one-time reader of USCIS's backlog workbooks (see above)
tools/extract_visa_numbers.py  same, for Report of the Visa Office Table V (needs pdfplumber)
tools/extract_lpr_classes_history.py  same, for the yearbooks' class-of-admission tables
tools/extract_sij_green_cards.py  same, for the juvenile lines of those tables
tools/extract_lpr_by_country_class.py  same, for yearbook Table 10 (country by broad class)
tools/extract_population.py  U.S. population by year from the archived Census files
tools/extract_perm_monthly.py, extract_prevailing_wage.py  monthly PERM counts and
                      prevailing wage times from the Labor Department's case files
tools/extract_perm_pending_reported.py  pending PERM counts as the department printed
                      them (needs pdfplumber)
tools/extract_waiting_list.py  same, for State's visa waiting-list reports (needs pdfplumber)
tools/extract_perm.py  same, for the PERM workbooks; those over 50 MB are read from the
                      author's OneDrive copy (Immigration Data Project/dol_oflc)
tools/download_uscis.py  one-time download of the manifest into data/raw/uscis
tools/download_ohss_yearbook.py  lists and downloads the Yearbook files into data/raw/ohss_yearbook
tools/download_pages.py  same for every data/raw/<collection> folder above
tools/download_fred.py  downloads the BLS nativity series from FRED
site/                 generated output — DO NOT EDIT BY HAND
```

Run everything with `python pipeline/run_update.py`.

## The data

Two official sources, both public domain. DHS's Office of Homeland Security
Statistics (OHSS) publishes the Yearbook of Immigration Statistics and the
green-cards-by-country workbook as Excel files whose names carry a publication
date, so `fetch.py` finds them by reading the pages that list them, newest
edition first. CBP's Nationwide Encounters CSVs work the same way. CBP's
pre-FY2020 Border Patrol figures exist only as PDFs; they were extracted once
into `data/history/` and are not refetched.

Title 42 expulsions are excluded everywhere (config `exclude_encounter_types`).
DHS rounds every cell to the nearest 10, so validation allows 5 per cell summed.

The map uses the Census Bureau's ACS 5-year summary file: public files, no API
key. They are large and change once a year, so `fetch.py` downloads them only
when `acs.vintage` in config.json is newer than the vintage in
`data/acs_areas.csv`, or when that file lacks a column that `acs.py` defines
(a measure was added); otherwise the committed file stands. `transform.py`
checks the table-shells file so a re-numbered row stops the run. To move to a
new vintage, change `acs.vintage` and run the pipeline; to add a measure, add
its table lines and its entry to `acs.py` and run the pipeline.

IPUMS microdata (`*.dta`, several GB) lives in the author's OneDrive under
`Data/Census/` and is git-ignored. `tools/extract_microdata.py` reads it
locally and writes `data/microdata/*.csv`; rerun it when a new extract
arrives. Never commit microdata or anything that identifies a respondent.

## Conventions

- **Never edit `site/`.** It is regenerated on every run and your changes will
  be silently overwritten. Change `templates/index.html` instead.
- **Keep the four pipeline steps separate.** Fetching, transforming,
  validating, and rendering stay in their own files. Do not collapse them.
- **`config.json` is the only file a non-technical person should need to open.**
  If a new setting would be useful to them, add it there rather than hardcoding
  it in a script.
- **Add a validation check whenever you find a new way the data can be wrong.**
  A failing pipeline that keeps yesterday's good site is the desired behavior.
- Prefer stdlib and the four libraries already in `requirements.txt`. Ask
  before adding a dependency.

## Rules that are not negotiable

- **Never commit secrets.** API keys go in repository secrets and are read from
  the environment. If you find a key in a file, stop and say so.
- **Never put internal MI data in this repository.** No CRM exports, no donor
  records, no licensed or purchased datasets, nothing from Virtuous, Snowflake,
  or Piano. This repository is public and sits on a personal account, so there
  is no second pair of eyes. Published data must be public data the author is
  permitted to redistribute. If you are unsure about a file, stop and ask.
- **Never remove the provenance footer** — last updated, source, method note,
  CSV download. If the numbers are shown, their origin is shown with them.
- **Do not weaken `validate_data.py` to make a run pass.** If validation fails,
  the data or the transform is wrong. Fix that.

## Before the site is shared

Run `/publish` — see `.claude/commands/publish.md`.
