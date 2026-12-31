# Label correction with canopy height: pre-registration and results

Change: `openspec/changes/phase1-forest-definition-labels/`. Everything above "## Results" is hashed
and logged to MLflow (`phase1-label-correction`, run `preregistration`) before any corrected label
exists, and `scripts/43_correct_forest_labels.py` refuses to run if it changed.

## Why

In the 2023 assessment of the case-study area, 73 of the 227 points mapped as forest are woody
vegetation under 25% crown cover. MapBiomas counts it as forest and the project's definition does
not. The decision to correct the labels and retrain came out of that assessment.

## Rule

For each 30 m label cell:

- MapBiomas forest (codes 3, 4, 6, 45) in both 2019 and 2023: `bosque` if at least 25% of the
  canopy height pixels in the cell reach 3 m, `monte ralo` if fewer do, including none.
- MapBiomas forest in only one of the two years: ignored for the year in which it is forest. The
  other year keeps its label.
- MapBiomas forest with no valid canopy height pixel: ignored.
- Pasture, crop and ignored cells: unchanged.

Canopy height: Meta/WRI, `projects/meta-forest-monitoring-okw37/assets/CanopyHeight`, band
`cover_code`, whole meters, pixels of about 1 m. The share is the area-weighted mean over the native
pixels of the cell. The product is used for labels only, never as a model input.

## Thresholds

| Value | Source |
|---|---|
| Height, 3 m | Decreto 175/2018, art. 3: natural forest in the Región Occidental, 3 m or more. INFONA ("Nuestros Bosques") uses the same definition for its training samples |
| Cover, 25% | Forest definition of the case-study project (footnote 91 of its PD), the primary definition of the reference sample |

- The project's 5 m is potential height at maturity. A canopy height map measures current height.
- The decree sets 10% crown cover. Only its height is used here.
- The share of tall pixels in a cell approximates crown cover. It is not the measurement of the
  reference sample, which counts crowns on 25 crosses in 0.5 ha.
- Already seen before this file was written: an earlier diagnostic compared the product with the
  first reference sample and gave 79% agreement at 2 m, 77% at 3 m and 72% at 5 m. The height was
  not chosen by it: 2 m agrees more and was not taken.
- The cells that change with 2 m and with 5 m are reported. The threshold stays at 3 m whatever
  they show.

## Retraining

- Same tiles, images and split as `../unet_selection/final_split.json`. Channel statistics from the
  training tiles, as before.
- U-Net: 48 px, lr 0.001, batch 32, with the epoch cap the selection ended with (300) and
  its patience. Random
  Forest: 500 trees, no depth limit, `max_features` 0.5, 25,000 cells per tree. Seeds 42, 1, 7, 123
  and 2026. No other configuration is tried.
- Metric: macro Dice over the four classes at 30 m, on the corrected labels.
- The U-Net counts as better only if its mean validation macro Dice exceeds the Random Forest's by
  more than their pooled sample standard deviation. The operational model follows the requirement
  "Operational classifier selection" of the `land-cover-classifier` spec.
- The test split is scored once with the corrected labels, after that comparison. It had already
  been read once with the earlier labels, and nothing is chosen from it.
- Every run on one device model, as in the selection.
- Results are not compared with the three-class macro Dice: labels and number of classes differ.

## Results

Run 2026-12-30 on the 3,603 tiles of the split (buffer tiles are used by no step). Counts in
`stats.json`; cells of 30 m, both years together.

| MapBiomas forest cells | Cells | Share |
|---|---|---|
| Stay bosque | 5,522,630 | 69.2% |
| Become monte ralo | 2,025,037 | 25.4% |
| Ignored, forest in only one year | 433,507 | 5.4% |
| Ignored, no canopy height | 0 | 0% |

- With 2 m, 462,172 cells (5.8%) would have a different label; with 5 m, 1,666,842 (20.9%).
- Monte ralo is present in the three splits: 1,073,579 training cells, 384,597 validation, 566,861
  test.
- Check of the extraction: on the 480 m corner of 5 tiles, the share at 3 m differs by at most 0.025
  from a count on a 1 m grid, and at least 99.2% of the cells fall on the same side of 25%.
- The product has no missing pixels in these tiles, so a height of 0 cannot be told apart from a
  place it failed to measure.
