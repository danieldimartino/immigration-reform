"""Download every file linked from a set of official statistics pages.

Usage:  python tools/download_pages.py COLLECTION [--dry-run [--sizes]]
                [--manifest FILE] [--out FILE] [--max-mb N] [--raw DIR]

COLLECTION is one of the names in COLLECTIONS below. The tool reads the
collection's start pages, follows the links that match its "follow" pattern
(same site only, to a fixed depth), and collects every PDF, workbook, CSV and
zip those pages link. It saves each file verbatim to
data/raw/<collection>/<path on the site>, appends a status line per file to
data/raw/<collection>/download_log.csv, and writes the list, with each file's
status, size and SHA-256, to data/catalog/<collection>_manifest_<today>.csv.

A file larger than the collection's "max_mb" is listed with its size and the
status too_large but not stored: GitHub refuses files of 100 MB or more, and
the repository is not the place for multi-gigabyte case files.

--max-mb N overrides that cap and --raw DIR saves under DIR/<collection>
instead of data/raw, which is how the large files are fetched to a place
outside git. --manifest FILE skips reading the pages and downloads the files a
manifest already lists. --dry-run lists without downloading (--sizes also asks each
file's size); --out FILE writes the list somewhere else. Safe to re-run: it
skips files already present. The files are U.S. government publications in
the public domain; never edit them.
"""
import csv, os, re, sys, time, glob, hashlib, pathlib, datetime, urllib.parse
from html.parser import HTMLParser

import requests

ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
CATALOG = ROOT / "data" / "catalog"
# Same identification as pipeline/fetch.py.
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; public-data-site; +https://github.com)"}
# BLS asks automated clients to say who they are. Set DOWNLOAD_CONTACT_EMAIL in
# the environment to add an address; never write one into this file.
if os.environ.get("DOWNLOAD_CONTACT_EMAIL"):
    HEADERS["User-Agent"] += " contact: " + os.environ["DOWNLOAD_CONTACT_EMAIL"]
DELAY = 0.5                     # seconds between requests; be polite
RETRIES = 3
MAX_MB = 95                     # GitHub refuses files of 100 MB or more
FILE = re.compile(r"\.(pdf|xlsx?|xlsm|csv|zip|docx?|pptx?|json|txt)$", re.I)
ZIP, OLE = (b"PK",), (b"\xd0\xcf\x11\xe0", b"PK")
DOC = OLE + (b"{\\rtf",)         # some old .doc files are really RTF
SIGNATURES = {"pdf": (b"%PDF",), "zip": ZIP, "xlsx": ZIP, "xlsm": ZIP, "docx": ZIP,
              "pptx": ZIP, "xls": OLE, "doc": DOC,
              "ppt": OLE}
FIELDS = ["title", "url", "filename", "ext", "local_path", "source_page",
          "pages_linking", "status", "size_bytes", "sha256"]
CONTENT_TYPES = {"application/pdf": "pdf", "text/csv": "csv", "application/zip": "zip",
                 "application/vnd.ms-excel": "xls",
                 "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": "xlsx"}

COLLECTIONS = {
    # USCIS Reports and Studies. The Immigration and Citizenship Data library
    # under it is already held in data/raw/uscis, so its listing pages are not
    # read again and files in that manifest are left out.
    "uscis_reports": {
        "site": "https://www.uscis.gov",
        "start": ["/tools/reports-and-studies"],
        # The employer data hubs keep their export files on /archive pages.
        "follow": r"^/tools/reports-and-studies/|^/archive/h-(1b|2a|2b)-employer-data-hub-files",
        "skip_pages": r"^/tools/reports-and-studies/immigration-and-citizenship-data",
        "depth": 3,
        "already_held": "uscis_data_library_manifest_*.csv",
    },
    # ICE statistics: the annual and year-in-review reports the statistics page
    # links, and the detention statistics workbooks.
    "ice": {
        "site": "https://www.ice.gov",
        "aliases": ["https://ice.gov"],
        "start": ["/statistics", "/detain/detention-management"],
        "follow": (r"^/information-library/annual-report|^/removal-statistics/\d{4}"
                   r"|^/features/(\d{4}-year-review|2016-year-in-review|HSI-\d{4})"),
        "depth": 1,
    },
    # CBP Stats and Summaries, with the Public Data Portal's document pages.
    "cbp": {
        "site": "https://www.cbp.gov",
        "start": ["/newsroom/stats"],
        "follow": r"^/newsroom/stats/|^/document/stats/",
        "depth": 3,
    },
    # EOIR (immigration courts): workload and adjudication statistics and the
    # statistics yearbooks. Its links end in /dl, not in a file name.
    "eoir": {
        "site": "https://www.justice.gov",
        "start": ["/eoir/workload-and-adjudication-statistics", "/eoir/statistics-and-reports"],
        "follow": r"^/eoir/(statistical-year-book|statspub/)",
        "depth": 2,
        "file_pattern": r"^/eoir/(media|page/file|file)/\d+/(dl|download)$",
        "file_filter": r"^/eoir/|^/sites/default/files/eoir/",
    },
    # Department of Labor, Office of Foreign Labor Certification: case-level
    # PERM, LCA (H-1B), H-2A, H-2B, CW-1 and prevailing wage disclosure data.
    "dol_oflc": {
        "site": "https://www.dol.gov",
        "start": ["/agencies/eta/foreign-labor/performance"],
        "follow": r"^$",
        "depth": 0,
        "file_filter": r"(?i)/oflc/|/media/[^?#]*(PERM|PW)_Disclosure",
        "max_mb": 50,
    },
    # HHS Office of Refugee Resettlement: unaccompanied children and refugee
    # data. Several series exist only as tables on the page, so those pages
    # are kept too.
    "orr": {
        "site": "https://acf.gov",
        "start": ["/orr/research-data", "/orr/about/ucs/facts-and-data"],
        "follow": r"^/orr/(research-data|data|uac)/",
        "depth": 3,
        "file_filter": r"(?i)/orr/",
        "keep_pages": r"^/orr/(about/ucs/facts-and-data|research-data/uac|data/|uac/)",
    },
    # State Department Refugee Processing Center: admissions and arrivals.
    "rpc": {
        "site": "https://www.rpc.state.gov",
        "start": ["/admissions-and-arrivals/", "/archives/"],
        "follow": r"^/(admissions-and-arrivals|archives)",
        "depth": 2,
    },
    # Everything else OHSS publishes on immigration: monthly enforcement and
    # legal-process tables, population estimates, flow reports, state data.
    # The Yearbook is already held in data/raw/ohss_yearbook.
    "ohss": {
        "site": "https://ohss.dhs.gov",
        "start": ["/topics/immigration", "/khsm"],
        "follow": r"^/topics/immigration/|^/khsm/",
        "skip_pages": r"^/topics/immigration/yearbook",
        "depth": 4,
        "already_held": "ohss_yearbook_manifest_*.csv",
    },
    # Census Bureau: 2023 national projections (with the high, low and zero
    # immigration scenarios) and the population estimates totals, whose
    # components of change include net international migration.
    "census_migration": {
        "site": "https://www2.census.gov",
        "start": ["/programs-surveys/popproj/datasets/2023/2023-popproj/",
                  "/programs-surveys/popest/datasets/"],
        "follow": (r"^/programs-surveys/popest/datasets/(2000-2010|2010-2019|2010-2020|2020-20\d\d)/"
                   r"((national|state|counties)/(totals/)?)?$"),
        "depth": 3,
    },
    # SEVIS by the Numbers: international students by country, field, school.
    "sevis": {
        "site": "https://www.dhs.gov",
        "start": ["/hsi/sevp/sevis-by-the-numbers"],
        "follow": r"^$",
        "depth": 0,
        "file_sites": ["https://www.ice.gov"],
        "file_filter": r"^/doclib/sevis/btn/",
    },
    # DHS Entry/Exit Overstay Reports.
    "dhs_overstay": {
        "site": "https://www.dhs.gov",
        "start": ["/publication/entryexit-overstay-report"],
        "follow": r"^$",
        "depth": 0,
        "file_filter": r"(?i)overstay",
    },
    # U.S. Sentencing Commission: immigration offence Quick Facts and reports.
    "ussc": {
        "site": "https://www.ussc.gov",
        "start": ["/research/quick-facts/illegal-reentry", "/research/quick-facts/alien-smuggling",
                  "/topic/immigration"],
        "follow": r"^/research/(quick-facts/(illegal-reentry|alien-smuggling)|research-reports/[^/]*(immigra|reentry|alien)[^/]*$)",
        "depth": 1,
        "file_filter": r"(?i)research-and-publications/.*(immigra|reentry|smuggl|alien|non-?citizen)",
    },
    # State Department visa statistics: Report of the Visa Office, monthly
    # immigrant and nonimmigrant issuances, waiting list, and the Visa Bulletin
    # (kept as pages). The site refuses this tool from cloud machines and from
    # the author's own computer (403, Cloudflare challenge), so these patterns
    # are untested. On 2026-12-08 the collection was instead read through the
    # author's browser: see the three state_visas manifests in data/catalog.
    "state_visas": {
        "site": "https://travel.state.gov",
        "start": ["/content/travel/en/legal/visa-law0/visa-statistics.html",
                  "/content/travel/en/legal/visa-law0/visa-bulletin.html"],
        "follow": r"^/content/travel/en/legal/visa-law0/(visa-statistics|visa-bulletin)/",
        "depth": 4,
        "file_filter": r"(?i)^/content/dam/visas/",
        "keep_pages": r"/visa-bulletin/\d{4}/visa-bulletin-for-",
    },
    # CBO publications on immigration. The site refuses this tool from cloud
    # machines and, on 2026-12-07, from the author's own computer too (403,
    # DataDome challenge), so these patterns are untested. The 9 files in
    # data/raw/cbo were saved through a browser and listed by hand in
    # data/catalog/cbo_manifest_2026-12-07.csv. The author wants no other
    # CBO files, so this collection is not meant to be run.
    "cbo": {
        "site": "https://www.cbo.gov",
        "start": ["/topics/immigration"],
        "follow": r"^/topics/immigration$|^/publication/\d+$",
        "depth": 2,
        "file_filter": r"^/system/files/",
    },
    # BLS: Labor Force Characteristics of Foreign-born Workers, the current
    # release and its archive. The tables are web pages, so they are kept.
    # BLS refuses clients that give no contact address (see HEADERS above).
    "bls_foreign_born": {
        "site": "https://www.bls.gov",
        "start": ["/news.release/forbrn.toc.htm", "/bls/news-release/forbrn.htm"],
        "follow": r"^/news\.release/(forbrn\.(nr0|t\d+)\.htm|archives/forbrn_\d+\.htm)$",
        "depth": 1,
        "file_filter": r"forbrn",
        "keep_pages": r"^/news\.release/(forbrn\.|archives/forbrn_)",
    },
    # USCIS historical national median processing times, by form and fiscal
    # year. The figures are tables on the page, so the pages are kept. The
    # site refuses cloud machines; run this from a personal computer. Not yet
    # run against the live site.
    "uscis_processing_times": {
        "site": "https://egov.uscis.gov",
        "start": ["/processing-times/historic-pt"],
        "follow": r"^/processing-times/histor",
        "depth": 1,
        "keep_pages": r"^/processing-times/histor",
    },
    # USCIS "Adjustment of Status Filing Charts from the Visa Bulletin": for
    # each month since October 2015, whether USCIS accepts adjustment
    # applications under the bulletin's Dates for Filing chart or its Final
    # Action Dates chart. The answer is text on the page, one page per month,
    # so the pages are kept. Read with the bulletins in data/raw/state_visas.
    "uscis_filing_charts": {
        "site": "https://www.uscis.gov",
        "aliases": ["https://edit.uscis.gov"],      # one month is linked through the editing host
        "start": ["/green-card/green-card-processes-and-procedures/visa-availability-priority-dates/"
                  "adjustment-of-status-filing-charts-from-the-visa-bulletin"],
        "follow": r"^/green-card/green-card-processes-and-procedures/visa-availability-priority-dates/when-to-file-",
        "depth": 1,
        "file_filter": r"^$",
        "keep_pages": r"/visa-availability-priority-dates/(adjustment-of-status-filing-charts|when-to-file-)",
        "local_strip": r"^green-card/green-card-processes-and-procedures/visa-availability-priority-dates/",
    },
    # Bureau of Justice Statistics: immigration in the federal justice system.
    "bjs": {
        "site": "https://bjs.ojp.gov",
        "start": ["/library/publications/immigration-citizenship-and-federal-justice-system-1998-2018",
                  "/library/publications/immigration-offenders-federal-justice-system-2010",
                  "/library/publications/noncitizens-federal-criminal-justice-system-1984-94"],
        "follow": r"^$",
        "depth": 0,
        "file_filter": r"^/content/pub/",
    },
}


class Links(HTMLParser):
    """Every <a href> in a page with its visible text."""

    def __init__(self):
        super().__init__()
        self.links, self._href, self._text = [], None, []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            if self._href is not None:          # previous link was never closed
                self.handle_endtag("a")
            self._href, self._text = dict(attrs).get("href"), []

    def handle_data(self, data):
        if self._href is not None:
            self._text.append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self._href is not None:
            self.links.append((self._href, " ".join("".join(self._text).split())))
            self._href = None


def get(url, stream=False):
    for attempt in range(1, RETRIES + 1):
        try:
            r = requests.get(url, headers=HEADERS, timeout=180, stream=stream)
            if r.status_code in (403, 404, 410):
                return r
            r.raise_for_status()
            return r
        except requests.RequestException as e:
            err = e
            time.sleep(2 * attempt)
    return err


def read_page(url):
    """(links, html) for a page, links as (absolute url, text); (None, "") if it did not load."""
    r = get(url)
    time.sleep(DELAY)
    if not isinstance(r, requests.Response) or r.status_code != 200:
        print(f"  page not read ({getattr(r, 'status_code', r)}): {url}", flush=True)
        return None, ""
    parser = Links()
    parser.feed(r.text)
    out = []
    for href, text in parser.links:
        if href and not href.startswith(("#", "mailto:", "tel:", "javascript:")):
            out.append((urllib.parse.urljoin(r.url, href.strip()).split("#")[0], text))
    return out, r.text


def local_path(url_path):
    """Where a file is kept: its path on the site, with URL-encoding undone."""
    path = url_path
    for _ in range(2):
        path = urllib.parse.unquote(path)
    path = re.sub(r"^/(sites/default/files|system/files)/", "/", path)
    parts = [re.sub(r"[\s,]+", "_", p.strip()) for p in path.split("/") if p not in ("", ".", "..")]
    return "/".join(parts)


def crawl(c):
    """One row per distinct file URL, in the order the pages list them."""
    site = c["site"]
    file_sites = [site] + c.get("file_sites", [])
    follow = re.compile(c["follow"])
    opt = lambda k: re.compile(c[k]) if c.get(k) else None
    skip, pattern, wanted, keep = opt("skip_pages"), opt("file_pattern"), opt("file_filter"), opt("keep_pages")
    held = set()
    for m in glob.glob(str(CATALOG / c.get("already_held", "-"))):
        with open(m, encoding="utf-8-sig", newline="") as f:
            held |= {r["url"] for r in csv.DictReader(f)}
    queue = [(p, 0) for p in c["start"]]
    seen_pages, files, n_held = set(c["start"]), {}, set()
    while queue:
        page, depth = queue.pop(0)
        links, _ = read_page(site + page)
        if links is None:
            continue
        if keep and keep.search(page):
            files[site + page] = {"title": "(page) " + page, "page": site + page,
                                  "pages": {page}, "html": True}
        for url, text in links:
            for alias in c.get("aliases", []):
                if url.startswith(alias + "/"):
                    url = site + url[len(alias):]
            parts = urllib.parse.urlsplit(url)
            origin = f"{parts.scheme}://{parts.netloc}"
            named = bool(FILE.search(parts.path))
            if origin in file_sites and (named or (pattern and pattern.search(parts.path))):
                if wanted and not wanted.search(parts.path):
                    continue
                url = requests.utils.requote_uri(origin + parts.path)
                if url in held:
                    n_held.add(url)
                    continue
                rec = files.setdefault(url, {"title": text, "page": site + page, "pages": set(),
                                             "named": named})
                rec["title"] = rec["title"] or text
                rec["pages"].add(page)
            elif origin == site and depth < c["depth"] and follow.search(parts.path) \
                    and not (skip and skip.search(parts.path)):
                # Listings are paged with ?page=N; other query strings are filters.
                q = urllib.parse.parse_qs(parts.query)
                nxt = parts.path + (f"?page={q['page'][0]}" if q.get("page") else "")
                if nxt not in seen_pages:
                    seen_pages.add(nxt)
                    queue.append((nxt, depth + 1))
        print(f"read {page}  ({len(seen_pages)} pages known, {len(files)} files)", flush=True)
    rows = []
    for url, rec in files.items():
        url_path = urllib.parse.urlsplit(url).path
        if rec.get("html"):
            # "local_strip" drops a long common folder so paths fit Windows' 260 characters.
            short = re.sub(c.get("local_strip", "^$"), "", local_path(url_path))
            path = "pages/" + (short or "index") + ".html"
        elif rec["named"]:
            path = local_path(url_path)
        else:                       # named by the server when it is downloaded
            path = local_path(re.sub(r"/(dl|download)$", "", url_path)) + "/"
        name = path.rsplit("/", 1)[-1]
        rows.append({"title": rec["title"], "url": url, "filename": name,
                     "ext": name.rsplit(".", 1)[-1].lower() if name else "", "local_path": path,
                     "source_page": rec["page"], "pages_linking": len(rec["pages"]),
                     "status": "", "size_bytes": "", "sha256": ""})
    paths = [r["local_path"].lower() for r in rows]
    clash = sorted({p for p in paths if paths.count(p) > 1})
    if clash:
        raise SystemExit(f"FAIL: two files would be saved to the same path: {clash}")
    if n_held:
        print(f"{len(n_held)} linked files are already held in data/raw and were left out")
    return rows


def served_name(r, url):
    """The file name the server gives for a link that does not end in one."""
    cd = r.headers.get("content-disposition", "")
    m = re.search(r"filename\*=(?:UTF-8\'\')?([^;]+)", cd, re.I) or re.search(r'filename="?([^";]+)"?', cd, re.I)
    name = urllib.parse.unquote(m[1]).strip() if m else ""
    name = re.sub(r"[\s,]+", "_", re.sub(r'[\\/:*?"<>|]', "", name))
    if not FILE.search(name):
        ext = CONTENT_TYPES.get(r.headers.get("content-type", "").split(";")[0].strip().lower())
        if not ext:
            return ""
        name = (name or "file") + "." + ext
    return name


def fetch(url, row, out, cap):
    """Download one file; returns (status, bytes) and fills in a served name."""
    r = get(url, stream=True)
    if not isinstance(r, requests.Response):
        return type(r).__name__, 0
    with r:
        if r.status_code != 200:
            return f"http_{r.status_code}", 0
        if int(r.headers.get("content-length") or 0) > cap:
            return "too_large", int(r.headers["content-length"])
        if not row["filename"]:
            name = served_name(r, url)
            if not name:
                return "no_file_name", 0
            row["filename"], row["ext"] = name, name.rsplit(".", 1)[-1].lower()
            row["local_path"] += name
        chunks, n = [], 0
        for chunk in r.iter_content(1 << 20):
            chunks.append(chunk)
            n += len(chunk)
            if n > cap:
                return "too_large", n
    data = b"".join(chunks)
    ext = row["ext"]
    if ext != "html" and data[:300].lower().lstrip().startswith((b"<!doctype html", b"<html")):
        return "blocked_or_html", len(data)       # got a web page, not the file
    if not data.startswith(SIGNATURES.get(ext, (b"",))):
        return "bad_signature", len(data)
    dest = out / row["local_path"]
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    tmp.write_bytes(data)
    tmp.replace(dest)
    return "ok", len(data)


def present(row, out):
    """The file already on disk for a row, if any (fills in a served name)."""
    dest = out / row["local_path"]
    if not row["filename"]:
        found = sorted(p for p in dest.glob("*") if p.is_file() and p.suffix != ".part") \
            if dest.is_dir() else []
        if not found:
            return None
        dest = found[0]
        row["filename"], row["ext"] = dest.name, dest.suffix.lstrip(".").lower()
        row["local_path"] += dest.name
    return dest if dest.is_file() and dest.stat().st_size > 0 else None


def main():
    args = sys.argv[1:]
    if not args or args[0] not in COLLECTIONS:
        sys.exit(__doc__)
    name, dry = args[0], "--dry-run" in args
    value = lambda flag: args[args.index(flag) + 1] if flag in args else None
    cap = int(value("--max-mb") or COLLECTIONS[name].get("max_mb", MAX_MB)) * 1024 * 1024
    if "--manifest" in args:
        with open(args[args.index("--manifest") + 1], encoding="utf-8-sig", newline="") as f:
            rows = list(csv.DictReader(f))
        for r in rows:              # a served name is worked out again from disk
            if r["filename"] and r["local_path"].endswith("/" + r["filename"]) and r.get("status") != "ok" \
                    and not FILE.search(urllib.parse.urlsplit(r["url"]).path) and r["ext"] != "html":
                r["local_path"] = r["local_path"][:-len(r["filename"])]
                r["filename"] = r["ext"] = ""
    else:
        rows = crawl(COLLECTIONS[name])
    out = pathlib.Path(value("--raw")) / name if value("--raw") else RAW / name
    counts = {}
    if not dry:
        out.mkdir(parents=True, exist_ok=True)
    log_file = open(out / "download_log.csv", "a", encoding="utf-8", newline="") if not dry else None
    for i, r in enumerate(rows, 1):
        dest = present(r, out)
        if dest:
            status, n = "skipped_exists", dest.stat().st_size
        elif dry:
            status, n = "dry_run", 0
            if "--sizes" in args:
                h = requests.head(r["url"], headers=HEADERS, timeout=60, allow_redirects=True)
                r["size_bytes"] = h.headers.get("content-length", "")
                time.sleep(0.1)
        else:
            status, n = fetch(r["url"], r, out, cap)
            time.sleep(DELAY)
        counts[status] = counts.get(status, 0) + 1
        if log_file:
            csv.writer(log_file).writerow(
                [time.strftime("%Y-%m-%dT%H:%M:%S"), status, n, r["url"], r["local_path"]])
            log_file.flush()
        dest = present(r, out)
        if dest:
            data = dest.read_bytes()
            r["status"], r["size_bytes"], r["sha256"] = "ok", len(data), hashlib.sha256(data).hexdigest()
        elif not dry:
            r["status"], r["size_bytes"] = status, n or ""
        if i % 50 == 0 or status not in ("ok", "skipped_exists", "dry_run"):
            print(f"[{i}/{len(rows)}] {status:16} {r['local_path']}", flush=True)
    if log_file:
        log_file.close()
    manifest = CATALOG / f"{name}_manifest_{datetime.date.today().isoformat()}.csv"
    if "--out" in args:
        manifest = pathlib.Path(args[args.index("--out") + 1])
    elif dry:
        manifest = None             # a listing without sizes is not a manifest
    if manifest:
        manifest.parent.mkdir(parents=True, exist_ok=True)
        with open(manifest, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
            w.writeheader()
            w.writerows(rows)
        print("Manifest:", manifest)
    print("Done:", counts)
    if any(k not in ("ok", "skipped_exists", "dry_run", "too_large") for k in counts):
        sys.exit(1)


if __name__ == "__main__":
    main()
