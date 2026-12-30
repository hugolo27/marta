# Tasks

## 1. Rules fixed beforehand

- [x] 1.1 Write `data/study_area/label_correction/README.md` with the thresholds, their sources, the date rule, the comparison rule of the retrained models and the agreement already seen; hash it and log it to MLflow. Verified by the hash being logged before any corrected label exists
- [ ] 1.2 Get Decreto 175/2018 from the Gaceta Oficial and check art. 3 against the copy already read. Verified by the citation and the page recorded in the README

## 2. Label correction

- [ ] 2.1 Add monte ralo to `mapbiomas_legend.py` and `dataset_loader.py` as class 4 and check every script that assumes three classes. Verified by the three-class results still loading from their own paths
- [x] 2.2 New script: share of canopy height pixels at 3 m or more per 30 m cell of each tile, from Google Earth Engine, resumable. Verified on 5 tiles against the 1 m product: done 2026-12-30, `scripts/43_correct_forest_labels.py`, largest difference 0.025
- [x] 2.3 Write the corrected label maps next to the originals. Verified by pasture and crop cells unchanged, and by one test per scenario of the `training-dataset` delta
- [x] 2.4 Report cells per class, year and split, ignored cells, and the cells that change with 2 m and 5 m. Verified by the counts adding up to the original forest cells: done 2026-12-30, 25.4% of the forest cells become monte ralo

## 3. Retraining

- [x] 3.1 Adapt `36`, `38` and `09` to four classes. Verified by overfitting 8 tiles and one fit of the Random Forest on a small sample: done 2026-12-30, in `dataset_loader.use_corrected_labels`, `36` and the new `44_retrain_corrected.py` (`38` and `09` stay as they are). Dice above 0.999 in the four classes on 8 tiles; the three-class checkpoint still loads
- [ ] 3.2 New `notebooks/molab_retrain.py` for the fixed configurations and five seeds, with one test run first. Verified by the test run resuming after a stop
- [ ] 3.3 Train U-Net and Random Forest and apply the comparison rule. Verified by five runs per model in the results JSON and the decision recorded
- [ ] 3.4 Score the test split and the held-out regions against the corrected labels. Verified by the report stating the earlier read of the test split

## 4. New change map

- [ ] 4.1 Classify the AOI and the development area for 2019, 2022 and 2023 with the retrained model. Verified by the checkpoint hash stored next to each raster
- [ ] 4.2 Hash the filter rule, choose the filter in the development area and build the change map. Verified by no AOI metric in the choice, and by bosque to monte ralo reported apart
- [ ] 4.3 Update Seg-Grad-CAM to four classes. Verified by the two AOI loss patches being explained again

## 5. PlanetScope pilot (runs during group 3)

- [ ] 5.1 Run task 4.11 of `phase1-accuracy-assessment` (30 points, bar 27/30). Verified by the disagreement rate in its README

## 6. Second reference sample

- [ ] 6.1 Update `phase1-accuracy-assessment`: its 2019 labels, 2019 repeat, cross-date check and loss area move to the second sample. Verified by `openspec validate` and no task left asking for 2019 on the first 340 points
- [ ] 6.2 Draw 340 AOI points and 100 per held-out region with new seeds. Verified by the counts per stratum, the inclusion probabilities, no map label in the blind files, and the overlaps with the first sample reported
- [ ] 6.3 Prepare the 2023 imagery (Esri, CBERS-4A) and the 2019 imagery (PlanetScope). Verified by a source or a reason per point and date
- [ ] 6.4 Label 2023 on the 640 points. Verified by 640/640 labeled or marked uninterpretable
- [ ] 6.5 Label 2019 on the 340 AOI points without the 2023 label in view. Verified by 340/340 labeled or marked uninterpretable
- [ ] 6.6 Blind repeat at least 15 days later (128 points for 2023, 68 for 2019) and adjudication. Verified by the agreement rate and every disagreement resolved
- [ ] 6.7 Check every AOI point whose class changes between dates with both images side by side. Verified by the number changed per stratum in the README

## 7. Results

- [ ] 7.1 Accuracy per date, VM0007 and VM0048 bars, held-out regions and error-adjusted loss area with `28` and `30` on the second sample. Verified by the results JSONs naming the map and the sample
- [ ] 7.2 If the loss interval is too wide, report how many more points would be needed. Verified by the calculation in the README
- [ ] 7.3 Update thesis chapters 2, 3 and 4, `docs/PHASE1_SUMMARY.md` and `docs/METODOLOGIA_PIPELINE.md` with both assessments and the origin of the retraining. Verified by the thesis compiling
- [ ] 7.4 Run `openspec validate phase1-forest-definition-labels --strict`. Verified by it passing
