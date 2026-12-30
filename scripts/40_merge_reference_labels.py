"""Merge the 2023 labeling batches back into the blind samples (phase1-accuracy-assessment, tasks
4.1 and 4.10 for 2023, 6.2 without the repeat). The batches were labeled under their original ids
(ref2023_esri.csv, ref2023_cbers.csv); the 30 pilot points keep their Esri pass, joined through
pilot_key.csv, since the pilot decided Esri is the reference wherever it exists. Every label goes
through reference_labels.parse again, every 2023 point must come from exactly one batch, and a
target that already holds a different 2023 value is refused instead of overwritten.
Usage: .venv/bin/python scripts/40_merge_reference_labels.py"""

import csv
from pathlib import Path

import reference_labels as rl

REPO_ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = REPO_ROOT / "data" / "study_area" / "accuracy_assessment"
DATE = "2023"
TARGETS = ["aoi_sample.csv", "heldout_filadelfia_sample.csv", "heldout_bahia_negra_sample.csv",
           "heldout_pozo_colorado_sample.csv"]
FIELDS = [f"{f}_{DATE}" for f in rl.DATE_FIELDS] + ["uninterpretable_reason", "notes"]


def read_csv(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def batches():
    with open(OUT_DIR / "pilot_cbers" / "pilot_key.csv", newline="") as f:
        key = {r["pilot_id"]: r["point_id"] for r in csv.DictReader(f)}
    pilot = [{**r, "point_id": key[r["point_id"]]} for r in read_csv(OUT_DIR / "pilot_cbers" / "pilot_esri.csv")]
    return {"esri": read_csv(OUT_DIR / "ref2023" / "ref2023_esri.csv"),
            "cbers": read_csv(OUT_DIR / "ref2023" / "ref2023_cbers.csv"), "pilot_esri": pilot}


def main():
    labels = {}
    for name, rows in batches().items():
        for r in rows:
            assert r["point_id"] not in labels, f"{r['point_id']} is in two batches"
            rl.parse(r, DATE)
            labels[r["point_id"]] = r
    merged = []
    for target in TARGETS:
        with open(OUT_DIR / target, newline="") as f:
            reader = csv.DictReader(f)
            columns, rows = reader.fieldnames, list(reader)
        for row in rows:
            new = labels.pop(row["point_id"])
            for field in FIELDS:
                if row[field] and row[field] != new[field]:
                    raise ValueError(f"{row['point_id']} {field}: {target} has {row[field]!r}, batch has {new[field]!r}")
                row[field] = new[field]
        merged.append((target, columns, rows))
    assert not labels, f"labeled points not in any sample: {sorted(labels)}"
    # written only once every sample merged cleanly, so a failure leaves no half-merged files
    for target, columns, rows in merged:
        with open(OUT_DIR / target, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=columns)
            w.writeheader()
            w.writerows(rows)
        print(f"{target}: {sum(bool(rl.parse(r, DATE)) for r in rows)}/{len(rows)} labeled for {DATE}")


if __name__ == "__main__":
    main()
