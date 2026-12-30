"""Corrects the MapBiomas forest labels of the tiles with canopy height (phase1-forest-definition-labels).
A forest cell stays "bosque" if enough of its canopy height pixels reach the height threshold and
becomes "monte ralo" otherwise; the rule and its sources are in
data/study_area/label_correction/README.md, hashed before the first label.

`pull` saves, per tile, the share of canopy height pixels at or above each height and whether
MapBiomas calls each cell forest in the other year (resumable, one file per tile). `write` applies
the rule and saves the corrected label maps, leaving the original tiles as they are, plus the counts.

Usage: .venv/bin/python scripts/43_correct_forest_labels.py preregister|pull|write [--limit N]"""

import argparse
import csv
import hashlib
import importlib
import json
import re
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import ee
import mlflow
import numpy as np

import dataset_loader as dl
import gee_session
import mapbiomas_legend

tiles = importlib.import_module("35_assemble_tiles")

OUT_DIR = dl.REPO_ROOT / "data" / "study_area" / "label_correction"
PULL_DIR = OUT_DIR / "canopy"
LABEL_DIR = OUT_DIR / "labels"
README = OUT_DIR / "README.md"
PREREG_PATH = OUT_DIR / "preregistration.json"
STATS_PATH = OUT_DIR / "stats.json"
SPLIT_PATH = dl.REPO_ROOT / "data" / "study_area" / "unet_selection" / "final_split.json"
EXPERIMENT_NAME = "phase1-label-correction"

CANOPY_ASSET = "projects/meta-forest-monitoring-okw37/assets/CanopyHeight"
HEIGHTS_M = [2, 3, 5]  # 3 m is the rule; 2 and 5 m only report how many cells would change
HEIGHT_M = 3
COVER = 0.25
OTHER, BOSQUE, MONTE_RALO = 0, 1, 4
WORKERS = 32  # under Earth Engine's default limit of 40 concurrent requests


def preregistered_text():
    text = README.read_text()
    return text[:re.search(r"^## Results", text, re.M).start()]


def preregister():
    if PREREG_PATH.exists():
        sys.exit("already pre-registered")
    digest = hashlib.sha256(preregistered_text().encode()).hexdigest()
    mlflow.set_experiment(EXPERIMENT_NAME)
    with mlflow.start_run(run_name="preregistration"):
        mlflow.log_param("readme_sha256", digest)
        mlflow.log_artifact(str(README))
    PREREG_PATH.write_text(json.dumps({"sha256": digest, "utc": datetime.now(timezone.utc).isoformat()}, indent=2))
    print(f"pre-registered {README} sha256={digest}")


def check_preregistration():
    if hashlib.sha256(preregistered_text().encode()).hexdigest() != json.loads(PREREG_PATH.read_text())["sha256"]:
        sys.exit("pre-registered part of README changed since preregistration -- refusing to run")


def correct(label, share, other_year_forest, cover=COVER):
    """label: 0 other, 1 bosque, 2 pasto, 3 cultivo; share: NaN where the product has no data."""
    out = label.copy()
    forest = label == BOSQUE
    out[forest & (share < cover)] = MONTE_RALO
    out[forest & (np.isnan(share) | ~other_year_forest)] = OTHER
    return out


_thread = threading.local()


def canopy_image():
    """Built once per thread: each expression is the same for every tile."""
    if not hasattr(_thread, "image"):
        collection = ee.ImageCollection(CANOPY_ASSET)
        height = collection.mosaic().setDefaultProjection(collection.first().projection())
        bands = ee.Image.cat([height.gte(h).rename(f"share_{h}") for h in HEIGHTS_M])
        shares = bands.reduceResolution(ee.Reducer.mean(), maxPixels=2048).unmask(-1).toFloat()
        _thread.image = {p: shares.addBands(tiles.label_image(p).eq(BOSQUE).rename("other_year_forest"))
                         for p in tiles.assemble.PERIODS}
    return _thread.image


def stem(row):
    return Path(row["path"]).stem


def pull_tile(row):
    path = PULL_DIR / f"{stem(row)}.npz"
    if path.exists():
        return
    other_year = next(p for p in tiles.assemble.PERIODS if p != row["period"])
    pixels = ee.data.computePixels({
        "expression": canopy_image()[other_year], "fileFormat": "NUMPY_NDARRAY",
        "grid": tiles.grid(int(row["epsg"]), int(row["x0"]), int(row["y0"]), 30, tiles.LABEL_PX)})
    shares = np.stack([pixels[f"share_{h}"] for h in HEIGHTS_M]).astype(np.float32)
    shares[shares < 0] = np.nan
    partial = path.with_name(f"{path.stem}.partial.npz")
    np.savez_compressed(partial, shares=shares, other_year_forest=pixels["other_year_forest"].astype(bool))
    partial.rename(path)


def pull(rows):
    gee_session.init()
    PULL_DIR.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(WORKERS) as pool:
        for n, _ in enumerate(pool.map(pull_tile, rows), 1):
            if n % 200 == 0 or n == len(rows):
                print(f"  {n}/{len(rows)} tiles", flush=True)


def write(rows, split):
    LABEL_DIR.mkdir(parents=True, exist_ok=True)
    names = {**mapbiomas_legend.CLASS_NAMES, MONTE_RALO: "monte_ralo"}
    counts, reasons = {}, {}
    for row in rows:
        label = np.load(dl.REPO_ROOT / row["path"])["label"]
        canopy = np.load(PULL_DIR / f"{stem(row)}.npz")
        share = dict(zip(HEIGHTS_M, canopy["shares"]))
        other = canopy["other_year_forest"]
        corrected = {h: correct(label, share[h], other) for h in HEIGHTS_M}
        np.savez_compressed(LABEL_DIR / f"{stem(row)}.npz", label=corrected[HEIGHT_M])

        group = split[row["path"]]
        c = counts.setdefault(group, {}).setdefault(row["period"], {n: 0 for n in names.values()})
        for k, name in names.items():
            c[name] += int((corrected[HEIGHT_M] == k).sum())
        forest = label == BOSQUE
        r = reasons.setdefault(row["period"], dict.fromkeys(
            ["forest_before", "kept", "to_monte_ralo", "ignored_one_year", "ignored_no_height",
             *[f"differs_at_{h}m" for h in HEIGHTS_M if h != HEIGHT_M]], 0))
        r["forest_before"] += int(forest.sum())
        r["kept"] += int((forest & (corrected[HEIGHT_M] == BOSQUE)).sum())
        r["to_monte_ralo"] += int((forest & (corrected[HEIGHT_M] == MONTE_RALO)).sum())
        r["ignored_one_year"] += int((forest & ~other).sum())
        r["ignored_no_height"] += int((forest & other & np.isnan(share[HEIGHT_M])).sum())
        for h in HEIGHTS_M:
            if h != HEIGHT_M:
                r[f"differs_at_{h}m"] += int((corrected[h] != corrected[HEIGHT_M]).sum())
        assert np.array_equal(label[~forest], corrected[HEIGHT_M][~forest])
    for r in reasons.values():
        assert r["forest_before"] == r["kept"] + r["to_monte_ralo"] + r["ignored_one_year"] + r["ignored_no_height"]
    stats = {"tiles": len(rows), "height_m": HEIGHT_M, "cover": COVER, "cells_by_split_and_year": counts, "forest_cells": reasons}
    STATS_PATH.write_text(json.dumps(stats, indent=2))
    mlflow.set_experiment(EXPERIMENT_NAME)
    with mlflow.start_run(run_name="write_labels"):
        mlflow.log_params({"height_m": HEIGHT_M, "cover": COVER, "canopy_asset": CANOPY_ASSET})
        mlflow.log_dict(stats, "stats.json")
    print(json.dumps(stats, indent=2))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("step", choices=["preregister", "pull", "write"])
    parser.add_argument("--limit", type=int, help="pull only the first N tiles (timing run)")
    args = parser.parse_args()
    if args.step == "preregister":
        return preregister()
    check_preregistration()
    split = json.loads(SPLIT_PATH.read_text())
    rows = [r for r in dl.load_tile_manifest() if split[r["path"]] != "buffer"]  # buffer tiles are used by no step
    if args.step == "pull":
        pull(rows[:args.limit])
    else:
        write(rows, split)


if __name__ == "__main__":
    main()
