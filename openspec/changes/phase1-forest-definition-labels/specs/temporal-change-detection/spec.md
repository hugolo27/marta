# Spec Delta

## ADDED Requirements

### Requirement: Sparse woodland counts as non-forest in change
The system SHALL count monte ralo as non-forest when each date is collapsed to forest and non-forest, and SHALL report the mapped area of change between bosque and monte ralo separately from bosque to pasto or cultivo.

#### Scenario: Forest that becomes sparse woodland
- **WHEN** a cell is mapped bosque in 2019 and monte ralo in 2023
- **THEN** the change map marks it as forest loss, and the report counts it apart from conversion to pasture or crop

### Requirement: Change filter chosen again for a retrained map
The system SHALL choose the change-map filter again for a retrained classifier, with the existing rule and candidates, in the development area only, hashed before scoring.

#### Scenario: Filter chosen for the retrained map
- **WHEN** the retrained classifier has mapped the development area
- **THEN** the rule selects one configuration without reading any metric of the case-study area or any reference point
