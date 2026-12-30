"""CBERS-4A vs. Esri pilot for phase1-accuracy-assessment (design "Pilot: CBERS-4A against Esri").
Joins the two blind passes (pilot_cbers.csv, C ids; pilot_esri.csv, E ids) through pilot_key.csv
and scores forest/non-forest agreement against the bar fixed before labeling (27 of 30, from the
88% interpreter agreement of Pengra et al. 2020, our adaptation). The Wilson interval is the
score interval of Wilson (1927). Writes pilot_cbers_results.json and logs it to MLflow.
Usage: .venv/bin/python scripts/39_pilot_imagery_source.py"""

import csv
import json
import math
from collections import Counter
from pathlib import Path

import mlflow

import reference_labels

REPO_ROOT = Path(__file__).resolve().parents[1]
PILOT_DIR = REPO_ROOT / "data" / "study_area" / "accuracy_assessment" / "pilot_cbers"
EXPERIMENT_NAME = "phase1-accuracy-assessment"
DATE = "2023"
BAR = 27
Z = 1.96


def wilson(k, n):
    p = k / n
    mid = (p + Z**2 / (2 * n)) / (1 + Z**2 / n)
    half = Z * math.sqrt(p * (1 - p) / n + Z**2 / (4 * n**2)) / (1 + Z**2 / n)
    return mid - half, mid + half


def load(name, key):
    with (PILOT_DIR / name).open() as f:
        return {key[r["point_id"]]: reference_labels.parse(r, DATE) for r in csv.DictReader(f)}


def main():
    with (PILOT_DIR / "pilot_key.csv").open() as f:
        key = dict(csv.reader(f))
    cbers, esri = load("pilot_cbers.csv", key), load("pilot_esri.csv", key)
    assert cbers.keys() == esri.keys(), "the two passes cover different points"
    pairs = {p: (cbers[p], esri[p]) for p in sorted(cbers) if cbers[p] and esri[p]}
    agree = sum(c["label"] == e["label"] for c, e in pairs.values())
    lo, hi = wilson(agree, len(pairs))
    results = {
        "n_points": len(cbers), "n_both_labeled": len(pairs), "agree": agree, "bar": BAR, "passed": agree >= BAR,
        "agreement": agree / len(pairs), "wilson_95": [lo, hi],
        "label_matrix_cbers_x_esri": {f"{c}|{e}": n for (c, e), n in Counter((c["label"], e["label"]) for c, e in pairs.values()).items()},
        "crown_matrix_cbers_x_esri": {f"{c}|{e}": n for (c, e), n in Counter((c["crown"], e["crown"]) for c, e in pairs.values()).items()},
        "disagreements": [{"point_id": p, "crown_cbers": c["crown"], "crown_esri": e["crown"],
                           "near_cbers": c["near_threshold"], "near_esri": e["near_threshold"]}
                          for p, (c, e) in pairs.items() if c["label"] != e["label"]],
    }
    out = PILOT_DIR / "pilot_cbers_results.json"
    out.write_text(json.dumps(results, indent=2))
    print(f"{agree}/{len(pairs)} agree ({agree / len(pairs):.0%}, Wilson 95% {lo:.0%}-{hi:.0%}), bar {BAR}: "
          f"{'passed' if results['passed'] else 'not met'}")

    mlflow.set_experiment(EXPERIMENT_NAME)
    with mlflow.start_run(run_name="pilot_cbers_vs_esri"):
        mlflow.log_params({"date": DATE, "bar": BAR, "n_points": len(cbers)})
        mlflow.log_metrics({"agree": agree, "agreement": results["agreement"], "wilson_lo": lo, "wilson_hi": hi})
        for name in ("pilot_cbers.csv", "pilot_esri.csv", "pilot_key.csv", "pilot_cbers_results.json"):
            mlflow.log_artifact(str(PILOT_DIR / name))


if __name__ == "__main__":
    main()
