## Purpose

Measures how well the operational classifier's per-date maps and the derived change map match independently interpreted reference data, using the accuracy bar the case-study project itself must meet (VM0007) and good-practice area estimation for land change, so downstream carbon figures rest on assessed areas rather than raw pixel counts.

## ADDED Requirements

### Requirement: Independent reference sample
The system SHALL draw a stratified random sample of assessment points whose reference labels come from visual interpretation of high-resolution imagery, independent of MapBiomas, ESA WorldCover, Hansen, and the classifier's own predictions. The system SHALL archive every point with its coordinates, sampling stratum, inclusion probability, reference label per date, imagery source and date used, and interpreter notes.

#### Scenario: Sample drawn and archived
- **WHEN** the change map selected by `temporal-change-detection` is available for the AOI
- **THEN** the system produces a sample with a known inclusion probability per point, and stores it with its reference labels in a versioned, re-checkable form

#### Scenario: Interpretation is blind to the model
- **WHEN** a point is presented for reference interpretation
- **THEN** the interpreter sees the high-resolution imagery for each date but not the classifier's predicted class or change label for that point

#### Scenario: Reference imagery unavailable for a point-date
- **WHEN** no high-resolution imagery within the same year exists for a point, or it is cloud-covered
- **THEN** the point-date is recorded as uninterpretable with the reason, excluded from the estimates, and the count of such exclusions per stratum is reported rather than silently dropped or labeled by guess

### Requirement: Reference labels follow a primary and a secondary forest definition
The system SHALL label each point-date as forest or non-forest according to the forest definition of the case-study PD (Paraguay's CDM definition: minimum 25% tree crown cover, minimum 0.5 ha, potential to reach 5 m), fixed as primary before interpretation. Crown class SHALL be counted from a fixed grid of crosses inside a 0.5 ha plot around the point; patch size and height SHALL be fixed by the plot design rather than judged, and a near-threshold flag SHALL follow from the count. The system SHALL derive from these a secondary label under Paraguay's FREL definition for the Región Occidental, without a second interpretation, and SHALL state where the plot design only approximates that definition.

#### Scenario: Open or sparse woody vegetation
- **WHEN** a point falls on woody vegetation that fails the primary definition
- **THEN** the point is labeled non-forest under the primary definition, and the share of classifier "bosque" predictions on such vegetation is reported separately

#### Scenario: Primary label contradicts its attributes
- **WHEN** a recorded primary label is inconsistent with the recorded crown, patch or height
- **THEN** the assessment refuses to run until the record is corrected

#### Scenario: Height cannot be judged
- **WHEN** a point-date is labeled, since height cannot be seen on the imagery
- **THEN** height is recorded as indeterminate and counted as meeting both definitions' height thresholds, and the report states this as a limitation

### Requirement: Secondary reference imagery is measured before use
The system SHALL label points on the highest-resolution same-year imagery available, and SHALL use a coarser secondary source only after measuring, on points that have both, how often labels on the secondary source agree with labels on the primary one, against an agreement bar fixed before labeling. It SHALL record the source per point-date and SHALL report the measured disagreement as a known error of the points labeled on the secondary source.

#### Scenario: Secondary source below the bar
- **WHEN** the pilot agreement is below the bar
- **THEN** the secondary source is used only for point-dates with no primary imagery, and the report gives the disagreement rate and the share of point-dates per stratum labeled on it

#### Scenario: Pilot labels on the primary source
- **WHEN** a pilot point was labeled blind on the primary source with the same protocol
- **THEN** that label is used as the point's reference label, joined back through the key file

### Requirement: Per-date forest/non-forest accuracy against the VM0007 gate
The system SHALL assess each date's AOI map (2019, 2023), collapsed to forest and non-forest, against the reference labels. It SHALL report the error matrix, overall accuracy, and user's and producer's accuracy per class with 95% confidence intervals. It SHALL report pass or fail against the VM0007 requirement: at least 50 interpreted points per class and overall accuracy of at least 90%, using the area-weighted overall accuracy, and SHALL report the unweighted proportion of correct points next to it.

#### Scenario: Gate passed
- **WHEN** both dates have at least 50 interpreted points per class and overall accuracy of at least 90%
- **THEN** the system reports the classifier as meeting the VM0007 accuracy bar for use in change detection, with the error matrices as evidence

#### Scenario: Gate failed
- **WHEN** either date has fewer than 50 interpreted points in a class or overall accuracy below 90%
- **THEN** the system reports the failure with the error analysis (which class, which confusion, which landscape), does not present the change map as meeting the bar, and marks the classifier as requiring a further change before Fase 2 relies on it

### Requirement: Accuracy is also reported against VM0048
The system SHALL report forest and deforestation user's and producer's accuracy against the VM0048 benchmark-map bars (VMD0055 v1.2) next to the VM0007 gate, with the number of points used per map class and whether their plots overlap.

#### Scenario: Both bars reported
- **WHEN** the AOI accuracy is computed
- **THEN** the results hold the VM0007 gate and the VM0048 checks (forest above 90%, deforestation 70% or more), each with the point counts it used

#### Scenario: Mapped deforestation too small for 100 points
- **WHEN** the mapped deforestation cannot hold 100 non-overlapping plots
- **THEN** the results state how many non-overlapping plots it holds and which points the VM0048 check used

### Requirement: Error-adjusted change area estimation
The system SHALL estimate, from the reference sample, the area of forest loss, forest gain, stable forest and stable non-forest over the AOI using a stratified estimator of area and accuracy. It SHALL report the error-adjusted area with a 95% confidence interval alongside the mapped (pixel-count) area.

#### Scenario: Area estimates produced
- **WHEN** the reference sample has been interpreted
- **THEN** the system reports, per change category, the mapped area, the error-adjusted area, its 95% confidence interval, and the user's and producer's accuracy of that category, with the user's and producer's accuracy of forest loss as the headline result

#### Scenario: Omitted change inside a large stable stratum
- **WHEN** reference points in a stable stratum show real change that the map missed
- **THEN** that omission contributes to the error-adjusted area of the change category, rather than only commission errors inside the mapped change strata being counted

#### Scenario: No reference loss found in a stratum
- **WHEN** none of a stratum's interpreted points shows loss
- **THEN** the system reports a rule-of-three upper bound for that stratum and a loss upper bound that includes it, rather than a confidence interval narrowed by a zero variance

#### Scenario: Mapped change stratum is empty
- **WHEN** the selected change map contains no pixels of a change category
- **THEN** that stratum is not sampled, and the category's error-adjusted area is estimated from omissions found in the stable strata, with its confidence interval

### Requirement: Downstream area figures are error-adjusted
The system SHALL expose the error-adjusted change areas and their confidence intervals as the area figures consumed by carbon estimation. It SHALL NOT hand raw change-map pixel counts downstream as if they were assessed areas.

#### Scenario: Carbon estimation requests change areas
- **WHEN** a downstream capability requests hectares per change category for the AOI
- **THEN** it receives the error-adjusted estimate with its confidence interval, with the mapped pixel-count area available only as a labeled secondary value

### Requirement: Reference-based accuracy in held-out regions
The system SHALL assess 2023 forest/non-forest accuracy against interpreted reference samples in each held-out region used by `land-cover-classifier` (Filadelfia, Bahía Negra, Pozo Colorado), with at least 50 interpreted points per class per region, reporting the same metrics as the AOI assessment.

#### Scenario: Held-out region assessed
- **WHEN** a held-out region's reference sample has been interpreted
- **THEN** the system reports that region's error matrix, overall accuracy and per-class accuracies with confidence intervals next to the AOI's, and states whether that region meets the 90% bar

### Requirement: Reference data consistency is measured
The system SHALL re-interpret a random 20% subset of the reference points blind to the first interpretation, and SHALL report the agreement rate. It SHALL adjudicate disagreements before the final estimates are computed.

#### Scenario: Consistency reported
- **WHEN** the repeat interpretation of the subset is complete
- **THEN** the system reports the agreement rate, lists the disagreeing points with the adjudicated label, and computes final estimates from adjudicated labels only

### Requirement: Label source comparison
The system SHALL assess MapBiomas Chaco Collection 5 and MapBiomas Paraguay Collection 3, each remapped to forest/non-forest with a documented legend mapping, against the same reference labels and with the same estimators as the classifier, and SHALL report the agreement between the two collections over the AOI. The comparison SHALL NOT change the training labels.

#### Scenario: Both collections assessed
- **WHEN** the reference labels of an area have been adjudicated
- **THEN** the system reports, for each collection next to the classifier, the error matrix, overall accuracy and per-class accuracies with confidence intervals, and in the AOI the error-adjusted loss area with its interval

#### Scenario: Collections disagree with each other
- **WHEN** the two collections give different forest/non-forest classes on the same AOI cells
- **THEN** the system reports the agreement rate per class and in 2019-2023 loss, and a map of where they disagree

#### Scenario: One collection is more accurate
- **WHEN** one collection's accuracy against the reference is higher than the other's
- **THEN** the result is reported, and any change of training labels is left to a separate change, not taken here

The system SHALL NOT use the reference sample or its results to tune, retrain, or select models, thresholds, or post-processing. The reference labels MAY evaluate a later model version only if the decision to make that change was taken without using this assessment's results; otherwise the system SHALL re-assess on a newly drawn reference sample before reporting accuracy for the changed model.

#### Scenario: Classifier changed in response to the assessment
- **WHEN** a model, threshold, or post-processing step is changed in response to this assessment's results
- **THEN** the previously reported accuracy is marked as applying to the previous version only, and a new sample is drawn and interpreted before accuracy is reported for the new version

#### Scenario: Classifier changed on independent evidence
- **WHEN** a model change was decided by a criterion that did not use this assessment's results
- **THEN** the existing reference labels may evaluate the new version with the stored strata and the Stehman estimator, and the report states how the change was decided
