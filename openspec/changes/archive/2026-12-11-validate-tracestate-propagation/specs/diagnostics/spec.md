## MODIFIED Requirements
### Requirement: Opaque trace state
The system SHALL carry a valid `tracestate` text unchanged, treating `None` and the empty string as no state, and SHALL discard (set to `None`) without failing a `tracestate` longer than `ActivityContext.MAX_TRACE_STATE_LENGTH` (512 characters) or that does not follow the W3C grammar (printable ASCII `key=value` members, at most 32).

#### Scenario: State carried
- **WHEN** `parse(header, "vendor=opaque,other=1")` is called
- **THEN** `trace_state` is exactly that text

#### Scenario: Missing or empty state
- **WHEN** the state is `None` or `""`
- **THEN** `trace_state` is `None`

#### Scenario: State over the limit
- **WHEN** a valid state of 512 characters and one of 513 are parsed
- **THEN** the first is kept and the second becomes `None`

#### Scenario: Invalid grammar
- **WHEN** the state contains control characters, CR/LF, non-ASCII text, a member without `=`, an invalid key or value, or more than 32 members
- **THEN** `trace_state` is `None` and no error is raised

#### Scenario: Multi-tenant key and whitespace
- **WHEN** the state is `tenant@system=v1 , other=2`
- **THEN** `trace_state` is exactly that text
