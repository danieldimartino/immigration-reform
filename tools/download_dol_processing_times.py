"""Save DOL's processing-times page: today's live page, and the Internet
Archive's captures of earlier months.

    python tools/download_dol_processing_times.py --live
        fetch https://flag.dol.gov/processingtimes once and save it as
        live/flag_live_<UTC time>.html

    python tools/download_dol_processing_times.py --archive [--limit N] [--gap SECONDS] [--page NAME]
        fetch captures listed in the newest
        data/catalog/dol_processing_times_wayback_captures_*.csv that are not
        yet in the raw folder (at most N of them, default 40). --page keeps
        only captures of one page, for example flag.dol.gov

Either way it then writes data/catalog/dol_processing_times_wayback_manifest_<today>.csv,
which lists every snapshot in data/raw/dol_processing_times_wayback/ with its
address, size and SHA-256. tools/extract_dol_processing_times.py reads that
manifest and the saved files; it never uses the network.

Manners with the Archive, which this tool does not relax:
  * one request at a time, a plain `requests` client, SECONDS apart (default 20);
  * a capture is asked for once per run, with no retries;
  * the run stops for good at the first 403 or 429 or refused connection.
On 2026-12-15 the Archive answered 429 (too many requests) after about 200
requests in a day, at 5 seconds apart and again at 15, so a run is kept small.
The Archive serves the bytes it holds at an address with "id_" after the
timestamp; that form is what is saved. When it serves a different capture than
the one asked for, the file is named for the capture served.
"""
import csv
import datetime as dt
import hashlib
import pathlib
import re
import sys
import time

import requests

ROOT = pathlib.Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "dol_processing_times_wayback"
CATALOG = ROOT / "data" / "catalog"
LIVE_URL = "https://flag.dol.gov/processingtimes"
# the same identification pipeline/fetch.py sends to federal sites
LIVE_HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; public-data-site; +https://github.com)"}
COLUMNS = ["title", "url", "filename", "ext", "local_path", "source_page", "pages_linking",
           "status", "size_bytes", "sha256"]


def option(name, default=None):
    args = sys.argv[1:]
    if name in args and args.index(name) + 1 < len(args):
        return args[args.index(name) + 1]
    return default


def stamp(ts):
    return f"{ts[:4]}-{ts[4:6]}-{ts[6:8]} {ts[8:10]}:{ts[10:12]}:{ts[12:14]}"


def fetch_live():
    r = requests.get(LIVE_URL, headers=LIVE_HEADERS, timeout=90)
    if r.status_code != 200:
        sys.exit(f"live page: HTTP {r.status_code}; nothing saved")
    ts = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d%H%M%S")
    dest = RAW / "live" / f"flag_live_{ts}.html"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(r.content)
    print(f"live page saved: {dest.relative_to(ROOT).as_posix()} ({len(r.content):,} bytes)")
    return {dest.relative_to(RAW).as_posix(): (LIVE_URL, LIVE_URL, f"DOL processing times, the live page as fetched {stamp(ts)} UTC")}


def fetch_archive(limit, gap, page=None):
    lists = sorted(CATALOG.glob("dol_processing_times_wayback_captures_*.csv"))
    if not lists:
        sys.exit("no dol_processing_times_wayback_captures_*.csv in data/catalog")
    with lists[-1].open(encoding="utf-8-sig", newline="") as fh:
        wanted = [r for r in csv.DictReader(fh) if r["state"] == "not fetched" and (not page or page in r["page"])]
    have = {re.search(r"(\d{14})", p.name).group(1) for p in RAW.rglob("*.html") if re.search(r"\d{14}", p.name)}
    todo = [r for r in wanted if r["timestamp"] not in have][:limit]
    print(f"{lists[-1].name}: {len(wanted)} captures marked not fetched, {len(todo)} to ask for in this run")
    new, last = {}, 0.0
    for r in todo:
        wait = gap - (time.time() - last)
        if wait > 0:
            time.sleep(wait)
        last = time.time()
        address = f"https://web.archive.org/web/{r['timestamp']}id_/{r['original_url']}"
        try:
            resp = requests.get(address, timeout=90)
        except requests.RequestException as e:
            print(f"{r['timestamp']}: {type(e).__name__}; stopping")
            break
        if resp.status_code in (403, 429):
            print(f"{r['timestamp']}: HTTP {resp.status_code}; stopping")
            break
        if resp.status_code != 200:
            print(f"{r['timestamp']}: HTTP {resp.status_code}; skipped")
            continue
        m = re.search(r"/web/(\d{14})id_/(.*)$", resp.url)
        served, original = (m.group(1), m.group(2)) if m else (r["timestamp"], r["original_url"])
        if served != r["timestamp"]:
            print(f"{r['timestamp']}: the Archive served its capture of {served}")
        site = "flag.dol.gov" if "flag.dol.gov" in original else "icert.doleta.gov"
        dest = RAW / site / f"{'flag' if site == 'flag.dol.gov' else 'icert'}_{served}.html"
        if dest.exists():
            print(f"{served}: already saved")
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(resp.content)
        print(f"{served}: saved {len(resp.content):,} bytes")
        new[dest.relative_to(RAW).as_posix()] = (
            f"https://web.archive.org/web/{served}id_/{original}", original,
            f"DOL processing times, {site} as captured {stamp(served)} UTC (Internet Archive)")
    return new


def write_manifest(new):
    """Carry the newest manifest forward and add the files saved in this run."""
    old = sorted(CATALOG.glob("dol_processing_times_wayback_manifest_*.csv"))
    rows = []
    if old:
        with old[-1].open(encoding="utf-8-sig", newline="") as fh:
            rows = [r for r in csv.DictReader(fh) if (RAW / r["local_path"]).is_file()]
    listed = {r["local_path"] for r in rows}
    for local, (url, page, title) in sorted(new.items()):
        if local in listed:
            continue
        data = (RAW / local).read_bytes()
        rows.append({"title": title, "url": url, "filename": pathlib.PurePosixPath(local).name, "ext": "html",
                     "local_path": local, "source_page": page, "pages_linking": 0, "status": "ok",
                     "size_bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})
    unlisted = [p.relative_to(RAW).as_posix() for p in RAW.rglob("*.html")
                if p.relative_to(RAW).as_posix() not in {r["local_path"] for r in rows}]
    if unlisted:
        print("in the raw folder but in no manifest (not added; their addresses are not known):", unlisted)
    out = CATALOG / f"dol_processing_times_wayback_manifest_{dt.date.today().isoformat()}.csv"
    with out.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {out.relative_to(ROOT).as_posix()}: {len(rows)} rows")


def main():
    if "--live" not in sys.argv and "--archive" not in sys.argv:
        sys.exit(__doc__)
    new = {}
    if "--live" in sys.argv:
        new.update(fetch_live())
    if "--archive" in sys.argv:
        new.update(fetch_archive(int(option("--limit", 40)), float(option("--gap", 20)), option("--page")))
    write_manifest(new)


if __name__ == "__main__":
    main()
