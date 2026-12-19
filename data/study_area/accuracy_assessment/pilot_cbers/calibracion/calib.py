import csv, io, json, math, os, random, re, sys, urllib.error, urllib.request
from pathlib import Path
import numpy as np, rasterio
from rasterio.warp import reproject, transform, Resampling
from rasterio.windows import from_bounds
from shapely.geometry import shape, Point
from PIL import Image, ImageDraw
os.environ.update(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_TIMEOUT="90", GDAL_HTTP_MAX_RETRY="3")
OUT = Path(sys.argv[1]); R = Path.home() / "PycharmProjects/marta-segmentation/data/study_area"
aoi = shape(json.load(open(R / "aoi.geojson"))["features"][0]["geometry"])
samples = [(float(r["lon"]), float(r["lat"])) for f in (R / "accuracy_assessment").glob("*_sample.csv") for r in csv.DictReader(open(f))]
cfg = json.load(urllib.request.urlopen("https://s3-us-west-2.amazonaws.com/config.maptiles.arcgis.com/waybackconfig.json"))
rel = sorted((re.search(r"\d{4}-\d{2}-\d{2}", r["itemTitle"]).group(0), r["itemURL"], r["metadataLayerUrl"]) for r in cfg.values())
rel = [r for r in rel if "2023-09-01" <= r[0] <= "2025-06-30"]
HALF = 200

def capture(meta, lon, lat):
    u = (f"{meta}/identify?geometry={lon},{lat}&geometryType=esriGeometryPoint&sr=4326&layers=all&tolerance=0"
         f"&mapExtent={lon-0.01},{lat-0.01},{lon+0.01},{lat+0.01}&imageDisplay=800,800,96&returnGeometry=false&f=json")
    res = json.load(urllib.request.urlopen(u, timeout=30)).get("results", [])
    return str(res[0]["attributes"].get("SRC_DATE") or "") if res else ""

def esri_2023(lon, lat):
    for date, url, meta in rel:
        c = capture(meta, lon, lat)
        if c.startswith("2023"): return url, c
    return None, None

def merc(lon, lat):
    x, y = transform(4326, 3857, [lon], [lat]); return x[0], y[0]

def esri_img(url, lon, lat, px=400):
    # same as the labeling tool: deep levels 404 where the capture is coarser, so step down
    for z in (19, 18, 17, 16):
        try:
            return esri_at(url, lon, lat, z, px)
        except urllib.error.HTTPError:
            continue
    raise RuntimeError("no Esri tiles")

def esri_at(url, lon, lat, z, px):
    n = 2 ** z; W = 20037508.342789244
    mx, my = merc(lon, lat); s = HALF / math.cos(math.radians(lat))
    x0, x1 = mx - s, mx + s; y0, y1 = my - s, my + s
    tx = lambda x: (x + W) / (2 * W) * n; ty = lambda y: (W - y) / (2 * W) * n
    c0, c1, r0, r1 = int(tx(x0)), int(tx(x1)), int(ty(y1)), int(ty(y0))
    mosaic = Image.new("RGB", ((c1 - c0 + 1) * 256, (r1 - r0 + 1) * 256))
    for r in range(r0, r1 + 1):
        for c in range(c0, c1 + 1):
            t = url.replace("{level}", str(z)).replace("{row}", str(r)).replace("{col}", str(c))
            mosaic.paste(Image.open(io.BytesIO(urllib.request.urlopen(t, timeout=30).read())).convert("RGB"), ((c - c0) * 256, (r - r0) * 256))
    box = [(tx(x0) - c0) * 256, (ty(y1) - r0) * 256, (tx(x1) - c0) * 256, (ty(y0) - r0) * 256]
    return mosaic.crop([round(v) for v in box]).resize((px, px), Image.LANCZOS)

def stretch(a, valid):
    lo, hi = np.percentile(a[valid], (2, 98))
    return np.clip((a - lo) / max(hi - lo, 1) * 255, 0, 255).astype(np.uint8)

def cbers(lon, lat):
    body = {"collections": ["CB4A-WPM-L4-DN-1"], "intersects": {"type": "Point", "coordinates": [lon, lat]},
            "datetime": "2023-08-06T00:00:00Z/2023-08-06T23:59:59Z", "limit": 10}
    r = urllib.request.Request("https://data.inpe.br/bdc/stac/v1/search", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    feat = [f for f in json.load(urllib.request.urlopen(r, timeout=60))["features"] if shape(f["geometry"]).contains(Point(lon, lat).buffer(0.005))][0]
    pan_url = feat["assets"]["BAND0"]["href"]
    with rasterio.open(pan_url) as src:
        x, y = transform(4326, src.crs, [lon], [lat])
        win = from_bounds(x[0] - HALF - 50, y[0] - HALF - 50, x[0] + HALF + 50, y[0] + HALF + 50, src.transform).round_offsets().round_lengths()
        pan = src.read(1, window=win).astype("float32"); ptr = src.window_transform(win); crs = src.crs
        bounds = rasterio.windows.bounds(win, src.transform)
    ms = []
    for b in ("BAND3", "BAND2", "BAND1"):
        with rasterio.open(feat["assets"][b]["href"]) as src:
            w = from_bounds(*bounds, src.transform).round_offsets().round_lengths()
            dst = np.zeros_like(pan)
            reproject(src.read(1, window=w).astype("float32"), dst, src_transform=src.window_transform(w), src_crs=src.crs,
                      dst_transform=ptr, dst_crs=crs, resampling=Resampling.bilinear)
            ms.append(dst)
    ms = np.stack(ms); sharp = ms * pan / np.maximum(ms.mean(0), 1)
    mx, my = merc(lon, lat); s = 2 / math.cos(math.radians(lat)); h = HALF // 2
    dtr = rasterio.transform.from_origin(mx - h * s, my + h * s, s, s)
    def warp(a):
        o = np.zeros((2 * h, 2 * h), "float32")
        reproject(a, o, src_transform=ptr, src_crs=crs, dst_transform=dtr, dst_crs=3857, resampling=Resampling.bilinear)
        return o
    p = warp(pan); valid = p > 0
    color = Image.fromarray(np.dstack([stretch(warp(c), valid) for c in sharp]))
    gray = Image.fromarray(stretch(p, valid)).convert("RGB")
    return color, gray

def grid(im):
    d = ImageDraw.Draw(im); n = im.size[0]; side = n * 70.71 / (2 * HALF); c = n / 2; h = side / 2
    d.rectangle([c - h, c - h, c + h, c + h], outline=(255, 212, 0), width=2)
    for i in range(5):
        for j in range(5):
            x = c - h + side * (j + 0.5) / 5; y = c - h + side * (i + 0.5) / 5
            d.line([x - 5, y, x + 5, y], fill=(255, 212, 0), width=2); d.line([x, y - 5, x, y + 5], fill=(255, 212, 0), width=2)
    return im

# start next to AOI sample points that have a 2023 Esri capture (same imagery strip), never on them
meta = json.load(open(R / "accuracy_assessment/pilot_cbers/pilot_key_scenes.json"))
pid_ll = {r["point_id"]: (float(r["lon"]), float(r["lat"])) for r in csv.DictReader(open(R / "accuracy_assessment/aoi_sample.csv"))}
seeds = [pid_ll[p] for p, m in meta.items() if m["file"] == "aoi_sample.csv" and "2023" in m["esri_dates"]]
random.seed(7); done = 0; tries = 0
while done < int(sys.argv[2]) and tries < 60:
    tries += 1
    a, b = random.choice(seeds); ang = random.uniform(0, 2 * math.pi)
    lon, lat = a + 0.3 * math.cos(ang) / 103, b + 0.3 * math.sin(ang) / 111
    if not aoi.buffer(-0.003).contains(Point(lon, lat)): continue
    # far from every sample point, so nothing here is a point of the test
    if min(math.hypot((lon - a) * 103, (lat - b) * 111) for a, b in samples) < 0.2: continue
    print('try', tries, round(lon, 5), round(lat, 5), flush=True)
    url, cap = esri_2023(lon, lat)
    print('  esri', cap, flush=True)
    if not url: continue
    color, gray = cbers(lon, lat)
    panels = [grid(color.resize((400, 400), Image.BILINEAR)), grid(gray.resize((400, 400), Image.BILINEAR)), grid(esri_img(url, lon, lat))]
    sheet = Image.new("RGB", (1240, 440), "white"); d = ImageDraw.Draw(sheet)
    for k, (im, t) in enumerate(zip(panels, ["CBERS-4A color 2023-08-06", "CBERS-4A 2 m 2023-08-06", f"Esri {cap[:4]}-{cap[4:6]}-{cap[6:]} (0,5 m)"])):
        sheet.paste(im, (k * 420, 30)); d.text((k * 420 + 4, 8), t, fill="black")
    done += 1; sheet.save(OUT / f"cand_{done:02d}.png"); print(done, round(lon, 6), round(lat, 6), cap, flush=True)
