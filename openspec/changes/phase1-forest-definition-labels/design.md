# Design

## Context

See proposal.md for the motivation. The tutor approved on 2026-12-30: retraining, a 3 m height threshold as long as it rests on literature or law, and a second sample of the same size if possible.

Current state: 5,749 tiles with label maps of 64x64 cells of 30 m; split of 1,973 training, 655 validation and 975 test tiles; U-Net at 48 px, lr 0.001, batch 32; Random Forest with 500 trees, no depth limit, `max_features` 0.5; change filter with confidence 0.9 and a 0.5 ha minimum mapping unit.

## Goals / Non-Goals

**Goals:**
- Labels that follow the same definition as the reference points.
- An accuracy figure for the new map that does not depend on the points that prompted it.

**Non-Goals:**
- New tiles, new Sentinel-2 composites or a new hyperparameter grid.
- Turning pasture or crop into forest where canopy height shows trees.
- Reaching 90%. Meeting the bar or not is a result.

## Decisions

### D1. Height threshold: 3 m

| Source | What it says |
|---|---|
| Decreto 175/2018, art. 3 | Natural forest in the Región Occidental: 3 m or more. Región Oriental: 5 m |
| INFONA, "Nuestros Bosques" | Uses that definition for its own training samples |
| INE, Atlas de Estadísticas Ambientales | Publishes the same definition |
| Case-study PD, footnote 91 | 5 m is the potential height at maturity, not the current one |

- Not 5 m: a height map measures current height, and the project's 5 m is potential.
- Not 2 m: no source was found for it in the Chaco.
- The decree also sets 10% crown cover and 1 ha. This change takes only the height from it. Crown cover stays at 25%, from the project's definition, which is the primary definition of the reference sample.
- Already seen: an earlier diagnostic compared the product with the first sample and gave 79% agreement at 2 m, 77% at 3 m and 72% at 5 m. The threshold chosen is not the one with the highest agreement, and this is declared.
- The decree was read in a legal database copy. The thesis cites the Gaceta Oficial, so that copy has to be obtained (task 1.2).

### D2. Cover threshold: 25% of the cell

Share of 1 m pixels at or above 3 m inside the 30 m cell. The 25% is the project's crown cover. A share of tall pixels approximates crown cover and is not the same measurement: the reference counts crowns on 25 crosses in 0.5 ha.

### D3. Dates

The canopy height product mixes image dates. If MapBiomas says forest in 2019 and 2023, the cell was most likely not cleared in between, so one height serves both years. If it says forest in only one, the height may be from before or after the clearing, and that year's cell is ignored in training. Its non-forest year keeps its label.

### D4. Tiles, split and configurations stay

Only the label maps change. Keeping the split preserves the 5,161 m buffers. Keeping the configurations avoids a second grid of 27 U-Net and 18 Random Forest configurations. Trade-off: a configuration chosen for three classes may not be the best for four. This is declared as a limitation. Monte ralo cells per split are counted before training (task 2.4).

### D5. Second sample

- Drawn after the change map is final, with `27` and `29`, the same allocation and new seeds.
- AOI strata come from the new change map. Held-out strata come from WorldCover, as before.
- 2023 on all 640 points, 2019 on the 340 AOI points. Blind repeat of 20% per date: 128 points for 2023 and 68 for 2019, at least 15 days later.
- Total: 980 first readings and 196 repeats.
- 2019 is not labeled on the first 340 points. Loss area comes from the points and their strata, and the second sample gives both. This avoids 340 readings that no reported figure would use.
- Alternative rejected: reusing the first 640 and declaring it. Their errors were already known when the correction was designed.

### D6. PlanetScope pilot runs before the second sample

The pilot compares PlanetScope with Esri on 30 points of the first sample that have an Esri label. It does not depend on the new map, so it runs while the models train.

## Risks / Trade-offs

- [The canopy height product has errors of the same order as the threshold: mean absolute error 2.8 m, Tolan et al., 2024, and no validation was found for the dry Chaco] → It only corrects training labels. Accuracy comes from the reference points.
- [Monte ralo is hard to separate from bosque in Sentinel-2] → Its own Dice and its confusion with bosque are reported.
- [Two maps that differ in crown cover near 25% can produce false loss] → Bosque to monte ralo is reported apart, and the filter is chosen again in the development area.
- [980 readings delay the schedule] → The pilot and the 2023 imagery checks run during training. The sample is not reduced without the tutor's agreement.
- [The new map does not reach 90% either] → Loss area and CO2 are reported with their intervals, since they come from the sample.
- [molab stops a run] → Runs are saved one by one and resume.

## Migration Plan

The three-class labels, checkpoints and maps stay in place, and the new ones go to separate paths with a version tag. If retraining is not possible in time, the first map stays with its first assessment, and 2019 is labeled on the first 340 points.

## References

- Decreto 175/2018, Paraguay, art. 3.
- Tolan, J., et al. (2024). Very high resolution canopy height maps from RGB imagery using self-supervised vision transformer and convolutional decoder trained on aerial lidar. Remote Sensing of Environment. arXiv:2304.07213.
- Olofsson, P., et al. (2014). Good practices for estimating area and assessing accuracy of land change. Remote Sensing of Environment 148, 42-57.
