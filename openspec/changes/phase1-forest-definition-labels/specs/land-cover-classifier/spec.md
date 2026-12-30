# Spec Delta

## ADDED Requirements

### Requirement: Sparse woodland as its own class
The system SHALL classify each cell as bosque, pasto, cultivo or monte ralo, and SHALL report Dice and IoU for each of the four classes and the confusion between bosque and monte ralo.

#### Scenario: Four-class report
- **WHEN** a retrained classifier is evaluated
- **THEN** the report holds one Dice and one IoU per class and the four-class confusion matrix

### Requirement: Retraining keeps the selected configurations
The system SHALL retrain the U-Net and the Random Forest on the corrected labels with the configurations and the split already selected, over five seeds, with no new hyperparameter search. It SHALL fix the comparison rule before training and SHALL report results on the corrected labels separately from the earlier ones.

#### Scenario: Retrained models compared
- **WHEN** both models have been retrained
- **THEN** the system compares them with the existing pooled standard deviation rule and applies the existing operational classifier selection

#### Scenario: Test split read again
- **WHEN** the retrained models are scored on the test split
- **THEN** the report states that the split had been read once with the earlier labels, and no choice is made from the result

#### Scenario: Comparison with the earlier version
- **WHEN** macro Dice is reported for both label versions
- **THEN** the report states that the values are not comparable, since the labels and the number of classes differ
