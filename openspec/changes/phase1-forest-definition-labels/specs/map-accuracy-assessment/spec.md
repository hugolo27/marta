# Spec Delta

## ADDED Requirements

### Requirement: Retrained map assessed on a new sample
The system SHALL assess a map retrained because of an earlier assessment on newly drawn points, of the same number and design as the earlier sample (340 in the AOI, 100 per held-out region). It SHALL NOT use the earlier points to report the accuracy or the change area of the retrained map.

#### Scenario: Second sample drawn
- **WHEN** the retrained classifier and its change map are final
- **THEN** the system draws 640 new points with a new seed, stratifying the AOI points on the new change map, before any of them is interpreted

#### Scenario: Map changed after the draw
- **WHEN** the classifier, its thresholds or its change filter change after the second sample is interpreted because of its results
- **THEN** that sample no longer supports the accuracy of the changed map

#### Scenario: New point near an earlier one
- **WHEN** the plot of a new point overlaps the plot of an earlier point
- **THEN** the point is kept, so that inclusion probabilities stay known, it is interpreted without the earlier label, and the number of such points is reported

### Requirement: Both assessments are reported
The system SHALL report the results of both samples, each with the map it assessed, and SHALL state that the first led to the retraining.

#### Scenario: Results written up
- **WHEN** the accuracy of the retrained map is reported
- **THEN** the first map's accuracy appears next to it, labeled with its own sample
