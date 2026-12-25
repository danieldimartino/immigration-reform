"""Download every file in the USCIS Data Library manifest.

Usage:  python download_uscis.py uscis_data_library_manifest_2026-12-07.csv raw/uscis [--dry-run]

Reads the manifest, saves each file to <out_dir>/<local_path>, skips files
already present, and writes download_log.csv (status per file) in <out_dir>.
Standard library only. Safe to re-run: it resumes where it stopped.
"""
import csv, sys, time, pathlib, urllib.request, urllib.error

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")
DELAY = 0.5      # seconds between requests; be polite to uscis.gov
RETRIES = 3


def fetch(url, dest):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    for attempt in range(1, RETRIES + 1):
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                data = r.read()
            if data[:15].lower().lstrip().startswith((b"<!doctype html", b"<html")):
                return "blocked_or_html", len(data)   # got a web page, not the file
            tmp = dest.with_suffix(dest.suffix + ".part")
            tmp.write_bytes(data)
            tmp.replace(dest)
            return "ok", len(data)
        except urllib.error.HTTPError as e:
            if e.code in (403, 404, 410):
                return f"http_{e.code}", 0
            err = f"http_{e.code}"
        except Exception as e:                        # timeouts, resets
            err = type(e).__name__
        time.sleep(2 * attempt)
    return err, 0


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    manifest, out = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
    dry = "--dry-run" in sys.argv
    rows = list(csv.DictReader(open(manifest, encoding="utf-8-sig", newline="")))
    out.mkdir(parents=True, exist_ok=True)
    counts = {}
    with open(out / "download_log.csv", "a", encoding="utf-8", newline="") as lf:
        log = csv.writer(lf)
        for i, r in enumerate(rows, 1):
            dest = out / r["local_path"]
            if dest.exists() and dest.stat().st_size > 0:
                status, n = "skipped_exists", dest.stat().st_size
            elif dry:
                status, n = "dry_run", 0
            else:
                dest.parent.mkdir(parents=True, exist_ok=True)
                status, n = fetch(r["url"], dest)
                time.sleep(DELAY)
            counts[status] = counts.get(status, 0) + 1
            if not dry:
                log.writerow([time.strftime("%Y-%m-%dT%H:%M:%S"), status, n, r["url"], r["local_path"]])
            if i % 100 == 0 or status not in ("ok", "skipped_exists", "dry_run"):
                print(f"[{i}/{len(rows)}] {status:16} {r['local_path']}")
    print("Done:", counts)
    if any(k.startswith(("http_403", "blocked")) for k in counts):
        print("Some requests were refused. See HANDOFF brief, 'If uscis.gov refuses the script'.")


if __name__ == "__main__":
    main()
