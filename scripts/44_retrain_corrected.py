"""Retrains the selected U-Net and Random Forest on the corrected labels, four classes
(phase1-forest-definition-labels, D4). Configurations, split, seeds and comparison rule are fixed in
data/study_area/label_correction/README.md, hashed before the labels were made.

One seed of one model per call, so a stopped session loses one run: `unet` and `rf` train and score
validation, `compare` applies the rule, and only then `test` scores each seed once. The U-Net is
scored on test from its checkpoint; the Random Forest is refitted, since it repeats exactly.

Usage: .venv/bin/python scripts/44_retrain_corrected.py unet|rf|test-unet|test-rf SEED
       .venv/bin/python scripts/44_retrain_corrected.py compare|summary|smoke"""

import importlib
import json
import sys

import mlflow
import numpy as np
from torch.utils.data import DataLoader

import classifier_report
import dataset_loader as dl

dl.use_corrected_labels()
correction = importlib.import_module("43_correct_forest_labels")
selection = importlib.import_module("38_unet_selection")
unet, train_rf = selection.unet, selection.train_rf

OUT_DIR = dl.REPO_ROOT / "data" / "study_area" / "unet_retrained"
RESULTS_PATH = OUT_DIR / "results.json"
EXPERIMENT_NAME = "phase1-unet-retrained"
SEEDS = selection.selection.SEEDS


def checkpoint_path(seed):
    return OUT_DIR / f"unet_checkpoint_seed{seed}.pt"


def load_results():
    return json.loads(RESULTS_PATH.read_text()) if RESULTS_PATH.exists() else {}


def save(results):
    partial = RESULTS_PATH.with_suffix(".partial")
    partial.write_text(json.dumps(results, indent=2))
    partial.replace(RESULTS_PATH)


def chosen():
    """The configurations of the three-class selection."""
    return json.loads(selection.RESULTS_PATH.read_text())["selection"]


def scores(cm):
    dice, macro = classifier_report.dice_from_counts(classifier_report.counts_from_confusion(cm))
    iou = np.diag(cm) / np.maximum(cm.sum(axis=0) + cm.sum(axis=1) - np.diag(cm), 1)
    return {"macro_dice": float(macro), "dice": dict(zip(dl.CLASS_NAMES, dice.tolist())),
            "iou": dict(zip(dl.CLASS_NAMES, iou.tolist())), "confusion": cm.tolist()}


def score_unet(model, rows, device):
    model.eval()
    cm = 0
    for images, labels in DataLoader(dl.TileDataset(rows, 192), batch_size=8):
        cm = cm + classifier_report.confusion(unet.predict_full(model, images, device).argmax(1).numpy(), labels.numpy())
    return scores(cm)


def score_rf(rf, rows):
    cm = 0
    for row in rows:
        image, label = dl.load_tile(row["path"])
        cells = dl.tile_to_float(image).reshape(64, 3, 64, 3, 26).mean(axis=(1, 3))
        cm = cm + classifier_report.confusion(rf.predict(cells.reshape(-1, 26)).reshape(label.shape), label)
    return scores(cm)


def fit_rf(data, seed):
    # Each tile is read once: caching them would hold GBs in memory while the forest is built
    dl._load_full_tile = getattr(dl._load_full_tile, "__wrapped__", dl._load_full_tile)
    return train_rf.train_tiles(data["train"], seed=seed, max_samples=selection.pilot_decisions()["rf_max_samples"], **chosen()["rf"])


def record(results, stage, model, seed, run):
    results.setdefault(stage, {}).setdefault(model, {})[str(seed)] = run
    save(results)
    mlflow.set_experiment(EXPERIMENT_NAME)
    with mlflow.start_run(run_name=f"{stage}_{model}_seed{seed}"):
        mlflow.log_params({"stage": stage, "model": model, "seed": seed})
        mlflow.log_metric(f"{stage}_macro_dice", run["macro_dice"])
        mlflow.log_dict(run, "run.json")
    print(f"{stage} {model} seed {seed}: macro Dice {run['macro_dice']:.4f} {({k: round(v, 3) for k, v in run['dice'].items()})}", flush=True)


def validate(model_name, seed):
    results = load_results()
    if str(seed) in results.get("val", {}).get(model_name, {}):
        return print(f"val {model_name} seed {seed}: already done")
    selection.check_hardware(results)
    data = selection.splits()
    if model_name == "rf":
        return record(results, "val", "rf", seed, score_rf(fit_rf(data, seed), data["val"]))
    model, device, history = unet.train(data["train"], data["val"], seed=seed, max_epochs=chosen()["unet_max_epochs"],
                                        patience=selection.pilot_decisions()["patience"], random_window=True, **chosen()["unet"])
    unet.save_checkpoint(model, seed, path=checkpoint_path(seed))
    best_epoch, stop_epoch = unet.epochs(history)
    record(results, "val", "unet", seed, {**score_unet(model, data["val"], device), "best_epoch": best_epoch, "stop_epoch": stop_epoch})


def macro(results, stage, model):
    runs = results.get(stage, {}).get(model, {})
    missing = [s for s in SEEDS if str(s) not in runs]
    if missing:
        sys.exit(f"{stage} {model}: seeds {missing} still to run")
    return [runs[str(s)]["macro_dice"] for s in SEEDS]


def comparison(results, stage):
    u, rf = macro(results, stage, "unet"), macro(results, stage, "rf")
    pooled = float(np.sqrt((np.var(u, ddof=1) + np.var(rf, ddof=1)) / 2))
    diff = float(np.mean(u) - np.mean(rf))
    return {"unet_mean": float(np.mean(u)), "unet_std": float(np.std(u, ddof=1)), "rf_mean": float(np.mean(rf)),
            "rf_std": float(np.std(rf, ddof=1)), "unet_minus_rf": diff, "pooled_std": pooled, "unet_better": diff > pooled}


def compare():
    results = load_results()
    results["comparison"] = comparison(results, "val")
    save(results)
    print(json.dumps(results["comparison"], indent=1))


def test(model_name, seed):
    results = load_results()
    if "comparison" not in results:
        sys.exit("run compare first: the test split is read after the comparison")
    if str(seed) in results.get("test", {}).get(model_name, {}):
        return print(f"test {model_name} seed {seed}: already done")
    selection.check_hardware(results)
    data = selection.splits()
    if model_name == "rf":
        return record(results, "test", "rf", seed, score_rf(fit_rf(data, seed), data["test"]))
    model, device = unet.load_checkpoint(checkpoint_path(seed))
    record(results, "test", "unet", seed, score_unet(model, data["test"], device))


def summary():
    results = load_results()
    results["test_summary"] = comparison(results, "test")
    save(results)
    print(json.dumps(results["test_summary"], indent=1))


def smoke():
    """Both models, briefly, on a few tiles: checks a machine before the real runs and saves nothing."""
    data = selection.splits()
    train, val = data["train"][:64], data["val"][:16]
    model, device, _ = unet.train(train, val, seed=42, max_epochs=2, random_window=True, verbose=False, **chosen()["unet"])
    print(f"unet on {device}: {score_unet(model, val, device)['dice']}")
    rf = train_rf.train_tiles(train, seed=42, max_samples=25000, **{**chosen()["rf"], "n_estimators": 20})
    print(f"rf: {score_rf(rf, val)['dice']}")


if __name__ == "__main__":
    correction.check_preregistration()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    step = sys.argv[1]
    if step in ("compare", "summary", "smoke"):
        {"compare": compare, "summary": summary, "smoke": smoke}[step]()
    else:
        {"unet": validate, "rf": validate, "test-unet": test, "test-rf": test}[step](step.removeprefix("test-"), int(sys.argv[2]))
