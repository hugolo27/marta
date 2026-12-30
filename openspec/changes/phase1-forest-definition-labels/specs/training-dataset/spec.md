# Spec Delta

## ADDED Requirements

### Requirement: Forest labels follow the project's forest definition
The system SHALL keep a MapBiomas forest cell as "bosque" only when at least 25% of the canopy height pixels inside the cell reach 3 m, and SHALL relabel it as "monte ralo" otherwise. It SHALL leave every other MapBiomas class unchanged.

#### Scenario: Dense forest cell
- **WHEN** MapBiomas calls a cell forest and 60% of its canopy height pixels reach 3 m
- **THEN** the cell stays "bosque"

#### Scenario: Sparse or nearly treeless cell
- **WHEN** MapBiomas calls a cell forest and 10% of its canopy height pixels, or none, reach 3 m
- **THEN** the cell becomes "monte ralo"

#### Scenario: Pasture with trees
- **WHEN** MapBiomas calls a cell pasture and 40% of its canopy height pixels reach 3 m
- **THEN** the cell stays "pasto"

#### Scenario: No canopy height data
- **WHEN** a MapBiomas forest cell has no valid canopy height pixels
- **THEN** the cell is ignored in training and the number of such cells is reported

### Requirement: Correction limited to cells that are forest on both dates
The system SHALL correct a cell only when MapBiomas calls it forest in both 2019 and 2023, since the canopy height product has no single date. A cell that is forest in only one of the two years SHALL be ignored in training for that year.

#### Scenario: Cell cleared between the two dates
- **WHEN** MapBiomas calls a cell forest in 2019 and pasture in 2023
- **THEN** its 2019 label is ignored in training and its 2023 label stays "pasto"

### Requirement: Correction thresholds fixed before use
The system SHALL record the height and cover thresholds with their sources, hashed, before any corrected label is produced, and SHALL NOT choose or change them by their agreement with reference points. It SHALL declare any agreement with the reference computed before the thresholds were fixed.

#### Scenario: Sensitivity to the height threshold
- **WHEN** the labels have been corrected with 3 m
- **THEN** the system reports how many cells would change with 2 m and with 5 m, and the threshold stays at 3 m

### Requirement: Canopy height used for labels only
The system SHALL NOT include the canopy height product used to correct labels among the inputs of any classifier.

#### Scenario: Model input checked
- **WHEN** a classifier is trained on the corrected labels
- **THEN** its input holds the same 26 Sentinel-2 channels as before
