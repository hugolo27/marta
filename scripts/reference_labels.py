"""Reference-label columns and forest definitions for phase1-accuracy-assessment.

The interpreter records, per point and date, the primary label under the case-study PD's forest
definition (CDM: >= 25% crown, >= 0.5 ha, >= 5 m potential) plus the attributes that separate it
from Paraguay's FREL definition for the Región Occidental (>= 10% crown, >= 1 ha, >= 3 m; strips
count only if >= 60 m wide). The FREL label is derived from those attributes, never interpreted a
second time. Height can't be seen on imagery, so "indeterminate" is a valid value; on the plot
design every woody point carries it, so it counts as meeting both height thresholds."""

import datetime

DATE_FIELDS = ["label", "crown", "patch", "height", "near_threshold", "narrow_strip", "imagery_source", "imagery_date"]
LABELS = ("forest", "nonforest")
CROWN = ("lt10", "10to25", "ge25")
# "plot": only the 0.5 ha square was judged, crown counted on its crosses (Bastin et al. 2017 plot design)
PATCH = ("lt0.5", "0.5to1", "ge1", "plot")
HEIGHT = ("ge5", "3to5", "lt3", "indeterminate")
YES = ("1", "true", "yes", "si", "sí", "x")


def blind_columns(dates):
    return ["point_id", "lon", "lat"] + [f"{f}_{d}" for d in dates for f in DATE_FIELDS] + ["uninterpretable_reason", "notes"]


def parse(row, date):
    """None if the point-date was left blank (uninterpretable). Raises on values outside the
    protocol or on a primary label that contradicts the recorded attributes."""
    get = lambda f: row.get(f"{f}_{date}", "").strip().lower()
    label = get("label")
    if not label:
        return None
    rec = {"label": label, "crown": get("crown"), "patch": get("patch"), "height": get("height"),
           "near_threshold": get("near_threshold") in YES, "narrow_strip": get("narrow_strip") in YES}
    pid = row["point_id"]
    # A capture from another year would put a change in the wrong period, which is what this measures
    if not is_date_in(get("imagery_date"), date):
        raise ValueError(f"{pid} {date}: imagery_date={get('imagery_date')!r} is not a {date}-MM-DD date, leave the label empty")
    if label not in LABELS or rec["crown"] not in CROWN:
        raise ValueError(f"{pid} {date}: label={label!r} crown={rec['crown']!r}")
    if rec["crown"] != "lt10" and (rec["patch"] not in PATCH or rec["height"] not in HEIGHT):
        raise ValueError(f"{pid} {date}: woody point needs patch and height, got {rec['patch']!r} / {rec['height']!r}")
    if (label == "forest") != meets_cdm(rec):
        raise ValueError(f"{pid} {date}: label={label} contradicts crown/patch/height {rec['crown']}/{rec['patch']}/{rec['height']}")
    return rec


def is_date_in(value, year):
    try:
        return datetime.date.fromisoformat(value).year == int(year) and len(value) == 10
    except ValueError:
        return False


def meets_cdm(rec):
    return rec["crown"] == "ge25" and rec["patch"] in ("0.5to1", "ge1", "plot") and rec["height"] in ("ge5", "indeterminate")


def frel_label(rec):
    heights = ("ge5", "3to5", "indeterminate")
    # a plot-only point can't show the 1 ha FREL minimum, so it is approximated by the 0.5 ha square
    forest = (rec["crown"] in ("10to25", "ge25") and rec["patch"] in ("ge1", "plot") and rec["height"] in heights
              and not rec["narrow_strip"])
    return "forest" if forest else "nonforest"


def sparse_woody(rec):
    """Woody vegetation that fails the CDM definition: what the old flag_sparse_woody captured."""
    return rec["label"] == "nonforest" and rec["crown"] != "lt10"
