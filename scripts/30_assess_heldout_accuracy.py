"""Held-out accuracy for phase1-accuracy-assessment (task 6.3), two steps:
  classify -- classifies each held-out reference point with the operational U-Net (seed 42, the
              checkpoint behind the AOI map) on the 2023 dry and wet composites: the windows
              that cover the point in the region's wall-to-wall grid (tile_inference), so the
              class is the wall-to-wall one without classifying the whole region. Writes heldout_<region>_map.csv, a join file kept out of sight
              while labeling. Before 2026-12-07 this step used the 33x33 patch CNN.
  assess   -- once heldout_<region>_sample.csv is interpreted, scores 2023 forest/non-forest with
              the Stehman (2014) estimator (strata are WorldCover, not our map) and the 90% bar.
A point whose cell has a gap pixel is reported as unclassified, not guessed, as in tile_inference.
Usage: .venv/bin/python scripts/30_assess_heldout_accuracy.py classify|assess"""

import csv
import importlib
import json
import sys
from pathlib import Path

import mlflow
from pyproj import Transformer
from shapely.geometry import box

import accuracy_stats as st
import dataset_loader as dl
import gee_session
import reference_labels as rl
import s2_utils
import tile_inference

assemble = importlib.import_module("08_assemble_dataset")
unet = importlib.import_module("36_train_unet")

REPO_ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = REPO_ROOT / "data" / "study_area" / "accuracy_assessment"
EXPERIMENT_NAME = "phase1-accuracy-assessment"
PERIOD = ("2023-06-01", "2023-09-30")


def read_csv(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def classify_point(lon, lat, model, device, region):
    """The U-Net class of the 30 m cell holding the point, or None on a gap. The point gets the
    two windows per axis that cover it in the wall-to-wall grid of its region, so the result is
    that run's, without classifying the whole region."""
    epsg = tile_inference.utm_epsg(lon)
    (_, part), = [zp for zp in tile_inference.zone_parts(region) if zp[0] == epsg]
    full = tile_inference.area_grid(epsg, part, model.tile_px)
    step = model.tile_px // 2
    x, y = Transformer.from_crs("EPSG:4326", f"EPSG:{epsg}", always_xy=True).transform(lon, lat)
    r0 = (int((full["y0"] - y) // 10) // step - 1) * step
    c0 = (int((x - full["x0"]) // 10) // step - 1) * step
    grid = {**full, "x0": full["x0"] + c0 * 10, "y0": full["y0"] - r0 * 10, "width": 3 * step, "height": 3 * step}
    composite, channels = s2_utils.build_season_composite(tile_inference.grid_region(full), *PERIOD, "drywet", reproject=False)
    (probs,), gap = tile_inference.classify(tile_inference.gee_fetcher(grid, composite, channels), grid,
                                            unets=[tile_inference.unet_predictor(model, device)])
    row, col = int((grid["y0"] - y) // 30), int((x - grid["x0"]) // 30)
    return None if gap[row, col] else int(probs[:, row, col].argmax())


def classify_region(name, model, device):
    points = read_csv(OUT_DIR / f"heldout_{name}_sample_design.csv")
    (lon, lat), (dlon, dlat) = assemble.HELDOUT_REGIONS[name]["center"], assemble.HELDOUT_REGIONS[name]["half_width_deg"]
    region = box(lon - dlon, lat - dlat, lon + dlon, lat + dlat)
    forest_id = dl.CLASS_NAMES.index("bosque")
    out = []
    for p in points:
        pred = classify_point(float(p["lon"]), float(p["lat"]), model, device, region)
        if pred is None:
            out.append({"point_id": p["point_id"], "map_class": "", "map_2023": "", "reason": "gap"})
        else:
            out.append({"point_id": p["point_id"], "map_class": dl.CLASS_NAMES[pred], "map_2023": "forest" if pred == forest_id else "nonforest"})
    with open(OUT_DIR / f"heldout_{name}_map.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["point_id", "map_class", "map_2023", "reason"])
        w.writeheader()
        w.writerows(out)
    n_ok = sum(bool(o["map_2023"]) for o in out)
    print(f"{name}: {n_ok}/{len(points)} classified, {len(points) - n_ok} unclassified (gap)")


def accuracy(used, ref, mp, design, n_strata):
    e = st.stehman([design[p]["stratum"] for p in used], ref, mp, n_strata, classes=list(rl.LABELS))
    ci = lambda v, s: {"estimate": float(v), "ci95_low": float(v - st.Z95 * s), "ci95_high": float(v + st.Z95 * s)}
    return e, {
        "overall_accuracy": ci(e["oa"], e["se_oa"]),
        "users_accuracy": {c: ci(u, s) for c, u, s in zip(rl.LABELS, e["ua"], e["se_ua"])},
        "producers_accuracy": {c: ci(u, s) for c, u, s in zip(rl.LABELS, e["pa"], e["se_pa"])},
    }


def load_labels(name):
    labels = {r["point_id"]: r for r in read_csv(OUT_DIR / f"heldout_{name}_sample.csv")}
    adjudication = OUT_DIR / f"heldout_{name}_adjudication.csv"
    if adjudication.exists():
        for a in read_csv(adjudication):
            for f in rl.DATE_FIELDS:
                if a.get(f, "").strip():
                    labels[a["point_id"]][f"{f}_2023"] = a[f]
    return labels


def assess_region(name):
    design = {r["point_id"]: r for r in read_csv(OUT_DIR / f"heldout_{name}_sample_design.csv")}
    labels = load_labels(name)
    mapped = {r["point_id"]: r for r in read_csv(OUT_DIR / f"heldout_{name}_map.csv")}

    refs = {pid: rl.parse(labels[pid], "2023") for pid in design}
    used = [pid for pid in design if refs[pid] and mapped[pid]["map_2023"]]
    n_strata = {d["stratum"]: int(d["N_h"]) for d in design.values()}
    mp = [mapped[p]["map_2023"] for p in used]
    ref = [refs[p]["label"] for p in used]
    e, cdm = accuracy(used, ref, mp, design, n_strata)
    result = {
        "n_points": len(design), "n_used": len(used),
        "n_uninterpretable": sum(refs[p] is None for p in design),
        "n_unclassified_by_map": sum(not mapped[p]["map_2023"] for p in design),
        **cdm, "meets_90": bool(e["oa"] >= st.VM0007_MIN_OA), "vm0007_gate": st.vm0007_gate(ref, mp, e["oa"], rl.LABELS),
        "frel_secondary": accuracy(used, [rl.frel_label(refs[p]) for p in used], mp, design, n_strata)[1],
    }
    print(f"{name}: OA={e['oa']:.3f} ± {st.Z95 * e['se_oa']:.3f} (n={len(used)}), meets 90%: {result['meets_90']}, "
          f"FREL OA={result['frel_secondary']['overall_accuracy']['estimate']:.3f}")
    return result


def main():
    step = sys.argv[1]
    if step == "classify":
        gee_session.init()
        model, device = unet.load_checkpoint()
        for name in assemble.HELDOUT_REGIONS:
            classify_region(name, model, device)
        return
    results = {name: assess_region(name) for name in assemble.HELDOUT_REGIONS}
    out_path = OUT_DIR / "heldout_accuracy_results.json"
    out_path.write_text(json.dumps(results, indent=2))
    mlflow.set_experiment(EXPERIMENT_NAME)
    with mlflow.start_run(run_name="assess_heldout_accuracy"):
        for name, r in results.items():
            mlflow.log_metric(f"oa_{name}", r["overall_accuracy"]["estimate"])
        mlflow.log_artifact(str(out_path))


if __name__ == "__main__":
    main()
