"""Download every file linked from a set of official statistics pages.

Usage:  python tools/download_pages.py COLLECTION [--dry-run] [--manifest FILE] [--out FILE]

COLLECTION is one of the names in COLLECTIONS below (uscis_reports, ice, cbp).
The tool reads the collection's start pages, follows the links that match its
"follow" pattern (same site only, to a fixed depth), and collects every PDF,
workbook, CSV and zip those pages link. It saves each file verbatim to
data/raw/<collection>/<path on the site>, appends a status line per file to
data/raw/<collection>/download_log.csv, and writes the list, with each file's
size and SHA-256, to data/catalog/<collection>_manifest_<today>.csv.

--manifest FILE skips reading the pages and downloads the files a manifest
already lists. --dry-run lists without downloading; --out FILE writes the list
somewhere else. Safe to re-run: it skips files already present. The files are U.S. government publications in the
public domain; never edit them.
"""
import csv, re, sys, time, glob, hashlib, pathlib, datetime, urllib.parse
from html.parser import HTMLParser

import requests

ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
CATALOG = ROOT / "data" / "catalog"
# Same identification as pipeline/fetch.py.
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; public-data-site; +https://github.com)"}
DELAY = 0.5                     # seconds between requests; be polite
RETRIES = 3
MAX_BYTES = 95 * 1024 * 1024    # GitHub refuses files of 100 MB or more
FILE = re.compile(r"\.(pdf|xlsx?|xlsm|csv|zip|docx?|pptx?|json|txt)$", re.I)
ZIP, OLE = (b"PK",), (b"\xd0\xcf\x11\xe0", b"PK")
SIGNATURES = {"pdf": (b"%PDF",), "zip": ZIP, "xlsx": ZIP, "xlsm": ZIP, "docx": ZIP,
              "pptx": ZIP, "xls": OLE, "doc": OLE, "ppt": OLE}
FIELDS = ["title", "url", "filename", "ext", "local_path", "source_page",
          "pages_linking", "size_bytes", "sha256"]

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


def page_links(url):
    """(absolute url, text) for each link on a page; None if it did not load."""
    r = get(url)
    time.sleep(DELAY)
    if not isinstance(r, requests.Response) or r.status_code != 200:
        print(f"  page not read ({getattr(r, 'status_code', r)}): {url}", flush=True)
        return None
    parser = Links()
    parser.feed(r.text)
    out = []
    for href, text in parser.links:
        if href and not href.startswith(("#", "mailto:", "tel:", "javascript:")):
            out.append((urllib.parse.urljoin(url, href.strip()).split("#")[0], text))
    return out


def local_path(url_path):
    """Where a file is kept: its path on the site, with URL-encoding undone."""
    path = url_path
    for _ in range(2):
        path = urllib.parse.unquote(path)
    path = re.sub(r"^/(sites/default/files|system/files)/", "/", path)
    parts = [re.sub(r"\s+", "_", p.strip()) for p in path.split("/") if p not in ("", ".", "..")]
    return "/".join(parts)


def crawl(c):
    """One row per distinct file URL, in the order the pages list them."""
    site = c["site"]
    follow = re.compile(c["follow"])
    skip = re.compile(c["skip_pages"]) if c.get("skip_pages") else None
    held = set()
    for m in glob.glob(str(CATALOG / c.get("already_held", "-"))):
        with open(m, encoding="utf-8-sig", newline="") as f:
            held |= {r["url"] for r in csv.DictReader(f)}
    queue = [(p, 0) for p in c["start"]]
    seen_pages, files, n_held = set(c["start"]), {}, set()
    while queue:
        page, depth = queue.pop(0)
        links = page_links(site + page)
        if links is None:
            continue
        for url, text in links:
            for alias in c.get("aliases", []):
                if url.startswith(alias + "/"):
                    url = site + url[len(alias):]
            parts = urllib.parse.urlsplit(url)
            if f"{parts.scheme}://{parts.netloc}" != site:
                continue
            if FILE.search(parts.path):
                url = site + parts.path
                if url in held:
                    n_held.add(url)
                    continue
                rec = files.setdefault(url, {"title": text, "page": site + page, "pages": set()})
                rec["title"] = rec["title"] or text
                rec["pages"].add(page)
            elif depth < c["depth"] and follow.search(parts.path) \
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
        path = local_path(urllib.parse.urlsplit(url).path)
        rows.append({"title": rec["title"], "url": url, "filename": path.rsplit("/", 1)[-1],
                     "ext": path.rsplit(".", 1)[-1].lower(), "local_path": path,
                     "source_page": rec["page"], "pages_linking": len(rec["pages"]),
                     "size_bytes": "", "sha256": ""})
    paths = [r["local_path"].lower() for r in rows]
    clash = sorted({p for p in paths if paths.count(p) > 1})
    if clash:
        raise SystemExit(f"FAIL: two files would be saved to the same path: {clash}")
    if n_held:
        print(f"{len(n_held)} linked files are already held in data/raw and were left out")
    return rows


def fetch(url, dest, ext):
    r = get(url, stream=True)
    if not isinstance(r, requests.Response):
        return type(r).__name__, 0
    with r:
        if r.status_code != 200:
            return f"http_{r.status_code}", 0
        if int(r.headers.get("content-length") or 0) > MAX_BYTES:
            return "too_large", int(r.headers["content-length"])
        data = b""
        for chunk in r.iter_content(1 << 20):
            data += chunk
            if len(data) > MAX_BYTES:
                return "too_large", len(data)
    if data[:300].lower().lstrip().startswith((b"<!doctype html", b"<html")):
        return "blocked_or_html", len(data)       # got a web page, not the file
    if not data.startswith(SIGNATURES.get(ext, (b"",))):
        return "bad_signature", len(data)
    tmp = dest.with_suffix(dest.suffix + ".part")
    tmp.write_bytes(data)
    tmp.replace(dest)
    return "ok", len(data)


def main():
    args = sys.argv[1:]
    if not args or args[0] not in COLLECTIONS:
        sys.exit(__doc__)
    name, dry = args[0], "--dry-run" in args
    if "--manifest" in args:
        with open(args[args.index("--manifest") + 1], encoding="utf-8-sig", newline="") as f:
            rows = list(csv.DictReader(f))
    else:
        rows = crawl(COLLECTIONS[name])
    out = RAW / name
    counts = {}
    if not dry:
        out.mkdir(parents=True, exist_ok=True)
    log_file = open(out / "download_log.csv", "a", encoding="utf-8", newline="") if not dry else None
    for i, r in enumerate(rows, 1):
        dest = out / r["local_path"]
        if dest.exists() and dest.stat().st_size > 0:
            status, n = "skipped_exists", dest.stat().st_size
        elif dry:
            status, n = "dry_run", 0
        else:
            dest.parent.mkdir(parents=True, exist_ok=True)
            status, n = fetch(r["url"], dest, r["ext"])
            time.sleep(DELAY)
        counts[status] = counts.get(status, 0) + 1
        if log_file:
            csv.writer(log_file).writerow(
                [time.strftime("%Y-%m-%dT%H:%M:%S"), status, n, r["url"], r["local_path"]])
            log_file.flush()
        if dest.exists():
            data = dest.read_bytes()
            r["size_bytes"], r["sha256"] = len(data), hashlib.sha256(data).hexdigest()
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
    if any(k not in ("ok", "skipped_exists", "dry_run") for k in counts):
        sys.exit(1)


if __name__ == "__main__":
    main()
