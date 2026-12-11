## ADDED Requirements

### Requirement: Parsed trace context trace
`ActivityContext.parse` SHALL log a DEBUG record with the trace id, span id and version when it succeeds, and MUST NOT log the header text.

#### Scenario: Valid header
- **WHEN** a valid `traceparent` is parsed with DEBUG logging enabled
- **THEN** one DEBUG record containing the trace id is logged
