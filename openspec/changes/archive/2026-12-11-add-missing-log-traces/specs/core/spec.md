## ADDED Requirements

### Requirement: Conversion method traces
Each `Convert.to_boolean`, `to_decimal`, `to_enum`, `to_float`, `to_integer`, `to_list` and `to_string` call SHALL log a DEBUG record naming the target and never the value.

#### Scenario: Scalar conversions
- **WHEN** `to_boolean`, `to_integer` and `to_string` are called with DEBUG logging enabled
- **THEN** one DEBUG record per call is logged and none contains the value
