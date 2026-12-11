## MODIFIED Requirements

### Requirement: Flat file options
`FlatFileLoggerOptions` SHALL default to `directory="logs"`, `file_name="app.log"` and `max_bytes` of 10 MiB and `max_files=None`, expose `path` as the directory joined with the file name, and inherit the common validations. It MUST raise `ConfigurationError` for an empty directory, an empty file name, `.` or `..`, a file name containing `/`, `\` or a null character, a `max_bytes` that is a boolean or less than 1, or a `max_files` that is a boolean, not `None` and less than 1.

#### Scenario: Path
- **WHEN** options are created with a directory and `file_name="x.txt"`
- **THEN** `path` is the directory joined with `x.txt`

#### Scenario: Invalid values
- **WHEN** options are created with `file_name="a/b.log"`, `max_bytes=0`, an empty directory or `min_severity="loud"`
- **THEN** `ConfigurationError` is raised

#### Scenario: Invalid retention
- **WHEN** options are created with `max_files=0`, `max_files=-1` or `max_files=True`
- **THEN** `ConfigurationError` is raised

#### Scenario: Default retention
- **WHEN** options are created without `max_files`
- **THEN** `max_files` is `None`

## ADDED Requirements

### Requirement: Flat file retention
When `max_files` is not `None`, `FlatFileLogger` SHALL, after each rotation, delete the rotated files `<stem>.<n><suffix>` with the lowest numbers so that at most `max_files` remain; the active file and other files MUST NOT be deleted. When it is `None`, no file is deleted. A deletion failure SHALL go to `handleError` and writing MUST continue.

#### Scenario: Oldest files deleted
- **WHEN** `max_files=2` and the third rotation happens
- **THEN** `app.1.log` is deleted and `app.2.log`, `app.3.log` and `app.log` remain

#### Scenario: Unlimited by default
- **WHEN** `max_files` is not set and several rotations happen
- **THEN** every rotated file remains

#### Scenario: Unrelated files kept
- **WHEN** retention deletes files and the directory holds `other.1.log`
- **THEN** `other.1.log` remains

#### Scenario: Deletion failure
- **WHEN** deleting an old file fails
- **THEN** `handleError` is invoked and writing continues

### Requirement: Non-blocking writing
`BaseLoggerOptions` SHALL accept `non_blocking`, default `False`. When `True`, `emit` MUST filter and format on the calling thread, enqueue the line on a bounded queue and return without writing; one background thread SHALL write the lines in order. A full queue MUST drop the record through `handleError`. `flush` SHALL wait until the queue is drained and `close` SHALL drain it before releasing the destination.

#### Scenario: Written by another thread
- **WHEN** a record is emitted with `non_blocking=True` and the logger is flushed
- **THEN** the line is written by a thread other than the caller

#### Scenario: Activity captured at emit
- **WHEN** a record is emitted inside an `Activity` with `non_blocking=True`
- **THEN** the line carries that activity's identifiers

#### Scenario: Close drains
- **WHEN** several records are emitted and `close` is called
- **THEN** every line is written, in order, before the destination is released

#### Scenario: Full queue
- **WHEN** the queue is full and a record is emitted
- **THEN** the caller does not block and `handleError` is invoked

#### Scenario: Blocking by default
- **WHEN** `non_blocking` is not set
- **THEN** the line is written before `emit` returns
