"""Download the BLS foreign-born and native-born labor series from FRED.

Usage:  python tools/download_fred.py [--dry-run]

www.bls.gov and download.bls.gov refuse cloud machines, and the BLS API's
daily allowance for callers without a key is shared and usually spent. The
St. Louis Fed's FRED republishes the same Current Population Survey series
and serves them to anyone, so this tool takes them from there.

It reads FRED's tag listings for the series BLS publishes by nativity (monthly
employment status, Table A-7 of the Employment Situation; annual full-time
employment and median weekly earnings), then saves each series as FRED serves
it, one CSV per series, to data/raw/bls_foreign_born/fred/<series id>.csv. It
appends a status line per file to data/raw/bls_foreign_born/download_log.csv
and writes the list, with each file's units, status, size and SHA-256, to
data/catalog/bls_foreign_born_fred_manifest_<today>.csv.

Unlike the other tools this one overwrites: a series gains a row every month
or year, so each run takes the current file. The figures are BLS's and in the
public domain; BLS asks to be cited. Never edit the files.
"""
import csv, re, sys, time, html, hashlib, pathlib, datetime

import requests

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "raw" / "bls_foreign_born"
CATALOG = ROOT / "data" / "catalog"
FRED = "https://fred.stlouisfed.org"
# Same identification as pipeline/fetch.py.
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; public-data-site; +https://github.com)"}
DELAY = 1.0                     # seconds between requests; be polite
RETRIES = 3
# FRED tags that hold the series, and the test a title must pass: the "foreign"
# tag also covers trade and price series that have nothing to do with nativity.
TAGS = ["bls;foreign", "native born"]
WANTED = re.compile(r"(?i)\b(foreign|native) born")
SERIES = re.compile(r'href="/series/([A-Z0-9_]+)"[^>]*class="series-title[^"]*">\s*(.*?)\s*</a>'
                    r'.*?<span class="attributes"[^>]*>\s*(.*?)\s*</span>', re.S)
FIELDS = ["title", "url", "filename", "ext", "local_path", "source_page", "pages_linking",
          "status", "size_bytes", "sha256"]


def get(url):
    for attempt in range(RETRIES):
        try:
            r = requests.get(url, headers=HEADERS, timeout=120)
            if r.status_code == 200 or r.status_code == 404:
                return r
        except requests.RequestException:
            r = None
        time.sleep(5 * (attempt + 1))
    return r


def listing():
    """One row per series: its id, title, and units as FRED's tag pages give them."""
    found = {}
    for tag in TAGS:
        n = 1
        while True:
            page = f"{FRED}/tags/series?t={requests.utils.quote(tag)}&pageID={n}"
            r = get(page)
            if r is None or r.status_code != 200:
                break               # FRED answers 404 one page past the last
            new = 0
            for sid, title, units in SERIES.findall(r.text):
                title = html.unescape(re.sub(r"\s+", " ", title))
                if sid not in found and WANTED.search(title):
                    found[sid] = (f"{title} ({html.unescape(units)})", page)
                    new += 1
            print(f"read tag '{tag}' page {n}: {new} new series", flush=True)
            if not new:
                break
            n += 1
            time.sleep(DELAY)
    return [{"title": t, "url": f"{FRED}/graph/fredgraph.csv?id={sid}", "filename": sid + ".csv",
             "ext": "csv", "local_path": f"fred/{sid}.csv", "source_page": page,
             "pages_linking": 1, "status": "", "size_bytes": "", "sha256": ""}
            for sid, (t, page) in sorted(found.items())]


def fetch(row):
    r = get(row["url"])
    if r is None:
        return "error"
    if r.status_code != 200:
        return f"http_{r.status_code}"
    body = r.content
    # A real answer is a two-column CSV headed by a date column and the id.
    head = body[:200].decode("utf-8", "replace").splitlines()[0] if body else ""
    if not re.fullmatch(r"(observation_date|DATE)," + re.escape(row["filename"][:-4]), head.strip()):
        return "blocked_or_html"
    dest = OUT / row["local_path"]
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(body)
    row["size_bytes"], row["sha256"] = len(body), hashlib.sha256(body).hexdigest()
    return "ok"


def main():
    dry = "--dry-run" in sys.argv
    rows = listing()
    if not rows:
        raise SystemExit("FAIL: FRED listed no series; its pages may have changed")
    today = datetime.date.today().isoformat()
    log = None
    if not dry:
        OUT.mkdir(parents=True, exist_ok=True)
        log = open(OUT / "download_log.csv", "a", newline="", encoding="utf-8")
        log_w = csv.writer(log)
        if log.tell() == 0:
            log_w.writerow(["time", "status", "size_bytes", "url", "local_path"])
    for i, row in enumerate(rows, 1):
        if dry:
            row["status"] = "dry_run"
            continue
        row["status"] = fetch(row)
        log_w.writerow([datetime.datetime.now().isoformat(timespec="seconds"), row["status"],
                        row["size_bytes"], row["url"], row["local_path"]])
        if i % 20 == 0:
            print(f"{i}/{len(rows)}", flush=True)
        time.sleep(DELAY)
    if log:
        log.close()
    manifest = CATALOG / f"bls_foreign_born_fred_manifest_{today}.csv"
    if not dry:
        with open(manifest, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=FIELDS)
            w.writeheader()
            w.writerows(rows)
        print(f"Manifest: {manifest}")
    counts = {}
    for row in rows:
        counts[row["status"]] = counts.get(row["status"], 0) + 1
    print(f"Done: {counts}")
    if dry:
        for row in rows:
            print(f"  {row['filename'][:-4]:18} {row['title']}")
    sys.exit(0 if set(counts) <= {"ok", "dry_run"} else 1)


if __name__ == "__main__":
    main()
