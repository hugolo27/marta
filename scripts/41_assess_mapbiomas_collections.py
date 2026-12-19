"""MapBiomas Chaco Collection 5 vs. MapBiomas Paraguay Collection 3 as assessed maps
(phase1-accuracy-assessment, section 8). Both collections are read at the native 30 m pixel holding
each reference point, remapped to forest/non-forest and scored against the same blind reference
with the same estimators as the U-Net: AOI with the stored strata (28_assess_aoi_accuracy.py),
held-out regions with their WorldCover strata (30_assess_heldout_accuracy.py). The training labels
don't change.
Paraguay Col. 3 is remapped with the Chaco forest codes (3, 4, 6, 45): the Col. 2 ATBD (Table 2)
maps Chaco's closed, open and flooded woodland to the same "Woody Natural Vegetation" classes, and
in the Chaco the integration keeps the Chaco classification. A code with no assignment stops the run.
A point with no value in a collection (masked pixel) is reported as unclassified, not guessed.
Agreement over the AOI, on the U-Net map's 30 m cells: share with the same forest/non-forest class
per date, and share of each collection's 2019-2023 loss the other also marks. A cell with no value in
either collection is left out. The disagreement map is saved next to the results.
Usage: .venv/bin/python scripts/41_assess_mapbiomas_collections.py"""

import importlib
import json
from pathlib import Path

import ee
import matplotlib.pyplot as plt
import mlflow
import numpy as np

import gee_session
import mapbiomas_legend as ml
import reference_labels as rl
import tile_inference

aoi_acc = importlib.import_module("28_assess_aoi_accuracy")
heldout_acc = importlib.import_module("30_assess_heldout_accuracy")
classify_aoi = importlib.import_module("18_classify_aoi_temporal")

REPO_ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = REPO_ROOT / "data" / "study_area" / "accuracy_assessment"
COLLECTIONS = {
    "mapbiomas_chaco_c5": ml.MAPBIOMAS_ASSET,
    "mapbiomas_paraguay_c3": "projects/mapbiomas-public/assets/paraguay/lulc/collection3/mapbiomas_paraguay_collection3_coverage_v1",
}
REGIONS = ["filadelfia", "bahia_negra", "pozo_colorado"]
# Paraguay Col. 3 recodes water 26 -> 33 (asset property class_remap "22->25, 26->33")
PARAGUAY_NONFOREST = [33]
NODATA = -1
# disagreement map: 0 = outside the AOI or no value
DATE_CODES = {"both_forest": 1, "both_nonforest": 2, "chaco_forest_paraguay_not": 3, "paraguay_forest_chaco_not": 4}
LOSS_CODES = {"both_loss": 1, "chaco_loss_only": 2, "paraguay_loss_only": 3}


def to_forest(code):
    if code is None:
        return ""
    if code not in ml.BOSQUE + ml.PASTO + ml.CULTIVO + ml.OTHER + PARAGUAY_NONFOREST:
        raise ValueError(f"code {code} has no forest/non-forest assignment")
    return "forest" if code in ml.BOSQUE else "nonforest"


def sample(asset, rows, dates):
    fc = ee.FeatureCollection([ee.Feature(ee.Geometry.Point(float(r["lon"]), float(r["lat"])), {"point_id": r["point_id"]}) for r in rows])
    img = ee.Image(asset).select([f"classification_{d}" for d in dates])
    feats = img.reduceRegions(fc, ee.Reducer.first().forEachBand(img), 30).getInfo()["features"]
    return {f["properties"]["point_id"]: {d: f["properties"].get(f"classification_{d}") for d in dates} for f in feats}


def assess_aoi(codes):
    points = aoi_acc.load_points()
    n_strata = {p["stratum"]: int(p["N_h"]) for p in points}
    out = {}
    for date in [d for d in aoi_acc.DATES if any(p[f"ref_{d}"] for p in points)]:
        pts = [{**p, f"map_{date}": to_forest(codes[p["point_id"]][date])} for p in points]
        used = [p for p in pts if p[f"ref_{date}"] and p[f"map_{date}"]]
        out[date] = {
            "cdm": aoi_acc.per_date_accuracy(used, date, n_strata, lambda r: r["label"])[3],
            "frel_secondary": aoi_acc.per_date_accuracy(used, date, n_strata, rl.frel_label)[3],
            "n_unclassified_by_map": sum(bool(p[f"ref_{date}"]) and not p[f"map_{date}"] for p in pts),
        }
    return out


def assess_region(name, codes):
    design = {r["point_id"]: r for r in aoi_acc.read_csv(OUT_DIR / f"heldout_{name}_sample_design.csv")}
    labels = {r["point_id"]: r for r in aoi_acc.read_csv(OUT_DIR / f"heldout_{name}_sample.csv")}
    refs = {pid: rl.parse(labels[pid], "2023") for pid in design}
    mapped = {pid: to_forest(codes[pid]["2023"]) for pid in design}
    used = [pid for pid in design if refs[pid] and mapped[pid]]
    n_strata = {d["stratum"]: int(d["N_h"]) for d in design.values()}
    mp = [mapped[p] for p in used]
    return {
        "n_used": len(used),
        "n_unclassified_by_map": sum(bool(refs[p]) and not mapped[p] for p in design),
        "cdm": heldout_acc.accuracy(used, [refs[p]["label"] for p in used], mp, design, n_strata)[1],
        "frel_secondary": heldout_acc.accuracy(used, [rl.frel_label(refs[p]) for p in used], mp, design, n_strata)[1],
    }


def forest_cells(grid, asset, date):
    from_codes = ml.BOSQUE + ml.PASTO + ml.CULTIVO + ml.OTHER + PARAGUAY_NONFOREST
    to_codes = [1] * len(ml.BOSQUE) + [0] * (len(from_codes) - len(ml.BOSQUE))
    img = (ee.Image(asset).select(f"classification_{date}").remap(from_codes, to_codes, defaultValue=NODATA)
           .unmask(NODATA).toInt16())
    return tile_inference.label_cells(grid, img).astype(np.int64)


def aoi_agreement(dates):
    meta = json.loads((REPO_ROOT / "data" / "study_area" / "aoi_classified_grid_meta.json").read_text())
    grid = tile_inference.grid_from_meta(meta)
    inside = tile_inference.inside_mask(grid, classify_aoi.load_aoi_geom_wgs84())
    forest = {d: [forest_cells(grid, a, d) for a in COLLECTIONS.values()] for d in dates}
    valid = inside & np.all([f != NODATA for fs in forest.values() for f in fs], axis=0)
    out, maps = {"n_cells_inside": int(inside.sum()), "n_cells_valid": int(valid.sum())}, {}
    for d, (chaco, py) in forest.items():
        cases = {"both_forest": (chaco == 1) & (py == 1), "both_nonforest": (chaco == 0) & (py == 0),
                 "chaco_forest_paraguay_not": (chaco == 1) & (py == 0), "paraguay_forest_chaco_not": (chaco == 0) & (py == 1)}
        out[d] = {k: float((m & valid).sum() / valid.sum()) for k, m in cases.items()}
        out[d]["same_class"] = out[d]["both_forest"] + out[d]["both_nonforest"]
        maps[d] = np.zeros(valid.shape, dtype=np.uint8)
        for k, m in cases.items():
            maps[d][m & valid] = DATE_CODES[k]
    loss = [(forest[dates[0]][i] == 1) & (forest[dates[-1]][i] == 0) & valid for i in range(2)]
    both = loss[0] & loss[1]
    out["loss"] = {"chaco_ha": float(loss[0].sum() * aoi_acc.PIXEL_HA), "paraguay_ha": float(loss[1].sum() * aoi_acc.PIXEL_HA),
                   "both_ha": float(both.sum() * aoi_acc.PIXEL_HA),
                   "chaco_loss_also_in_paraguay": float(both.sum() / loss[0].sum()) if loss[0].any() else None,
                   "paraguay_loss_also_in_chaco": float(both.sum() / loss[1].sum()) if loss[1].any() else None}
    maps["loss"] = np.zeros(valid.shape, dtype=np.uint8)
    maps["loss"][both] = LOSS_CODES["both_loss"]
    maps["loss"][loss[0] & ~loss[1]] = LOSS_CODES["chaco_loss_only"]
    maps["loss"][loss[1] & ~loss[0]] = LOSS_CODES["paraguay_loss_only"]
    return out, maps


def save_maps(maps):
    np.savez_compressed(OUT_DIR / "mapbiomas_collections_disagreement.npz", **{f"map_{k}": v for k, v in maps.items()})
    date_cmap = plt.matplotlib.colors.ListedColormap(["white", "#2e7d32", "#d7ccc8", "#1565c0", "#e65100"])
    loss_cmap = plt.matplotlib.colors.ListedColormap(["white", "#c62828", "#1565c0", "#e65100"])
    fig, axes = plt.subplots(1, len(maps), figsize=(4 * len(maps), 8))
    for ax, (k, m) in zip(axes, maps.items()):
        is_loss = k == "loss"
        ax.imshow(m, cmap=loss_cmap if is_loss else date_cmap, vmin=0, vmax=3 if is_loss else 4, interpolation="nearest")
        ax.set_title("loss 2019-2023" if is_loss else k)
        ax.axis("off")
    labels = [("both forest", "#2e7d32"), ("both non-forest", "#d7ccc8"), ("Chaco forest only / Chaco loss only", "#1565c0"),
              ("Paraguay forest only / Paraguay loss only", "#e65100"), ("both loss", "#c62828")]
    fig.legend(handles=[plt.matplotlib.patches.Patch(color=c, label=l) for l, c in labels], loc="lower center", ncol=3)
    fig.savefig(OUT_DIR / "mapbiomas_collections_disagreement.png", dpi=150, bbox_inches="tight")


def main():
    gee_session.init()
    aoi_rows = aoi_acc.read_csv(OUT_DIR / "aoi_sample.csv")
    region_rows = {r: aoi_acc.read_csv(OUT_DIR / f"heldout_{r}_sample.csv") for r in REGIONS}
    results = {"assets": COLLECTIONS, "forest_codes": ml.BOSQUE, "collections": {}}
    for name, asset in COLLECTIONS.items():
        aoi_codes = sample(asset, aoi_rows, aoi_acc.DATES)
        res = {"aoi": assess_aoi(aoi_codes)}
        for r in REGIONS:
            res[r] = assess_region(r, sample(asset, region_rows[r], ["2023"]))
        results["collections"][name] = res
        for area, a in res.items():
            for date, e in (a.items() if area == "aoi" else [("2023", a)]):
                cdm, frel = e["cdm"], e["frel_secondary"]
                print(f"{name} {area} {date}: CDM OA={cdm['overall_accuracy']['estimate']:.3f} "
                      f"[{cdm['overall_accuracy']['ci95_low']:.3f}, {cdm['overall_accuracy']['ci95_high']:.3f}], "
                      f"FREL OA={frel['overall_accuracy']['estimate']:.3f}, unclassified={e['n_unclassified_by_map']}")
    results["aoi_agreement"], maps = aoi_agreement(aoi_acc.DATES)
    save_maps(maps)
    print("AOI agreement:", json.dumps(results["aoi_agreement"]))

    out_path = OUT_DIR / "mapbiomas_collections_results.json"
    out_path.write_text(json.dumps(results, indent=2))
    mlflow.set_experiment(aoi_acc.EXPERIMENT_NAME)
    with mlflow.start_run(run_name="assess_mapbiomas_collections"):
        for name, res in results["collections"].items():
            for date, e in res["aoi"].items():
                mlflow.log_metric(f"oa_aoi_{date}_{name}", e["cdm"]["overall_accuracy"]["estimate"])
            for r in REGIONS:
                mlflow.log_metric(f"oa_{r}_{name}", res[r]["cdm"]["overall_accuracy"]["estimate"])
        mlflow.log_artifact(str(out_path))
        mlflow.log_artifact(str(OUT_DIR / "mapbiomas_collections_disagreement.png"))


if __name__ == "__main__":
    main()
