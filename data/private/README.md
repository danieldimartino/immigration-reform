# Files from private compilers

Everything else in this repository comes from a government agency and is in the
public domain. This folder is the exception: files a private site compiled and
offers under an open licence. Each keeps its licence and must be credited.

## permtracker/dol-processing-times.csv

Every reading of the Labor Department's processing-times page
(<https://flag.dol.gov/processingtimes>) that PERM Tracker holds: its own
readings since August 20, 2026, and earlier ones from the Internet Archive's
copies, each row naming its copy. The department overwrites the page, so
earlier readings exist only where someone kept them.

- Source: <https://permtracker.app/open-data> (file `dol-processing-times.csv`);
  a fixed copy of December 14, 2026 is at doi:10.5281/zenodo.25214477.
- Downloaded 2026-12-15, unchanged: 96,346 bytes,
  SHA-256 `4397cbffd2cc32f0f9b02841cb70478cc8029be4f425835adb427383b1d9d7bb`.
- Licence: Creative Commons Attribution-NonCommercial 4.0
  (<https://creativecommons.org/licenses/by-nc/4.0/>). The site's terms add that
  news reporting, research and teaching may use the file with credit and a link.
  The figures themselves are federal records with no copyright; the licence
  covers the compilation.
- Credit, as the site asks: Source: PERM Tracker (permtracker.app), from U.S.
  Department of State and Department of Labor records. CC BY-NC 4.0.

How it is used: `pipeline/visa_queue.py` takes from it only the months of
"average days in analyst review" that our own saved copies of the page
(`data/raw/dol_processing_times_wayback/`) lack, and the page says which
months those are. `pipeline/validate_data.py` stops the run if the two
records of the same month differ by more than a few days.

Nothing else from PERM Tracker is stored here. Its count of applications still
waiting is its own compilation, not open data: the site's terms allow quoting a
figure with a link, and the figures quoted on the Employment-based page are
typed into `config.json` (`perm_private_count`) with the date they were read.
