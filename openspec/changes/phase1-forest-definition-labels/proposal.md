# Proposal

## Why

The 2023 assessment failed the 90% bar in the case-study area (overall accuracy 0.755 ± 0.074) for one main reason: 73 of the 227 points mapped as forest are woody vegetation with less than 25% crown cover. MapBiomas counts that vegetation as forest and the project's definition does not, so the U-Net learned a different definition from the one it is judged by. The labels have to follow the project's definition before the map is used for loss area and CO2.

## What Changes

- Training labels: a cell that MapBiomas calls forest stays "bosque" only if at least 25% of its canopy height pixels (Meta/WRI, 1 m) reach 3 m. Otherwise it becomes a new class, "monte ralo". Pasture and crop labels do not change.
- **BREAKING** The classifier goes from three classes to four (bosque, pasto, cultivo, monte ralo). Monte ralo counts as non-forest in every forest/non-forest product.
- U-Net and Random Forest are retrained with the configurations already selected. No new hyperparameter grid.
- The change map is rebuilt for 2019-2023.
- **A second reference sample of 640 new points** (340 in the case-study area, 100 in each of the three held-out regions) evaluates the retrained map. The first 640 points stay as the assessment of the first map, the one that led to retraining, and do not measure the new map.
- 2019 is labeled on the 340 new points of the case-study area. It is no longer needed on the first 340.
- The thesis states that the decision to retrain came out of the first assessment.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `training-dataset`: forest labels are corrected with canopy height, with thresholds fixed beforehand.
- `land-cover-classifier`: fourth class, and retraining without a new selection.
- `temporal-change-detection`: monte ralo counts as non-forest in the change map.
- `map-accuracy-assessment` (introduced by `phase1-accuracy-assessment`, still open): a retrained map is evaluated on a new sample.

## Impact

- Code: `mapbiomas_legend.py`, `dataset_loader.py`, `classifier_report.py`, `36_train_unet.py`, `38_unet_selection.py`, `09_train_random_forest.py`, `18_classify_aoi_temporal.py`, `19_temporal_change_map.py`, `21_grad_cam.py`, the held-out scripts, `27` to `30` and `42`, plus one new script for the label correction.
- Data: new label maps for the existing tiles. The images do not change.
- Compute: label correction in Google Earth Engine; training on molab.
- External data: Meta/WRI canopy height, for labels only, never as a model input. PlanetScope for the 2019 reference.
- `phase1-accuracy-assessment`: the 2019 tasks and the loss area move to the second sample.
- `phase2-carbon-estimation`: consumes the loss area of the second sample. It keeps ETH canopy height for biomass.
