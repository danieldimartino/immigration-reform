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
