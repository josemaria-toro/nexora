# diagnostics Specification

## Purpose

Provide W3C Trace Context activities that identify a unit of work with a trace and span, propagate it through the execution context, and can be parsed from and written to the traceparent header.

## Requirements

### Requirement: Trace flags
The system SHALL provide `ActivityTraceFlags` as an integer flag enum with `NONE` equal to 0 and `RECORDED` equal to 1, combinable and testable with bitwise operators.

#### Scenario: Flag values
- **WHEN** the integer values of `NONE` and `RECORDED` are read
- **THEN** they are 0 and 1 respectively

#### Scenario: Combining flags
- **WHEN** `NONE | RECORDED` is computed
- **THEN** `RECORDED` is in the result and is not in `NONE`

### Requirement: Validated immutable context
The system SHALL provide `ActivityContext` as a frozen dataclass with `trace_id`, `span_id`, `trace_flags` (default `RECORDED`) and `trace_state` (default `None`), and MUST raise `TraceContextError` when the trace id is not 32 lower-case hexadecimal characters or the span id is not 16, or either is all zeros.

#### Scenario: Valid context
- **WHEN** `ActivityContext(trace_id, span_id)` is created with valid identifiers
- **THEN** the values are kept, flags are `RECORDED`, `trace_state` is `None`
- **AND** assigning to a field raises `dataclasses.FrozenInstanceError`

#### Scenario: Invalid identifiers
- **WHEN** an identifier is upper-case, too short, too long, non-hexadecimal, empty or all zeros
- **THEN** `TraceContextError` is raised

### Requirement: Parsing the traceparent header
The system SHALL provide `ActivityContext.parse(traceparent, tracestate=None)` that reads `version-trace_id-span_id-flags` with exact matching, accepting version `00` with exactly four fields and versions `01` to `fe` by reading their first four fields and ignoring the rest, and MUST reject version `ff` and any malformed text with `TraceContextError`.

#### Scenario: Standard header
- **WHEN** `parse("00-<trace>-<span>-01")` is called
- **THEN** the context has those identifiers, flags `RECORDED` and no trace state

#### Scenario: Later version
- **WHEN** a header of version `01` with extra trailing fields is parsed
- **THEN** the context is built from the first four fields

#### Scenario: Malformed headers
- **WHEN** the header is empty, has upper-case hex, a version `ff`, extra fields in version `00`, all-zero ids, wrong lengths, surrounding whitespace or other separators
- **THEN** `TraceContextError` is raised

### Requirement: Flags in parsed headers
The system SHALL keep only the recorded bit of the flags byte when parsing a header.

#### Scenario: Recorded bit
- **WHEN** flags `01` or `03` are parsed
- **THEN** `trace_flags` is `RECORDED`

#### Scenario: Recorded bit absent
- **WHEN** flags `00` or `02` are parsed
- **THEN** `trace_flags` is `NONE`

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

### Requirement: Writing the traceparent header
The system SHALL provide `ActivityContext.to_traceparent()` that returns `00-<trace_id>-<span_id>-<flags as two hex digits>`, always with version `00`.

#### Scenario: Written header
- **WHEN** a context with `RECORDED` flags is written
- **THEN** the result ends with `-01`, and with `NONE` it ends with `-00`

#### Scenario: Round trip and later version
- **WHEN** a written header is parsed again, or a header of a later version is parsed and written
- **THEN** the context is equal and the output uses version `00`

### Requirement: Safe invalid-header handling
The system SHALL provide `ActivityContext.try_parse` that returns the context for a valid header and `None` for an invalid one, and invalid headers MUST raise `TraceContextError` (code `trace_context`) with no cause, no header text in the message, and only a single fixed WARNING log record without the header text.

#### Scenario: try_parse results
- **WHEN** `try_parse` receives a valid and an invalid header
- **THEN** it returns the context and `None` respectively

#### Scenario: No leakage
- **WHEN** an invalid, recognisable header is parsed
- **THEN** its text is absent from the exception message and from the logs, and one WARNING is logged

### Requirement: Activity identity and parenting
The system SHALL create each `Activity(operation_name, parent=None, clock=None)` with its identifiers available immediately: a root starts a new trace with random non-zero ids, `RECORDED` flags and no state; a child keeps the parent's trace id, flags and trace state, gets a new span id and records the parent's span id. The parent SHALL be the given `ActivityContext`, or the current activity when none is given.

#### Scenario: Root activity
- **WHEN** an `Activity` is created with no parent and no current activity
- **THEN** it has a 32-character trace id, a 16-character span id, `parent` and `parent_span_id` of `None`, and `RECORDED` flags
- **AND** an identifier generated as all zeros is generated again

#### Scenario: Remote parent
- **WHEN** an `Activity` is created with an external `ActivityContext`
- **THEN** it keeps its trace id, flags and state, `parent_span_id` is the remote span id, and `parent` is `None`

#### Scenario: Child of the current activity
- **WHEN** an `Activity` is created inside another one's `with` block
- **THEN** `parent` is that activity, trace id and trace state are inherited and the span id is new

#### Scenario: Explicit parent wins
- **WHEN** a parent context is given inside another activity's block
- **THEN** the trace id is that of the given context and `parent` is `None`

### Requirement: Activity lifecycle and timing
The system SHALL start and stop an `Activity` with a `with` block, making it the current activity inside and restoring the previous one on exit (even when an exception propagates), SHALL record UTC `start_time`, `end_time` and `duration` using the clock (`None`/`None`/zero until started or ended), SHALL log start and stop at DEBUG with the identifiers, and MUST raise `RuntimeError` when started twice or exited without being started.

#### Scenario: Current activity scope
- **WHEN** nested activities are entered and left
- **THEN** `Activity.current()` returns the innermost, then the outer, then `None`

#### Scenario: Times and duration
- **WHEN** a clock advances 2.5 seconds inside the block
- **THEN** `start_time`, `end_time` come from the clock and `duration` is 2.5 seconds, with timezone-aware UTC times

#### Scenario: Error in the block
- **WHEN** an exception is raised inside an inner activity
- **THEN** it propagates and the outer activity is current again

#### Scenario: Misuse
- **WHEN** an activity is entered a second time, or `__exit__` is called on a never-started activity
- **THEN** `RuntimeError` is raised ("already been started" / "has not been started")

#### Scenario: Debug logs
- **WHEN** an activity runs with DEBUG logging
- **THEN** two DEBUG records are emitted, both containing its trace id

### Requirement: Per-context isolation of the current activity
The system SHALL keep the current activity per execution context: each asyncio task and thread sees only its own activity, a created task sees the activity of its creator without leaking its own back, and a new thread starts with none unless run through a copied context.

#### Scenario: Concurrent tasks
- **WHEN** several tasks each run an activity concurrently
- **THEN** each sees only its own as current and the creator sees `None` afterwards

#### Scenario: Task inheritance
- **WHEN** a task is created inside an activity's block
- **THEN** it sees that activity as current and its child activities use it as parent

#### Scenario: Threads
- **WHEN** a new thread reads `Activity.current()` inside a block
- **THEN** it gets `None`, while a thread running via `contextvars.copy_context().run` gets the activity

### Requirement: Parsed trace context trace
`ActivityContext.parse` SHALL log a DEBUG record with the trace id, span id and version when it succeeds, and MUST NOT log the header text.

#### Scenario: Valid header
- **WHEN** a valid `traceparent` is parsed with DEBUG logging enabled
- **THEN** one DEBUG record containing the trace id is logged
