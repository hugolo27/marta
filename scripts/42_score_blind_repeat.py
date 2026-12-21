"""Interpreter consistency and adjudication of the 2023 blind repeat (phase1-accuracy-assessment,
tasks 4.3 and 6.2). Joins the repeat batches (repeat2023/, R ids) to the first pass through the
*_repeat_key.csv files and reports the agreement on forest/non-forest and on crown class. Every
point whose crown class differs was read a third time under new ids (adjudication2023/, A ids), and
that reading is the final label: it is written to <sample>_adjudication.csv, which 28 and 30 apply
on top of the first pass. The *_sample.csv files keep the first pass untouched.
Usage: .venv/bin/python scripts/42_score_blind_repeat.py"""

import csv
import importlib
import json
from collections import Counter
from pathlib import Path

import mlflow

import reference_labels as rl

wilson = importlib.import_module("39_pilot_imagery_source").wilson

REPO_ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = REPO_ROOT / "data" / "study_area" / "accuracy_assessment"
EXPERIMENT_NAME = "phase1-accuracy-assessment"
DATE = "2023"
SAMPLES = ["aoi", "heldout_filadelfia", "heldout_bahia_negra", "heldout_pozo_colorado"]
FIELDS = ["label", "crown", "patch", "height", "near_threshold", "narrow_strip"]
REASON = "third reading, interpreter's judgement, no visual reason noted"


def read_csv(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def agreement(pairs):
    n, same = len(pairs), sum(a["label"] == b["label"] for a, b in pairs)
    return {
        "n": n, "agree": same, "share": same / n, "wilson_95": list(wilson(same, n)),
        "frel_share": sum(rl.frel_label(a) == rl.frel_label(b) for a, b in pairs) / n,
        "crown_share": sum(a["crown"] == b["crown"] for a, b in pairs) / n,
        "label_first_x_repeat": {f"{a}|{b}": k for (a, b), k in Counter((a["label"], b["label"]) for a, b in pairs).items()},
        "crown_first_x_repeat": {f"{a}|{b}": k for (a, b), k in Counter((a["crown"], b["crown"]) for a, b in pairs).items()},
    }


def main():
    first, sample_of, key = {}, {}, {}
    for s in SAMPLES:
        for r in read_csv(OUT_DIR / f"{s}_sample.csv"):
            first[r["point_id"]], sample_of[r["point_id"]] = rl.parse(r, DATE), s
        key.update({r["repeat_id"]: r["point_id"] for r in read_csv(OUT_DIR / f"{s}_repeat_key.csv")})
    repeat, source = {}, {}
    for batch in ("esri", "cbers"):
        for r in read_csv(OUT_DIR / "repeat2023" / f"repeat2023_{batch}.csv"):
            repeat[key[r["point_id"]]], source[key[r["point_id"]]] = rl.parse(r, DATE), batch
    assert repeat.keys() == set(key.values()) and all(repeat.values()), "repeat incomplete"

    pairs = {p: (first[p], repeat[p]) for p in repeat}
    results = {"all": agreement(list(pairs.values()))}
    for b in ("esri", "cbers"):
        results[b] = agreement([v for p, v in pairs.items() if source[p] == b])
    for s in SAMPLES:
        results[s] = agreement([v for p, v in pairs.items() if sample_of[p] == s])

    adj_key = {r["adjudication_id"]: r["point_id"] for r in read_csv(OUT_DIR / "adjudication2023" / "adjudication2023_key.csv")}
    final = {adj_key[r["point_id"]]: r for b in ("esri", "cbers")
             for r in read_csv(OUT_DIR / "adjudication2023" / f"adjudication2023_{b}.csv")}
    differ = {p for p, (a, b) in pairs.items() if a["crown"] != b["crown"]}
    assert final.keys() == differ and all(rl.parse(r, DATE) for r in final.values()), "adjudication incomplete"
    sided = Counter()
    for p, r in final.items():
        crown = rl.parse(r, DATE)["crown"]
        sided["first" if crown == first[p]["crown"] else "repeat" if crown == repeat[p]["crown"] else "neither"] += 1
    results["adjudication"] = {
        "n": len(final), "third_reading_sides_with": dict(sided),
        "labels_changed_from_first": sorted(p for p, r in final.items() if r[f"label_{DATE}"] != first[p]["label"]),
    }

    for s in SAMPLES:
        with open(OUT_DIR / f"{s}_adjudication.csv", "w", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(["point_id", "date", *FIELDS, "reason"])
            for p in sorted(p for p in final if sample_of[p] == s):
                values = {k: final[p][f"{k}_{DATE}"] for k in FIELDS}
                # an empty field would keep the first pass's flag
                values["near_threshold"] = values["near_threshold"] or "no"
                w.writerow([p, DATE, *values.values(), REASON])

    out = OUT_DIR / "repeat2023" / "repeat2023_results.json"
    out.write_text(json.dumps(results, indent=2))
    for name in ("all", "esri", "cbers", *SAMPLES):
        r = results[name]
        print(f"{name}: {r['agree']}/{r['n']} ({r['share']:.1%}, Wilson 95% {r['wilson_95'][0]:.1%}-{r['wilson_95'][1]:.1%}), "
              f"FREL {r['frel_share']:.1%}, crown {r['crown_share']:.1%}")
    print("adjudication:", results["adjudication"])

    mlflow.set_experiment(EXPERIMENT_NAME)
    with mlflow.start_run(run_name="blind_repeat_2023"):
        for name in ("all", "esri", "cbers"):
            mlflow.log_metric(f"agreement_{name}", results[name]["share"])
        mlflow.log_artifact(str(out))


if __name__ == "__main__":
    main()
