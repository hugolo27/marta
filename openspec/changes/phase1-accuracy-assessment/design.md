## Context

See proposal.md for motivation. Relevant current state:

- This change runs after `phase1-change-detection-hardening`, which produces the forest/non-forest change map with a pre-registered post-processing configuration (`change_map_2019_2023_fnf.npy`) and already reports agreement with Hansen and MapBiomas. The sample here is stratified on that map.
- The held-out regions have no dense maps. `holdout_eval.py` classifies sampled points by pulling each point's patch, a mechanism that can classify arbitrary reference points too.
- Imagery access checked 2026-09-24:
  - Planet NICFI basemaps exist in GEE (4.77 m, Dec 2015-Aug 2026), but the project's service account has no access.
  - The NICFI contract with Planet expired in early 2025, and Norway cancelled the next-phase procurement in September 2025, so new sign-ups are unlikely.
- Imagery access checked again 2026-12-02 to 2026-12-06, point by point: Esri Wayback has a 2023 capture at 166 of 340 AOI points and 136 of 300 held-out points (recounted 2026-12-06 over releases through June 2025), and a 2019 capture at none of the 340 AOI points; Google Earth Pro has no 2019 imagery at 5 points spread over the AOI (earliest March 2020). CBERS-4A WPM covers every point for 2023 (INPE STAC, collection `CB4A-WPM-L4-DN-1`).
- 2026-12-19: PlanetScope (3 m) chosen for 2019 (task 4.8). The 2026-09-24 note above is about NICFI basemaps through the service account, not PlanetScope scenes. The access route actually used for PlanetScope (program and date granted) is recorded in the README before 2019 labeling starts, and labeling 2019 waits on it.
- An earlier hyperparameter sweep scored on the test split. It was never used for a decision, and `phase1-hyperparameter-selection` (archived 2026-10-13) replaced it with selection on the validation split. The reference sample must not repeat that pattern.

## Goals / Non-Goals

**Goals:**
- One interpreted sample per area that serves both the per-date gate and the change-area estimate, sized to the VM0007 minimum plus a margin rather than to the largest defensible number.
- Estimators verified against published worked examples before being applied to project data.
- Every number traceable to archived points a third party can re-interpret.

**Non-Goals:**
- No change to the classifier or the change-map configuration here. The reference labels can evaluate a later model too (Stehman's estimator works for any map, given the stored strata), but only if the decision to change the model did not use this assessment's results (spec: "Assessment sample is not reused for tuning").
- No three-class reference labels. Forest/non-forest is what VM0007 gates and what carbon needs; an optional note field captures the class when it is obvious, but it is not assessed.
- No 2019 assessment in the held-out regions. Generalization is a per-date question, and 2023 answers it; the AOI carries both dates because the change estimate needs them.
- No field work (out of scope in `docs/FOUNDATION.md`). VM0007 accepts high-resolution imagery.

## Decisions

**AOI: one sample over six strata; every estimate via Stehman (2014).** Redrawn on 2026-10-03, before any point was interpreted. The first draw (four strata = the map's change classes, 275 points) was reviewed and found to leave omission poorly covered: in a near-intact AOI the large stable-forest stratum decides the loss-area interval, and the map's own change is probably mostly false, so a buffer around it alone mostly surrounds noise. Strata, in order of precedence:
- `loss`, `gain`: the hardened map's change classes.
- `discarded_change`: change in the unfiltered forest/non-forest map that the confidence + persistence filter removed. This is where the filter could have erased real clearing.
- `buffer`: 60 m around the final change, plus Hansen 2020-2023 or MapBiomas 2019→2023 loss dilated 30 m (690 px, too few to be a stratum of their own; the patch is also reviewed by hand as a qualitative check, outside the estimator). Rule fixed before drawing: 60 m, provided the buffer stays under 10% of the AOI; it covers 0.29% (90 m would be 0.60%).
- `stable_forest`, `stable_nonforest`: the rest.
- Strata are not the map's classes, so per-date and change estimates both use Stehman's estimator with each point's map class stored in the design file.
- Sampling frame: classified pixels whose centre lies inside the AOI polygon. 13,431 classified edge pixels (0.65%) have their centre just outside and are excluded from the frame.

**Allocation: 50 loss, 40 gain, 40 discarded change, 30 buffer, 120 stable forest, 60 stable non-forest (340 points).**
- 50 for loss, VM0007's minimum per class and within Olofsson's 50-100 guidance; 30-40 in the other rare strata for budget (SE of a user's accuracy near 50% with 40 points is about 8 points).
- Stable forest gets the most points because missed loss there dominates the loss-area interval. If no loss is found among n points of a stratum of area A, the 95% upper bound is about 3A/n (rule of three): with 120 points in ~16,400 ha, ~410 ha. Loss below a few hundred hectares cannot be resolved with this budget; that is a limit of the sample, not of the model, and is reported as such.
- The ≥ 50 rule is checked both by map class and by reference class, since the PD's wording does not say which one it means.
- An empty stratum is not sampled and its points go to stable forest.
- If the loss-area confidence interval is still wider than ±50% of the estimate, a top-up sample is drawn with the same design and recomputed inclusion probabilities, not an ad-hoc addition.

**Assessment unit: the 10 m map pixel, labeled in the context of the forest definition.** The interpreter labels the pixel forest only if it sits inside a woody patch that meets the definition. This keeps the unit identical to the map while applying the definition's minimum area.

**Two forest definitions: the PD's as primary, Paraguay's FREL as secondary, fixed before interpretation.**
- Primary: the CDM definition the case-study PD uses (≥ 25% crown, ≥ 0.5 ha, ≥ 5 m potential). The VM0007 gate is a conformity test against the project, whose figures use this definition.
- Secondary: the FREL definition for the Región Occidental (FREL 2016, section 2.3: ≥ 10% crown, ≥ 1 ha, ≥ 3 m; protective strips count only if ≥ 60 m wide and ≥ 1 ha; wording and page to be checked against the original before citing). The difference between the two is a result in itself: area that is forest for national accounting but not for the project. MapBiomas' legend is probably closer to the FREL, so part of the classifier's error against the CDM definition may be definitional, and the two measurements separate it.
- Plot design, revised 2026-12-04 so that a non-specialist interpreter can apply it: the unit judged is the 0.5 ha square around the point, and the only judgement is which of 25 crosses (5×5 grid inside the square, 4% each) fall on tree crown. Crown class (< 10%, 10 to < 25%, ≥ 25%) follows from the count, and the primary label from the crown class. This follows the photo-interpretation design of Bastin et al. (2017, Science 356:635-638): 0.5 ha plots judged visually on very high resolution imagery. Their interpreters were trained and worked on imagery of 1 m or better; here the interpreter is the author, which the consistency repeat measures.
- The other attributes are fixed by the design, not judged: patch is recorded as `plot` (the 0.5 ha square meets the CDM minimum area by construction), height as indeterminate, and narrow strips are not recorded. The FREL label is still derived in `scripts/reference_labels.py`, never interpreted twice, but it becomes an approximation: the 0.5 ha plot stands in for FREL's 1 ha minimum and the strip rule is not applied. Declared as a limitation.
- Height cannot be seen on imagery and is always indeterminate, counted as meeting the CDM's 5 m potential and FREL's 3 m. The earlier sensitivity that counted it as not meeting 3 m would now turn every woody point into non-forest, so it is no longer reported; `28_assess_aoi_accuracy.py` and `30_assess_heldout_accuracy.py` drop it.
- The near-threshold flag is no longer asked from the interpreter: the tool sets it when the count is 2-3 or 6-7 crosses (one cross either side of the 10% and 25% thresholds), for the sensitivity check.
- Woody vegetation failing the primary definition is reported as the share of the classifier's "bosque" points on it (MapBiomas codes 4 and 45 included).

**Reference imagery: Esri World Imagery Wayback as primary, CBERS-4A WPM where Esri has no same-year capture.** Revised 2026-12-05 after the coverage check and the pilot below.
- Esri Wayback releases are queried per point for the capture each one serves (date, sensor, resolution). The capture used is from the labeled year, leaf-on (November to April) preferred when there is a choice, because the deciduous Chaco forest shows less crown in the dry season.
- CBERS-4A WPM level 4 (INPE, free): 2 m panchromatic band plus 8 m blue, green, red. The tool shows a color view fused with the Brovey transform (Gillespie, Kahle & Walker, 1987, RSE 22:343-365) and the panchromatic band alone. Contrast is stretched between the 2nd and 98th percentile of each crop; that range is a display convention with no source. The scene date is recorded.
- Google Earth Pro is no longer a source: it has no 2019 imagery over the AOI, and its 2023 imagery cannot be recorded per point as reliably as Esri's metadata.
- 2019, decided 2026-12-19 (task 4.8): Planet (PlanetScope, 3 m) at every AOI point, with the same plot and crosses as 2023 and without the 2023 label in view. Crowns may not resolve one by one at 3 m; what decides loss is whether a point that is non-forest in 2023 was woodland or already cleared in 2019, which a clearing shows without counting crowns. Points near the 25% threshold get `near_threshold`. Every one of the 340 points is labeled for 2019, those forest in 2023 included, so gain (non-forest in 2019, forest in 2023) can be seen anywhere in the sample and no label is filled by assumption. The change/no-change option was dropped because it shows the 2023 label. Hansen/GFW and Meta/WRI are maps, not references; Hansen stays a concordance check. CBERS-4 PAN (5 m) is too coarse to count crown, and CBERS-4A only images from 2020.
- Sentinel-2 is not a valid reference: it is the classifier's own input, and not high-resolution under VM0007's wording.
- 3 m is not claimed to meet VM0007's "high-resolution" wording, and it is coarser than the 1 m or finer imagery Bastin et al. (2017) counted crosses on: crosses sit about 14 m apart, so near the 25% threshold a cross may fall on a crown the interpreter can't resolve. The 2019 per-date gate is therefore reported as resting on a weaker reference than 2023, next to the Planet pilot's disagreement, and never as an equivalent of the 2023 gate.

**Pilot: PlanetScope against Esri before labeling 2019.** Same pattern as the CBERS pilot, as the spec asks of a coarser source ("Imagery source").
- 30 points drawn at random (seed 42) from the AOI and held-out points that have an Esri 2023 label and were not in the CBERS pilot. Labeled blind on PlanetScope 2023 under new ids (`P001`...), with the mapping in a key file not opened while labeling, and compared with their Esri labels through the key.
- Bar fixed now, before labeling: at least 27 of 30 forest/non-forest agreements, the same adaptation of Pengra et al. (2020) as the CBERS pilot.
- Either outcome keeps Planet as the 2019 source, since no other same-year imagery of 2 m or finer exists over the AOI; the disagreement rate is reported as a known error of the 2019 labels and carried into the limitation of the 2019 gate and the loss area. The Esri labels were made on 2026-12-07, so the comparison is not affected by memory of the same day.

**Interpretation workflow: a local labeling tool over the blind CSV.**
- `scripts/32_label_reference.py` serves `scripts/label_reference.html`: one point at a time, the 0.5 ha square with its 25 crosses over the point's imagery, and only a save button. It writes into the blind CSV through `reference_labels.parse`, so a label can't contradict its attributes.
- Esri captures are looked up by the tool's server, not the browser, and cached per sample (`<stem>_captures.json`). Esri's metadata service answers slowly and often times out, so every answer is kept (`<stem>_captures_partial.json`) and a retry asks only what is missing. Only releases from the labeled year on are asked, every third one, and the gaps are filled only where the capture changes. A capture that appears in a single release between two probes showing another capture can be missed; Esri replaces captures rather than reverting them, so this is expected to be rare, and it is declared.
- CBERS points use crops prepared in advance and listed in `<stem>_images.json`; a sample with that file must have a single labeled year.
- A point already labeled is not loaded again unless asked, and a point-date with no imagery is discarded with the reason filled in automatically.
- The model's labels are kept in a separate join file that is not opened during interpretation. The KML is still written for anyone re-checking points in Google Earth.
- Interpreter training: 5 AOI locations outside the sample (at least 200 m from any point) with Esri 2023, labeled before the main pass (`pilot_cbers/calibracion/`). Comparing them with a map is illustrative only and is not reported as accuracy.

**Held-out regions: stratify by an independent proxy, classify points by patch.**
- Each region gets 50 points per stratum, stratified by ESA WorldCover 2021 tree cover vs. other (independent of both MapBiomas and the model). Points are interpreted for 2023 only.
- Each point is then classified by pulling its patch through the existing `holdout_eval.py` mechanism, with `reproject=False` for the multi-zone composites.
- Stehman's estimator applies again, since the strata are not the map classes. This avoids building dense maps over regions up to 8× the AOI.

**Interpreter consistency: blind repeat on a 20% random subset.** The main interpreter is the author, who also built the classifier, so a second interpreter is strongly preferred for the repeat (e.g. the forestry engineer contact). Otherwise the same interpreter repeats it at least 14 days later, in shuffled order, without access to the first labels, and the thesis states that the reference was interpreted by the author. Disagreements are adjudicated with a recorded reason, and the final estimates use adjudicated labels only. Done for 2023 on 2026-12-21: every point whose crown class differed (36 of 128) got a third reading by the same interpreter, on the same image under new ids and without the earlier labels in view, and that reading is final. Declared deviations: the rule was set after the agreement was known, the interpreter knew these were disagreements and that the repeat had read less crown, the reading was done the same day as the repeat, and the recorded reason is the interpreter's judgement, with no visual reason per point.

**Cross-date check: every point whose 2019 and 2023 labels differ is reviewed with both images.** Labeling 2019 blind to 2023 removes the paired-labeling control (README: different labels only when the change itself is visible), which a dry run showed matters: 5-7% independent label noise per date turned 82 ha of mapped loss into roughly 1,800-2,600 ha, and on the U-Net map each of the 120 stable-forest points stands for about 166 ha (221,812 cells of 0.09 ha). So after both passes and the blind repeats, and before any area is estimated, each point with different labels is opened with the 2019 and 2023 images side by side. The change is kept only if the clearing or regrowth itself is visible; otherwise both dates get the label better supported by the sharper image, with the reason in `aoi_adjudication.csv`. Points with the same label on both dates are not reopened, so the review can only remove change that is not visible, not add it; that asymmetry is declared, and the number of points changed per stratum is reported.

**Pilot: CBERS-4A against Esri before using CBERS as a reference.** Run 2026-12-05.
- 30 points drawn at random (seed 42) from the 302 with an Esri 2023 capture. Labeled blind twice: first on CBERS under new ids (`C001`...), then on Esri under other new ids (`E001`...), with the mapping in a key file not opened while labeling, the same pattern as the blind repeat (task 4.5). Both passes were done the same day; the memory of the first pass can only raise agreement, so the result is an upper bound. Declared.
- Bar fixed before labeling: at least 27 of 30 forest/non-forest agreements (90%). Interpreter agreement of 88% between trained interpreters is reported by Pengra et al. (2020); using it as a pass bar for a second imagery source is our adaptation, flagged as such.
- Result: 25 of 30 (83%, Wilson 95% interval 66-93%). All 5 disagreements sit at the 10-25% versus ≥ 25% boundary, 3 one way and 2 the other, and 2 of them were not flagged near the threshold in either pass.
- Decision: the bar is not met, so CBERS is used only where Esri has no same-year capture, and the 17% disagreement is reported as a known error of the CBERS-labeled points, with the share of CBERS points per stratum. The pilot's Esri labels are the real labels of those 30 points, copied back through the key.

**Estimators live in one unnumbered module and are verified on published examples.**
- `scripts/accuracy_stats.py` implements Olofsson (2014) and Stehman (2014), verified by reproducing each paper's worked numerical example.
- Pipeline steps are numbered after the hardening change's scripts.
- Results are logged to MLflow under experiment `phase1-accuracy-assessment`.
- Points, labels, KML and results JSON go to `data/study_area/accuracy_assessment/`, which is versioned (not covered by the existing `.gitignore` rules).

**Gate and headline numbers.**
- The PD defines overall accuracy as correct samples over total samples (checked in the PD, monitoring section). On this sample, which deliberately oversamples change strata, the raw count is not an estimate of the map's accuracy, so the gate uses the area-weighted (Stehman) overall accuracy and the raw count is reported next to it.
- In a near-intact AOI overall accuracy will be high almost regardless of the change map. The user's and producer's accuracy of loss is reported as the headline result, not as a secondary number.
- When a stratum shows no reference loss, its SE contribution is zero and the interval would look falsely narrow. The rule-of-three bound per such stratum is added to the CI upper limit and reported as the loss upper bound, phrased as "loss not distinguishable from zero, upper bound X" when the estimate's interval includes zero.
- Near-threshold point-dates are kept, and accuracy is also reported without them as a sensitivity check.

**MapBiomas Chaco and MapBiomas Paraguay as assessed maps.** Rules fixed 2026-11-12, before any point is interpreted.
- Both collections are read in Google Earth Engine at each reference point (the native 30 m pixel containing it) for the point's dates, and over the whole AOI for the agreement map. The exact asset paths and versions are recorded in the results JSON.
- Forest/non-forest remap: MapBiomas Chaco as already done in `scripts/mapbiomas_legend.py`; MapBiomas Paraguay from its official legend, read in the original document before use. Codes with no clear forest/non-forest meaning are listed and reported, not guessed.
- Same estimators as for the classifier: Stehman (2014) with the stored strata, since the strata come from the classifier's change map, not from either collection; error-adjusted loss area with a 95% CI and the rule-of-three bound (Olofsson et al., 2014).
- Agreement between the collections: share of AOI cells with the same class per date, and share of each one's 2019-2023 loss the other also marks.
- No decision on the training labels is taken here. A switch would need its own change and, under the program's rules, counts as a change of data (form TFM-05).
- Alternative rejected: retraining on MapBiomas Paraguay. It would redo the tiles, the pilots, the split and the pre-registrations without evidence that it is better in the study area; this comparison is that evidence.

**Two bars: VM0007 and VM0048.** Agreed with the tutor on 2026-12-19. VM0007, the case-study project's methodology, gates the map on overall accuracy of 90% or more with at least 50 points per class; it is the bar for comparing against the project's reports. VM0048 (module VMD0055 v1.2, active since 2026-12-09) is the current Verra REDD methodology for new projects: activity data come from a sample interpreted on imagery of 10 m or finer, and the map only stratifies it. Its benchmark-map check asks for forest user's and producer's accuracy above 90% and deforestation 70% or more, with 100 observations per map class, fewer where mapped deforestation can't hold 100 non-overlapping plots (p. 157). It is the bar for the general conclusion. Accuracy observations must follow the same interpretation protocol as the activity data, so the plot size is not changed for one stratum. The relaxed 80% and 60% bars, for jurisdictions where at least half the forest has canopy below 50%, are not invoked until that is shown for the Chaco.

**Gate outcome is recorded, not acted on here.**
- A pass clears the CNN for Fase 2 under the VM0007 bar.
- A fail records the error analysis and scopes a classifier-level change, for example relabeling training data where MapBiomas disagrees with the Paraguayan definition, or a dedicated forest/non-forest decision threshold.
- Either way, Fase 2 consumes the error-adjusted areas.

## Risks / Trade-offs

- **[Risk] No high-resolution imagery of 2019 over the AOI** → Already observed for Esri and Google Earth Pro. Without a 2019 reference the per-date gate can't be checked for 2019 and the loss estimate rests on a weaker reference. Task 4.8 chose Planet (3 m). If no imagery lets the interpreter tell woodland from clearing at a point, it is marked uninterpretable and its exclusion is reported per stratum, as for any point-date. If exclusions push a stratum below what the estimate needs, replacement points are drawn with the same design (task 5.3). The loss area is always the error-adjusted estimate with its interval, on a weaker 2019 reference declared as a limitation; raw pixel counts are never passed downstream as assessed areas (spec: "Downstream area figures are error-adjusted").
- **[Risk] A point-date has no same-year imagery from either source** → Mark it uninterpretable and report exclusions per stratum. If exclusions push a class below 50 points, draw replacement points in that stratum with the same design.
- **[Trade-off] 2019 labeled blind to 2023** → Keeps the 2023 label out of view, at the cost of independent label noise across dates. Controlled by the cross-date check, whose asymmetry (it can remove change, not add it) is declared.
- **[Trade-off] CBERS at 2 m is coarser than Esri** → Measured in the pilot (17% disagreement, all at the 25% threshold) and reported per stratum rather than hidden.
- **[Risk] Imagery dates differ from the composite season** → Forest/non-forest (the gated split) depends on woody structure, which is far less seasonal than the pasture/crop split. The date is recorded, so any seasonal pattern in disagreements is visible.
- **[Risk] The interpreter is not a trained photo-interpreter, and is the model's author** → The only judgement left is whether a cross falls on crown; 5 training locations come before labeling, and the 20% repeat (second interpreter preferred) quantifies the effect.
- **[Trade-off] Smaller sample (340 AOI points) than the original plan (~500)** → It still meets the VM0007 minimum with margin. The cost is wider confidence intervals, and a loss bound of a few hundred hectares, which are reported rather than hidden.
- **[Risk] The two MapBiomas legends do not map one to one** → Each code's forest/non-forest assignment is listed with its legend wording, and ambiguous codes are reported separately rather than forced.
- **[Trade-off] The AOI is near-intact forest with no cropland** → The AOI comparison speaks to forest/non-forest and small loss only; the three held-out regions add agricultural landscapes for 2023.
- **[Risk] The result is a fail** → A valid, reportable finding. It is what the gate exists to catch before the carbon figure inherits it.
