import marimo

__generated_with = "0.25.2"
app = marimo.App(width="medium")


@app.cell
def _():
    import hashlib
    import json
    import os
    import shutil
    import subprocess
    import sys
    import urllib.error
    import urllib.request
    import zipfile
    from datetime import datetime, timezone
    from pathlib import Path

    import marimo as mo
    return Path, datetime, hashlib, json, mo, os, shutil, subprocess, sys, timezone, urllib, zipfile


@app.cell
def _(mo):
    mo.md(r"""
    # Retraining on the corrected labels (phase1-forest-definition-labels, task 3.3)

    Runs `scripts/44_retrain_corrected.py` on the molab GPU, one seed per process. The rules are the ones
    hashed in `data/study_area/label_correction/README.md`. The tiles are the same zip as in the
    selection; the corrected labels come with the repo.

    **prueba** trains each model briefly on a few tiles and stops, to check the session. It records no result.
    **corrida** runs everything in order: five U-Nets and five Random Forests on validation, the
    comparison, and then the test split. Each run is pushed to the `molab-state` branch, under
    `retrained_4c/`, as it ends. If the session stops, running the notebook again continues at the next one.
    """)
    return


@app.cell
def _(mo):
    drive_url = mo.ui.text(label="Drive link to tiles_used.zip", full_width=True)
    gh_token = mo.ui.text(kind="password", label="GitHub token (contents: write on hugolo27/marta)")
    mode = mo.ui.dropdown(["prueba", "corrida"], value="prueba", label="Mode")
    start = mo.ui.run_button(label="Run")
    mo.vstack([drive_url, gh_token, mode, start])
    return drive_url, gh_token, mode, start


@app.cell
def _(Path):
    REPO = Path.home() / "marta"
    STATE_DIR = Path.home() / "molab-state"
    BRANCH = "feat/phase1-reference-2019"
    STATE_BRANCH = "molab-state"
    STATE_FOLDER = "retrained_4c"
    TILES_ZIP = Path.home() / "tiles_used.zip"
    TILES_SHA256 = "1ab2579a8043b340047490cf7760643263b4f507a7e9c1172a9e8d486139933c"
    OUT_DIR = REPO / "data" / "study_area" / "unet_retrained"
    return BRANCH, OUT_DIR, REPO, STATE_BRANCH, STATE_DIR, STATE_FOLDER, TILES_SHA256, TILES_ZIP


@app.cell
def _(STATE_DIR, gh_token, json, mo, start, subprocess, sys, urllib):
    mo.stop(not start.value)
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "gdown==6.5.1", "mlflow==3.16.0", "scikit-learn==1.9.0",
                    "earthengine-api", "python-dotenv", "pyproj", "shapely"], check=True)
    token = gh_token.value.strip()
    # Fail before the 4 GB download
    _req = urllib.request.Request("https://api.github.com/repos/hugolo27/marta",
                                  headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"})
    try:
        _perms = json.loads(urllib.request.urlopen(_req).read())["permissions"]
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"GitHub rejected the token ({e.code}): copy it again, it starts with github_pat_") from None
    if not _perms["push"]:
        raise RuntimeError("the token cannot write to hugolo27/marta: give it Contents read and write")
    remote = f"https://hugolo27:{token}@github.com/hugolo27/marta.git"

    def git(*args, cwd=STATE_DIR):
        r = subprocess.run(["git", "-c", "user.name=hugolo27", "-c", "user.email=hugolo27@users.noreply.github.com",
                            *args], cwd=cwd, capture_output=True, text=True)
        if r.returncode:
            # The remote URL carries the token
            raise RuntimeError(f"git {args[0]} failed: {(r.stdout + r.stderr).replace(token, '***')}")
        return r.stdout.strip()
    return git, remote


@app.cell
def _(
    BRANCH,
    OUT_DIR,
    REPO,
    STATE_BRANCH,
    STATE_DIR,
    STATE_FOLDER,
    TILES_SHA256,
    TILES_ZIP,
    drive_url,
    git,
    hashlib,
    json,
    remote,
    shutil,
    zipfile,
):
    import gdown

    if not STATE_DIR.exists():
        git("clone", "-q", "--branch", STATE_BRANCH, remote, str(STATE_DIR), cwd=None)
    git("remote", "set-url", "origin", remote)
    git("pull", "-q")
    saved = STATE_DIR / STATE_FOLDER
    saved.mkdir(exist_ok=True)
    sessions = json.loads((saved / "sessions.json").read_text()) if (saved / "sessions.json").exists() else []

    if not REPO.exists():
        git("clone", "-q", "--branch", BRANCH, "https://github.com/hugolo27/marta.git", str(REPO), cwd=None)
    if sessions:
        # Same code for every session: the first one pinned the commit
        git("checkout", "-q", sessions[0]["commit"], cwd=REPO)
    commit = git("rev-parse", "HEAD", cwd=REPO)

    if not TILES_ZIP.exists():
        gdown.download(drive_url.value.strip(), str(TILES_ZIP), quiet=False)
    _digest = hashlib.sha256()
    with open(TILES_ZIP, "rb") as _f:
        for _chunk in iter(lambda: _f.read(1 << 24), b""):
            _digest.update(_chunk)
    if _digest.hexdigest() != TILES_SHA256:
        raise ValueError("tiles zip does not match the one built from final_split.json")
    for _zip in (TILES_ZIP, REPO / "data" / "study_area" / "label_correction" / "labels.zip"):
        with zipfile.ZipFile(_zip) as _z:
            _z.extractall(REPO)
            print(_zip.name, len(_z.namelist()), "files")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for _f in saved.iterdir():
        if _f.name == "results.json" or _f.suffix == ".pt":
            shutil.copy(_f, OUT_DIR / _f.name)
    print(f"commit {commit}, {len(sessions)} earlier sessions")
    return commit, saved, sessions


@app.cell
def _(STATE_FOLDER, git, saved, shutil):
    def push(*files):
        for f in files:
            shutil.copy(f, saved / f.name)
        git("add", STATE_FOLDER)
        if git("status", "--porcelain"):
            git("commit", "-q", "-m", f"[docs] Update {STATE_FOLDER}")
            git("push", "-q", "origin", "HEAD")
    return (push,)


@app.cell
def _(REPO, os, subprocess, sys):
    def run_44(*args):
        """Streams the output; raises if the run fails."""
        # Eight threads for the Random Forest: one tree builder per core fills molab's memory
        env = {**os.environ, "MLFLOW_DISABLE_AGENT_HINT": "1", "PYTHONPATH": str(REPO / "scripts"), "LOKY_MAX_CPU_COUNT": "8"}
        proc = subprocess.Popen([sys.executable, "-u", "scripts/44_retrain_corrected.py", *args], cwd=REPO, text=True, env=env,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        for line in proc.stdout:
            print(line, end="", flush=True)
        if proc.wait():
            raise RuntimeError(f"44 {' '.join(args)} exited with {proc.returncode}")
    return (run_44,)


@app.cell
def _(mo, mode, run_44):
    mo.stop(mode.value != "prueba")
    run_44("smoke")
    print("prueba OK: choose corrida and run again")
    return


@app.cell
def _(OUT_DIR, Path, commit, datetime, json, mo, mode, push, run_44, sessions, timezone):
    mo.stop(mode.value != "corrida")
    import torch

    _info = {"device": torch.cuda.get_device_name(0), "torch": torch.__version__, "cuda": torch.version.cuda}
    if sessions and {k: sessions[0][k] for k in _info} != _info:
        raise SystemExit(f"the runs started on {sessions[0]}, this session has {_info}: runs are never mixed")
    sessions.append({**_info, "commit": commit, "utc": datetime.now(timezone.utc).isoformat(timespec="seconds")})
    Path("sessions.json").write_text(json.dumps(sessions, indent=2))
    push(Path("sessions.json"))

    _seeds = ["42", "1", "7", "123", "2026"]
    _results = OUT_DIR / "results.json"
    for _seed in _seeds:
        run_44("unet", _seed)
        push(OUT_DIR / f"unet_checkpoint_seed{_seed}.pt", _results)
    for _step in [("rf", s) for s in _seeds] + [("compare",)] + \
                 [(m, s) for m in ("test-unet", "test-rf") for s in _seeds] + [("summary",)]:
        run_44(*_step)
        push(_results)
    print("corrida finished")
    return


if __name__ == "__main__":
    app.run()
