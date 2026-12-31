# Accuracy assessment: reference data and labeling protocol

Change: `openspec/changes/phase1-accuracy-assessment/`. This folder holds the independent reference
data the classifier is scored against: points interpreted by a person on high-resolution imagery,
blind to what the model said. It is archived here (versioned) so anyone can re-check a point, as
VM0007 requires of the case-study project's own monitoring.

## Files

| File | What it is | Open while labeling? |
|---|---|---|
| `aoi_sample.csv` | AOI points to interpret, 2019 and 2023 | **Yes**, this is where labels go |
| `aoi_sample.kml` | same points + a 0.5 ha square each, for Google Earth Pro | **Yes** |
| `heldout_<region>_sample.csv` / `.kml` | held-out points, 2023 only | **Yes** |
| `aoi_sample_design.csv`, `heldout_<region>_sample_design.csv` | sampling stratum and inclusion probability per point | **No**: the stratum is a map label |
| `aoi_sample_strata.json` | stratum sizes and map-class areas | **No** |
| `heldout_<region>_map.csv` | what the CNN predicted at each held-out point | **No** |
| `aoi_repeat.csv`, `aoi_adjudication.csv` | blind repeat of a 20% subset and the resolved disagreements | after the first pass |
| `<sample>_repeat_key.csv` | which first-pass point each repeat id is | **No**, until the repeat is labeled |

Opening a "No" file before labeling is finished breaks the blindness the whole assessment relies
on. If it happens, note it here; don't hide it.

## Imagery coverage (task 1.2)

Checked point by point 2026-12-02 to 2026-12-06 in Esri World Imagery Wayback, Google Earth Pro
(time slider) and the INPE STAC for CBERS-4A WPM (2 m, collection `CB4A-WPM-L4-DN-1`). Planet NICFI:
the project's service account has no access and the program's contract with Planet ended in 2025,
so it is not relied on (checked 2026-09-24). 2019 is labeled on PlanetScope (3 m), decided
2026-12-19; the access route used (program and date granted) is recorded here before 2019 labeling
starts: _pending_. Counts are the points labeled on each source; each point uses Esri where it has a
2023 capture, CBERS-4A otherwise.

| Area | 2019 (source, dates) | 2023 (source, dates) | Notes |
|---|---|---|---|
| AOI (Corazón Verde) | PlanetScope (3 m), not yet labeled | Esri 101 (2023-09-23), CBERS-4A 239 (2023-08-06) | Esri 2019 at 0/340 points; Google Earth Pro none at 5 spread points (earliest March 2020). 2019 source decided in task 4.8 |
| Filadelfia | n/a | Esri 51 (2023-05-23 to 2023-12-18), CBERS-4A 49 (2023-08-27) | 2023 only |
| Bahía Negra | n/a | Esri 81 (2023-03-29 to 2023-04-09), CBERS-4A 19 (2023-08-06) | 2023 only |
| Pozo Colorado | n/a | Esri 69 (2023-08-16 to 2023-12-01), CBERS-4A 31 (2023-08-06) | 2023 only |

A recount on 2026-12-06 over Wayback releases through June 2025 found an Esri 2023 capture at 166
AOI and 136 held-out points (same total of 302); labels were already assigned with the earlier
split above. CBERS-4A covers every point for 2023. Google Earth Pro is not used as a source.

## Labeling protocol

The AOI sample was redrawn on 2026-10-03 (340 points, six strata) before anything was labeled; the
first draw is in git history only. Strata are deliberately not explained here, so this file can stay
open while labeling.

**Two definitions, one interpretation.** The primary label follows the case-study PD's definition
(Paraguay's CDM definition): forest = a woody patch of **at least 0.5 ha**, with **at least 25% tree
crown cover**, of trees that can reach **5 m**. Paraguay's FREL uses a wider definition for the
Región Occidental (≥ 10% crown, ≥ 1 ha, ≥ 3 m; strips only if ≥ 60 m wide). You don't label twice:
you record the attributes below and the FREL label is computed from them. The primary definition was
fixed before labeling and is not changed after seeing results.

The yellow square in the KML is 0.5 ha (~71 × 71 m) centered on the point, with a 5×5 grid of small
crosses inside it. Each cross stands for 4% of the square.

1. Open the KML in Google Earth Pro. Go to the point (double-click its name).
2. Set the time slider to imagery from the year being labeled (2019 or 2023). When there is a
   choice, prefer leaf-on imagery (wet season, roughly November-April): the Chaco forest drops much
   of its foliage in the dry season and would read as less crown than it has.
3. Record, for that date:
   - `crown_<year>`: count the crosses that sit on tree crown. 0-2 → `lt10`; 3-6 → `10to25`;
     7 or more → `ge25`. If the count is 2-3 or 6-7, also set `near_threshold_<year>` = `yes`.
   - `patch_<year>` (skip if `crown` is `lt10`): size of the whole woody patch the point sits in,
     zooming out as needed: `lt0.5`, `0.5to1` or `ge1` ha (1 ha ≈ 100 × 100 m).
   - `height_<year>` (skip if `crown` is `lt10`): `ge5`, `3to5`, `lt3` or `indeterminate`. Height
     can rarely be judged on imagery (shadows, crown size); `indeterminate` is the honest default and
     counts as meeting the 5 m potential. This is declared as a limitation.
   - `narrow_strip_<year>`: `yes` if the woody patch is a strip narrower than 60 m (windbreaks,
     riparian strips).
   - `label_<year>`: `forest` only if crown is `ge25`, patch is `0.5to1` or `ge1`, and height is
     `ge5` or `indeterminate`; otherwise `nonforest`. The assessment script refuses to run if a label
     contradicts its attributes.
   - `imagery_source_<year>` (`google_earth` / `esri_wayback` / other) and `imagery_date_<year>`.
4. Can't tell (no same-year imagery, clouds, too blurry)? Leave `label_<year>` **empty** and write
   why in `uninterpretable_reason`. No tolerance on the year: a label whose `imagery_date_<year>` is
   from another year is rejected on save and by the assessment scripts. Never guess: an empty label
   is excluded and counted, a guess silently biases the result.
5. `notes`: anything uncertain ("edge of a clearing", "burn scar?", "flooded").

Each date is labeled on its own. 2023 was labeled first; 2019 is labeled from its own batch file
(`ref2019/`), which has only the 2019 columns and PlanetScope crops, so the 2023 label is never in
view. Don't open `aoi_sample.csv` in the tool to label 2019, since it shows both dates. Don't look up
the model's output, MapBiomas or Hansen for a point while labeling it. Before 2019, a 30-point pilot
measures PlanetScope against Esri (task 4.11).

**Cross-date check, after both dates and the blind repeats.** Every point whose two labels differ is
opened with both images side by side. Keep the different labels only when you can see the change
itself (a clearing appears, regrowth closes in). If the place looks the same in both images, give
both dates the label the sharper image supports, and write the reason in `aoi_adjudication.csv`.
Why this matters: most of the AOI is stable forest
(~16,400 ha), so a single point wrongly labeled forest→non-forest is read as real deforestation
scaled up by that stratum's size. In a dry run with random labeling noise of ~5-7% per date, the
estimated loss went from 82 ha mapped to roughly 1,800-2,600 ha, entirely from noise.

### Worked examples (to fill in before labeling starts, at least 3 per class)

| Example | Class | Imagery date | Why |
|---|---|---|---|
| | forest (crown ge25, patch ≥ 0.5 ha) | | |
| | nonforest (pasture, crown lt10) | | |
| | nonforest (woody, crown 10to25: FREL forest, not CDM) | | |
| | nonforest (narrow windbreak) | | |

## Consistency check (blind repeat)

After the first pass, `aoi_repeat.csv` gets a random 20% of the points with empty fields and new
ids (`27_draw_reference_sample.py repeat`); `aoi_repeat_key.csv` maps them back for adjudication. A second person labels them (preferred: the main interpreter
also built the classifier), or the same person at least 14 days later, in shuffled order, without
looking at the first pass. Disagreements go into `aoi_adjudication.csv` with columns
`point_id,date,label,crown,patch,height,near_threshold,narrow_strip,reason` (only the fields that
change need a value). The final numbers use the adjudicated records.

**2023 repeat, done 2026-12-21** (`scripts/42_score_blind_repeat.py`, results in
`repeat2023/repeat2023_results.json`). Same interpreter, 14 days after the first pass:

| Batch | Agree (forest/non-forest) | Wilson 95% |
|---|---|---|
| Esri | 60/63 (95.2%) | 86.9-98.4% |
| CBERS-4A | 55/65 (84.6%) | 73.9-91.4% |
| All | 115/128 (89.8%) | 83.4-94.0% |

All 13 disagreements are at the 25% crown boundary, and 12 go from forest to non-forest, including
the 10 on CBERS: the repeat read less crown. Only 20% of the points were repeated, so the rest of
the CBERS labels may carry the same shift. The 36 points whose crown class differed were read a
third time (`adjudication2023/`), and that reading is the final label: it sides with the repeat in
22, with the first pass in 13 and with neither in 1 (BAH064, confirmed by the interpreter). 9
labels changed. The interpreter knew these were disagreements, and noted no visual reason per
point, so the `reason` column records only that it is their judgement.

The FREL wording comes from the 2016 FREL submission, section 2.3 ("Definición de bosque nativo"),
read through a text extraction; check it and its page against the original PDF before citing it
(task 1.4).

## Running the assessment

```bash
.venv/bin/python scripts/42_score_blind_repeat.py          # agreement + *_adjudication.csv, before the two below
.venv/bin/python scripts/28_assess_aoi_accuracy.py         # AOI: per-date gate + error-adjusted areas
.venv/bin/python scripts/30_assess_heldout_accuracy.py assess  # held-out regions
```

## Results
