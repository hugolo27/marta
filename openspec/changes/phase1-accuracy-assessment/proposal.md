## Why

Every accuracy number produced so far measures agreement with another map (MapBiomas for training/test, ESA WorldCover for the held-out regions), not agreement with what is actually on the ground. The original change map illustrates the risk. It reported 1,007 ha of forest loss in the case-study AOI, while MapBiomas agrees with 0% of those pixels and Hansen Global Forest Change records 0.1 ha of loss there for 2020-2023. `phase1-change-detection-hardening` fixes the change map against those automatic references. This change is the final, independent test of the result, and Fase 2 multiplies its hectares by a carbon density.

The case-study project's own Project Description (VM0007, monitoring module VMD0015, `data/study_area/source_documents/Corazon_Verde_del_Chaco_PD_2023-02-28.pdf`, pp. 157-164) states the bar a remote-sensing classification must clear before it is used for change detection in that project:

- accuracy assessed against ground-truth points or samples of high-resolution imagery;
- at least 50 points each for forest and non-forest;
- overall accuracy ≥ 90%;
- forest defined per Paraguay's CDM definition (≥ 25% crown cover, ≥ 0.5 ha, ≥ 5 m potential height);
- assessment data archived.

Measuring the classifier against that same bar is what makes the Fase 4 audit comparison meaningful.

## What Changes

- Build an independent reference dataset for the case-study AOI: a stratified random sample over the hardened forest/non-forest change map, with extra strata where omission can hide (change removed by the post-processing filter, a buffer around mapped and reference loss), 340 points. Each point is visually interpreted as forest or non-forest on high-resolution imagery for 2019 and 2023, blind to the model's output, against the PD's forest definition (CDM), with Paraguay's FREL definition derived as a secondary result.
- Assess per-date forest/non-forest accuracy (overall, user's and producer's, with confidence intervals) and report pass/fail against the VM0007 gate (≥ 50 points per class, overall accuracy ≥ 90%).
- Estimate error-adjusted forest-loss and forest-gain areas with 95% confidence intervals (Olofsson et al., 2014). These replace mapped pixel counts as the area figure handed to Fase 2.
- Assess 2023 forest/non-forest accuracy against interpreted reference samples in the three held-out regions (~100 points each), so generalization is measured against reference data, not only against WorldCover. This part does not block Fase 2.
- Measure interpreter consistency with a blind repeat of a 20% subset, by a second interpreter if available.
- Measure the error the secondary reference imagery adds before using it: a blind pilot of 30 points labeled on both sources, with the agreement bar fixed before labeling. Run 2026-12-05: 25 of 30 (83%), below the 27 of 30 bar, so the secondary source is used only where the primary has no same-year capture, and its disagreement rate is reported as a known error of those points.
- Assess MapBiomas Chaco Collection 5 (the training labels) and MapBiomas Paraguay Collection 3 (the national product) against the same reference points, with the same estimators, and report how much the two collections agree. The two cover the study area but are separate classifications, with their own legends, samples and collection years; whether they are nearly the same is measured, not assumed. If the 2019-2023 loss is similar with both, the result does not depend on having trained on MapBiomas Chaco; if it differs, the gap quantifies label uncertainty that carries into the carbon estimate. Training does not change.
- Record the outcome as a decision gate.

## Capabilities

### New Capabilities
- `map-accuracy-assessment`: independent, reference-based accuracy assessment of the per-date land cover maps and the change map, following the VM0007 accuracy requirement and Olofsson et al. (2014) area estimation, producing the error-adjusted areas that downstream carbon estimation consumes.

### Modified Capabilities
(none: `land-cover-classifier` and `temporal-change-detection` keep their requirements; this change evaluates their outputs)

## Impact

- **Depends on `phase1-change-detection-hardening`:** the sample is stratified on the hardened change map. The independent Hansen cross-check lives in that change and is not repeated here.
- **New scripts** under `scripts/` for sampling, estimation and the held-out assessment, plus an unnumbered estimator module.
- **New versioned reference dataset** (points, labels, interpreter notes, KML for interpretation) and results under `data/study_area/accuracy_assessment/`, archived as VM0007 requires.
- **Reference imagery:** Esri World Imagery Wayback (0.3-0.5 m) where a same-year capture exists (302 of 640 points for 2023), CBERS-4A WPM (2 m panchromatic, color view fused from the 8 m bands) for the other 338. Esri and Google Earth Pro have no 2019 imagery over the AOI (Esri none at 340 points, Google Earth Pro none at 5 points spread over it), so 2019 is labeled on PlanetScope (3 m), decided 2026-12-19 (task 4.8), after a pilot against Esri on 2023 points. Planet NICFI basemaps ended in 2025 and are not used; the access route for PlanetScope (program and date) is recorded in the README before 2019 labeling starts.
- **Manual effort:** 340 AOI points plus ~300 held-out points, plus ~130 repeats. Per point the interpreter only marks which of 25 crosses fall on tree crown; patch size, height and strips are fixed by the plot design, so no specialist judgement is needed. Estimated at ~8 hours, not yet measured. The AOI part (~4-5 hours) blocks Fase 2.
- **New data source for evaluation only:** MapBiomas Paraguay Collection 3 (1985-2025, 30 m, Google Earth Engine), sampled at the reference points and over the AOI. It never reaches training, and the labeling tool never shows it.
- **Updates** `docs/METODOLOGIA_PIPELINE.md` and `docs/FOUNDATION.md`/`FOUNDATION.es.md` (evaluation, point 7).
