"""Local labeling tool for the blind reference samples, phase1-accuracy-assessment (task 4.4).
Serves label_reference.html on localhost and writes each saved point back into the same blind CSV,
validated with reference_labels.parse() so a label can never contradict its attributes. Only the
blind CSV (and its local crops, below) is read: no stratum, map label or model output reaches the page.

Imagery comes from Esri World Imagery Wayback, queried per point for the real capture date of each
release, so the date written to the CSV is the image's, not the release's. A one-date sample that
ships with <stem>_images.json shows the local crops listed there (img/, CBERS-4A) instead, and hides
the Google Earth link so no other imagery leaks into that pass.

Usage: .venv/bin/python scripts/32_label_reference.py data/study_area/accuracy_assessment/aoi_sample.csv"""

import collections
import csv
import json
import re
import sys
import threading
import urllib.request
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import reference_labels

PAGE = Path(__file__).with_name("label_reference.html")
PORT = 8765
WAYBACK = "https://s3-us-west-2.amazonaws.com/config.maptiles.arcgis.com/waybackconfig.json"
FIRST_RELEASE, LAST_RELEASE = "2018-07-01", "2025-06-30"


def dates_of(columns):
    return sorted({m.group(1) for c in columns if (m := re.fullmatch(r"label_(\d{4})", c))})


class Sample:
    def __init__(self, path):
        self.path = Path(path)
        self.lock = threading.Lock()
        with self.path.open() as f:
            reader = csv.DictReader(f)
            self.columns, self.rows = reader.fieldnames, list(reader)
        self.dates = dates_of(self.columns)
        # Local crops (CBERS-4A) replace Wayback for a sample that ships with <stem>_images.json
        images = self.path.with_name(f"{self.path.stem}_images.json")
        self.images = json.loads(images.read_text()) if images.exists() else None
        if self.images is not None and len(self.dates) != 1:
            raise SystemExit(f"{images.name} holds one crop per point, {self.path.name} has dates {self.dates}")

    def save(self, point_id, fields):
        with self.lock:
            row = next((r for r in self.rows if r["point_id"] == point_id), None)
            if row is None:
                raise ValueError(f"punto {point_id} no está en {self.path.name}: recargar la página")
            updated = {**row, **{k: v for k, v in fields.items() if k in self.columns and k not in ("point_id", "lon", "lat")}}
            for date in self.dates:
                reference_labels.parse(updated, date)
            row.update(updated)
            tmp = self.path.with_suffix(".tmp")
            with tmp.open("w", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=self.columns)
                writer.writeheader()
                writer.writerows(self.rows)
            tmp.replace(self.path)


class Captures:
    """Real capture date per Wayback release at each point, looked up here rather than in the
    browser: it allows ~6 requests per host, and one point needs ~100. Kept in <stem>_captures.json.
    Only releases from the first labeled year on can hold a photo of that year, and a capture spans
    many consecutive releases, so every third release is asked and the gaps are filled only where
    the capture changes (~15 requests instead of ~100). Esri often times out, so every answer is
    kept (<stem>_captures_partial.json) and a retry only asks what is still missing."""

    def __init__(self, sample_path, first_year):
        self.first_release = max(FIRST_RELEASE, f"{first_year}-01-01")
        self.path = sample_path.with_name(f"{sample_path.stem}_captures.json")
        self.cache = json.loads(self.path.read_text()) if self.path.exists() else {}
        self.partial_path = sample_path.with_name(f"{sample_path.stem}_captures_partial.json")
        self.partial = json.loads(self.partial_path.read_text()) if self.partial_path.exists() else {}
        self.lock = threading.Lock()
        self.point_locks = collections.defaultdict(threading.Lock)
        # more parallel requests than this and Esri starts timing out
        self.pool = ThreadPoolExecutor(16)
        self.releases = None

    def _identify(self, release, lon, lat):
        rid, date, meta = release
        url = (f"{meta}/identify?geometry={lon},{lat}&geometryType=esriGeometryPoint&sr=4326&layers=all&tolerance=0"
               f"&mapExtent={lon - 0.01},{lat - 0.01},{lon + 0.01},{lat + 0.01}&imageDisplay=800,800,96&returnGeometry=false&f=json")
        for _ in range(3):
            try:
                results = json.load(urllib.request.urlopen(url, timeout=20)).get("results", [])
                break
            except OSError:
                continue
        else:
            return "failed"
        a = results[0]["attributes"] if results else {}
        d = str(a.get("SRC_DATE") or "")
        if not re.fullmatch(r"\d{8}", d):
            return None
        return {"date": f"{d[:4]}-{d[4:6]}-{d[6:8]}", "sensor": a.get("SRC_DESC"), "res": a.get("SRC_RES"), "releaseId": rid}

    def _write(self, path, data):
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data))
        tmp.replace(path)

    def at(self, point_id, lon, lat):
        # the prefetch and the page can ask for the same point: the second one waits for the first
        with self.point_locks[point_id]:
            return self._at(point_id, lon, lat)

    def _at(self, point_id, lon, lat):
        if point_id in self.cache:
            return self.cache[point_id]
        if self.releases is None:
            cfg = json.load(urllib.request.urlopen(WAYBACK, timeout=30))
            self.releases = sorted(((rid, re.search(r"\d{4}-\d{2}-\d{2}", r["itemTitle"]).group(0), r["metadataLayerUrl"])
                                    for rid, r in cfg.items()), key=lambda r: r[1])
            self.releases = [r for r in self.releases if self.first_release <= r[1] <= LAST_RELEASE]
        known = self.partial.setdefault(point_id, {})
        rel = self.releases

        def ask(ks):
            todo = [k for k in ks if rel[k][0] not in known]
            for k, c in zip(todo, self.pool.map(lambda k: self._identify(rel[k], lon, lat), todo)):
                if c != "failed":
                    known[rel[k][0]] = c
            with self.lock:
                self._write(self.partial_path, self.partial)
            return [k for k in ks if rel[k][0] not in known]

        date = lambda k: (known[rel[k][0]] or {}).get("date")
        probes = sorted(set(range(0, len(rel), 3)) | {len(rel) - 1})
        # a release that never answered could be the only one with the year's photo: don't cache a gap
        if failed := ask(probes):
            raise OSError(f"faltan {len(failed)} de {len(probes)} consultas")
        pairs = list(zip(probes, probes[1:]))
        while pairs:
            split = [(lo, hi) for lo, hi in pairs if hi - lo >= 2 and date(lo) != date(hi)]
            mids = [(lo + hi) // 2 for lo, hi in split]
            if failed := ask(mids):
                raise OSError(f"faltan {len(failed)} consultas")
            pairs = [p for (lo, hi), m in zip(split, mids) for p in ((lo, m), (m, hi))]
        by_date = {}
        # releases in date order, so each capture keeps the first release that serves it
        for rid, _, _ in rel:
            c = known.get(rid)
            if c and c["date"] not in by_date:
                by_date[c["date"]] = c
        out = sorted(by_date.values(), key=lambda c: c["date"])
        with self.lock:
            self.cache[point_id] = out
            del self.partial[point_id]
            self._write(self.path, self.cache)
            self._write(self.partial_path, self.partial)
        return out


def handler(sample, captures):

    class Handler(BaseHTTPRequestHandler):
        def _send(self, status, body, ctype="application/json"):
            data = body.encode() if isinstance(body, str) else body
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if self.path == "/":
                self._send(200, PAGE.read_bytes(), "text/html; charset=utf-8")
            elif self.path == "/points":
                self._send(200, json.dumps({"file": sample.path.name, "dates": sample.dates, "rows": sample.rows, "images": sample.images}))
            elif self.path.startswith("/captures/") and (row := next((r for r in sample.rows if r["point_id"] == self.path[10:]), None)):
                try:
                    found = captures.at(row["point_id"], float(row["lon"]), float(row["lat"]))
                except OSError as e:
                    self._send(502, json.dumps({"error": f"Esri no responde ({e})"}))
                    return
                self._send(200, json.dumps(found))
            elif self.path.startswith("/img/") and (img := sample.path.parent / "img" / Path(self.path).name).exists():
                self._send(200, img.read_bytes(), "image/png")
            else:
                self._send(404, "{}")

        def do_POST(self):
            try:
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                sample.save(body["point_id"], body["fields"])
            except (ValueError, KeyError) as e:
                self._send(400, json.dumps({"error": str(e)}))
                return
            self._send(200, "{}")

        def log_message(self, *args):
            pass

    return Handler


def main():
    sample = Sample(sys.argv[1])
    captures = Captures(sample.path, min(sample.dates))
    server = ThreadingHTTPServer(("127.0.0.1", PORT), handler(sample, captures))
    if sample.images is None:
        # Esri can take a minute per point: fill the cache for every point while labeling goes on
        prefetch = ThreadPoolExecutor(2)
        for r in sample.rows:
            prefetch.submit(captures.at, r["point_id"], float(r["lon"]), float(r["lat"]))
    url = f"http://127.0.0.1:{PORT}/"
    print(f"{sample.path.name}: {len(sample.rows)} points, dates {sample.dates}. Open {url} (Ctrl+C to stop)")
    webbrowser.open(url)
    server.serve_forever()


if __name__ == "__main__":
    main()
