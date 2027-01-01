"""Download every file of the Yearbook of Immigration Statistics from OHSS.

Usage:  python tools/download_ohss_yearbook.py [--dry-run] [--manifest FILE]

Reads https://ohss.dhs.gov/topics/immigration/yearbook, every edition page it
links (1996-1999 through the newest) and every per-table page under those,
and collects each PDF, Excel workbook and zip they link, plus the older
editions listed in EXTRA that OHSS does not host. Saves each file verbatim to
data/raw/ohss_yearbook/<edition>/<filename>, appends a status line per file to
data/raw/ohss_yearbook/download_log.csv, and writes the list, with each
file's size and SHA-256, to data/catalog/ohss_yearbook_manifest_<today>.csv.

--manifest FILE skips reading the pages and downloads the files a manifest
already lists. Safe to re-run: it skips files already present. The files are
U.S. government publications in the public domain; never edit them.
"""
import csv, re, sys, time, hashlib, pathlib, datetime, urllib.parse
from html.parser import HTMLParser

import requests

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE = "https://ohss.dhs.gov"
INDEX = "/topics/immigration/yearbook"
OUT = ROOT / "data" / "raw" / "ohss_yearbook"
CATALOG = ROOT / "data" / "catalog"
# Same identification as pipeline/fetch.py; OHSS refuses requests without one.
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; public-data-site; +https://github.com)"}
DELAY = 0.5      # seconds between requests; be polite to ohss.dhs.gov
RETRIES = 3
FILE = re.compile(r"\.(pdf|xlsx?|zip|csv)$", re.I)
SIGNATURES = {"pdf": (b"%PDF",), "xlsx": (b"PK",), "zip": (b"PK",),
              "xls": (b"\xd0\xcf\x11\xe0", b"PK")}
FIELDS = ["edition", "title", "url", "filename", "ext", "local_path", "source",
          "source_page", "pages_linking", "size_bytes", "sha256"]
# Editions older than the ones OHSS hosts: INS Statistical Yearbooks kept by
# the Center for Immigration Studies. (edition, title, url)
EXTRA = [
    ("1995", "Statistical Yearbook of the Immigration and Naturalization Service 1995",
     "https://cis.org/sites/default/files/2019-03/INS_Yearbook_1995.pdf"),
    ("1994", "Statistical Yearbook of the Immigration and Naturalization Service 1994",
     "https://cis.org/sites/default/files/2019-03/INS_Yearbook_1994.pdf"),
]


class Links(HTMLParser):
    """Every <a href> in a page with its visible text."""

    def __init__(self):
        super().__init__()
        self.links, self._href, self._text = [], None, []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self._href, self._text = dict(attrs).get("href"), []

    def handle_data(self, data):
        if self._href is not None:
            self._text.append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self._href is not None:
            self.links.append((self._href, " ".join("".join(self._text).split())))
            self._href = None


def get(url):
    for attempt in range(1, RETRIES + 1):
        try:
            r = requests.get(url, headers=HEADERS, timeout=180)
            if r.status_code in (403, 404, 410):
                return r
            r.raise_for_status()
            return r
        except requests.RequestException as e:
            err = e
            time.sleep(2 * attempt)
    raise SystemExit(f"FAIL: {url}: {err}")


def page_links(path):
    r = get(SITE + path)
    if r.status_code != 200:
        raise SystemExit(f"FAIL: {SITE + path} answered {r.status_code}")
    time.sleep(DELAY)
    html = r.text
    start = html.find('id="main-content"')        # skip the site-wide menus
    parser = Links()
    parser.feed(html[start:] if start > 0 else html)
    return parser.links


def local_name(url_path):
    """The file's name with the site's double URL-encoding undone."""
    name = url_path.rsplit("/", 1)[-1]
    for _ in range(2):
        name = urllib.parse.unquote(name)
    return re.sub(r"\s+", "_", name.strip())


def record(edition, title, url, source_page, pages_linking):
    name = local_name(urllib.parse.urlsplit(url).path)
    return {"edition": edition, "title": title, "url": url, "filename": name,
            "ext": name.rsplit(".", 1)[-1].lower(), "local_path": f"{edition}/{name}",
            "source": urllib.parse.urlsplit(url).netloc, "source_page": source_page,
            "pages_linking": pages_linking, "size_bytes": "", "sha256": ""}


def crawl():
    """One row per distinct file URL, newest edition first."""
    editions = []
    for href, _ in page_links(INDEX):
        m = re.fullmatch(INDEX + r"/(\d{4}(?:-\d{4})?)", href)
        if m and m[1] not in editions:
            editions.append(m[1])
    if not editions:
        raise SystemExit(f"FAIL: no yearbook editions linked from {SITE + INDEX}")
    files = {}                      # url path -> {titles, pages: [(edition, page)]}
    for edition in editions:
        base = f"{INDEX}/{edition}"
        links = page_links(base)
        tables = list(dict.fromkeys(h for h, _ in links if h.startswith(base + "/")))
        for page in [base] + tables:
            for href, text in (links if page == base else page_links(page)):
                path = urllib.parse.urlsplit(href).path
                if not FILE.search(path):
                    continue
                rec = files.setdefault(path, {"titles": [], "pages": []})
                if text and text not in rec["titles"]:
                    rec["titles"].append(text)
                if (edition, page) not in rec["pages"]:
                    rec["pages"].append((edition, page))
        print(f"{edition}: {len(tables)} table pages, {len(files)} files so far", flush=True)
    rows = []
    for path, rec in files.items():
        # A file belongs to the edition whose own page links it. Some table
        # pages also link a neighbouring year's workbook; those do not count.
        own = [(e, p) for e, p in rec["pages"] if p == f"{INDEX}/{e}"] or rec["pages"]
        edition, page = own[0]
        rows.append(record(edition, rec["titles"][0] if rec["titles"] else "",
                           SITE + path, SITE + page, len(rec["pages"])))
    order = {e: i for i, e in enumerate(editions)}
    rows.sort(key=lambda r: order[r["edition"]])
    for edition, title, url in EXTRA:
        rows.append(record(edition, title, url, "", 0))
    paths = [r["local_path"] for r in rows]
    clash = sorted({p for p in paths if paths.count(p) > 1})
    if clash:
        raise SystemExit(f"FAIL: two files would be saved to the same path: {clash}")
    return rows


def fetch(url, dest, ext):
    r = get(url)
    if r.status_code != 200:
        return f"http_{r.status_code}", 0
    data = r.content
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
    dry = "--dry-run" in args
    if "--manifest" in args:
        with open(args[args.index("--manifest") + 1], encoding="utf-8-sig", newline="") as f:
            rows = list(csv.DictReader(f))
    else:
        rows = crawl()
    OUT.mkdir(parents=True, exist_ok=True)
    counts = {}
    with open(OUT / "download_log.csv", "a", encoding="utf-8", newline="") as lf:
        log = csv.writer(lf)
        for i, r in enumerate(rows, 1):
            dest = OUT / r["local_path"]
            if dest.exists() and dest.stat().st_size > 0:
                status, n = "skipped_exists", dest.stat().st_size
            elif dry:
                status, n = "dry_run", 0
            else:
                dest.parent.mkdir(parents=True, exist_ok=True)
                status, n = fetch(r["url"], dest, r["ext"])
                time.sleep(DELAY)
            counts[status] = counts.get(status, 0) + 1
            if not dry:
                log.writerow([time.strftime("%Y-%m-%dT%H:%M:%S"), status, n, r["url"], r["local_path"]])
                lf.flush()
            if dest.exists():
                data = dest.read_bytes()
                r["size_bytes"], r["sha256"] = len(data), hashlib.sha256(data).hexdigest()
            if i % 25 == 0 or status not in ("ok", "skipped_exists", "dry_run"):
                print(f"[{i}/{len(rows)}] {status:16} {r['local_path']}", flush=True)
    CATALOG.mkdir(parents=True, exist_ok=True)
    manifest = CATALOG / f"ohss_yearbook_manifest_{datetime.date.today().isoformat()}.csv"
    with open(manifest, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    print("Done:", counts)
    print("Manifest:", manifest.relative_to(ROOT))
    if any(k not in ("ok", "skipped_exists", "dry_run") for k in counts):
        sys.exit(1)


if __name__ == "__main__":
    main()
