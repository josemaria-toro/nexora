# logging Specification

## Purpose

Provide console and flat-file loggers with a configurable severity and format, size-based rotation of files and the identifiers of the current trace activity in every line.

## Requirements

### Requirement: Severity option validation
`BaseLoggerOptions` SHALL default to `enabled=True` and `min_severity=logging.INFO`, SHALL be immutable, and SHALL accept `min_severity` as a non-negative integer or a level name in any case (surrounding whitespace ignored), exposing it as `severity_level`. It MUST raise `ConfigurationError` for an unknown name, an empty string, a numeric string, a negative integer or a boolean.

#### Scenario: Name resolved to a level
- **WHEN** options are created with `min_severity=" Error "`
- **THEN** `severity_level` is `logging.ERROR`

#### Scenario: Invalid severity
- **WHEN** options are created with `min_severity` equal to `"loud"`, `"12"`, `-1` or `True`
- **THEN** `ConfigurationError` is raised

#### Scenario: Immutability
- **WHEN** an attribute of an options instance is assigned
- **THEN** `dataclasses.FrozenInstanceError` is raised

### Requirement: Format template validation
The `format` option SHALL default to `BaseLoggerOptions.DEFAULT_FORMAT` and MUST only use the placeholders `timestamp`, `severity`, `logger`, `trace_id`, `parent_span_id`, `span_id` and `message`, optionally with format specifications. The system MUST raise `ConfigurationError` for an empty format, an unknown, positional or empty placeholder, attribute or index access, unbalanced braces, or a specification that cannot be applied to a string.

#### Scenario: Valid templates
- **WHEN** options are created with `"{severity:<8} {message}"` or `"plain {{literal}} {logger}"`
- **THEN** the format is kept unchanged

#### Scenario: Invalid templates
- **WHEN** options are created with `""`, `"{unknown}"`, `"{}"`, `"{message.__class__}"`, `"{severity:d}"` or `"{message"`
- **THEN** `ConfigurationError` is raised

### Requirement: Line content
A logger SHALL write one line per record built from the format, where `timestamp` is the UTC creation time in ISO 8601 with milliseconds and suffix `Z`, `severity` is the level name, `logger` is the logger name and `message` is the message with its arguments applied. `trace_id`, `parent_span_id` and `span_id` SHALL be those of `Activity.current()` at writing time.

#### Scenario: Inside an activity
- **WHEN** a record is logged while an `Activity` is current
- **THEN** the line contains that activity's trace id, parent span id and span id

#### Scenario: No activity
- **WHEN** a record is logged with the default format and no current activity
- **THEN** the three identifier fields are `-`

#### Scenario: Root activity
- **WHEN** a record is logged inside a root activity
- **THEN** `parent_span_id` is `-`

#### Scenario: Concurrent tasks
- **WHEN** concurrent asyncio tasks each run in their own activity and log
- **THEN** each line carries the identifiers of its own task

### Requirement: Line escaping and traceback
Control characters (C0, DEL, C1, U+2028, U+2029) and lone surrogates in the message and the logger name MUST be escaped as literal text (`\r`, `\n`, `\t`, `\xNN`, `\uNNNN`) so a record is one line. The traceback of `exc_info` and the `stack_info` SHALL follow the line, with every physical line escaped the same way and indented by four spaces.

#### Scenario: Escaping and traceback
- **WHEN** a message contains a newline and the record has exception info
- **THEN** the newline is written as `\n` text and the traceback follows on indented lines

#### Scenario: Other control characters
- **WHEN** a message or logger name contains ESC, a vertical tab, U+0085, U+2028 or a lone surrogate
- **THEN** each is written as escaped text and no raw control character remains

#### Scenario: Exception text with line breaks
- **WHEN** an exception message contains a newline followed by text that looks like a record
- **THEN** that text is written indented and escaped, and never at the start of a physical line

### Requirement: Filtering and failure isolation
`BaseLogger.emit` SHALL write nothing when `enabled` is `False` or the record level is below `severity_level`. Any exception raised while formatting or writing MUST NOT reach the caller and SHALL be reported through `handleError`.

#### Scenario: Below minimum or disabled
- **WHEN** a record below `min_severity` is emitted, or the logger is disabled
- **THEN** nothing is written

#### Scenario: Failing stream
- **WHEN** the destination raises while writing
- **THEN** no exception reaches the caller and `handleError` is invoked

#### Scenario: Unformattable message
- **WHEN** the record's arguments do not match its message
- **THEN** no exception reaches the caller and nothing is written

#### Scenario: Abstract base
- **WHEN** `BaseLogger` is instantiated directly
- **THEN** `TypeError` is raised

### Requirement: Attaching to logging
`BaseLogger.attach(logger=None)` SHALL add the handler once to the given logger, or to the root logger when `None`, and SHALL lower the logger's effective level to the handler's level when it is higher, never raising it. `detach` SHALL remove the handler, do nothing when it is not attached, and not restore the level.

#### Scenario: Attach twice
- **WHEN** `attach` is called twice and a record is logged
- **THEN** the record is written once

#### Scenario: Level adjustment
- **WHEN** a logger at `WARNING` receives a handler with minimum severity `INFO`, or a logger at `DEBUG` receives it
- **THEN** the first logger's level becomes `INFO` and the second stays `DEBUG`

#### Scenario: Detach
- **WHEN** `detach` is called on an attached handler, and again when not attached
- **THEN** output stops after the first call and the second has no effect

### Requirement: Console output
`ConsoleLogger` SHALL write each line followed by a newline to standard error for records of level `ERROR` and above and to standard output otherwise, flushing after each write. `ConsoleLoggerOptions` SHALL accept optional `stdout` and `stderr` streams that override them; when they are `None`, `sys.stdout` and `sys.stderr` MUST be looked up at write time. Characters the stream encoding cannot represent MUST be written as backslash escapes, never losing the record.

#### Scenario: Routing by severity
- **WHEN** an `INFO` record and an `ERROR` record are logged
- **THEN** the first goes to the stdout stream and the second to the stderr stream

#### Scenario: Streams read at write time
- **WHEN** `sys.stdout` is replaced after the logger is created and no stream is configured
- **THEN** the next line is written to the new `sys.stdout`

#### Scenario: Unencodable characters
- **WHEN** a record with `é` and a lone surrogate is written to an ASCII stream
- **THEN** the line is written with `\xe9` and `\udc80` as text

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

### Requirement: Flat file writing
`FlatFileLogger` SHALL create the directory (mode `0o700`) and file (mode `0o600`) on construction, append to existing content, never follow a symbolic link at the file path, and write lines as UTF-8 with `\n` terminators, flushing each record, writing unencodable characters as backslash escapes. It MUST raise `ConfigurationError` when the directory cannot be created or listed, or the file cannot be opened, releasing the file; `close` SHALL release the file.

#### Scenario: Creation
- **WHEN** the logger is created for a directory that does not exist
- **THEN** the directory and the file exist

#### Scenario: Existing content
- **WHEN** the logger is created on a file with content and a record is logged
- **THEN** the content is kept and the line is appended

#### Scenario: Close
- **WHEN** `close` is called
- **THEN** the file is closed

#### Scenario: Unusable path
- **WHEN** the file name refers to an existing directory
- **THEN** `ConfigurationError` is raised

#### Scenario: Private permissions
- **WHEN** the logger creates the directory and the file
- **THEN** group and others have no access to either

#### Scenario: Symbolic link
- **WHEN** the file path is a symbolic link
- **THEN** `ConfigurationError` is raised and the link target is not modified

#### Scenario: Listing failure at start
- **WHEN** listing the directory fails while the logger starts
- **THEN** the opened file is closed and `ConfigurationError` is raised

#### Scenario: Unencodable characters
- **WHEN** the format contains a lone surrogate
- **THEN** it is written as `\udcff` text, the record is kept and the size counts the escaped bytes

### Requirement: Flat file rotation
When the next line would push a non-empty active file past `max_bytes`, `FlatFileLogger` SHALL rename it to `<stem>.<n><suffix>` (n: highest number in use plus one) and start a new file. An oversized line MUST be written whole, alone. If listing or renaming fails, or the file cannot be reopened, the error SHALL go to `handleError`; writing MUST continue and the file MUST be reopened on the next record.

#### Scenario: Rotation
- **WHEN** the next record does not fit in the active file
- **THEN** the file becomes `app.1.log` and the record is written to a new `app.log`

#### Scenario: Exact fit
- **WHEN** a record exactly fills the file
- **THEN** no rotation occurs

#### Scenario: Numbering after restart
- **WHEN** a new logger starts in a directory containing `app.3.log`
- **THEN** the next rotation produces `app.4.log`

#### Scenario: Full file at start
- **WHEN** the active file already exceeds `max_bytes` when the logger starts and a record is logged
- **THEN** the old content is rotated whole and the record goes to a new `app.log`

#### Scenario: Name without extension
- **WHEN** the file name is `app` and rotation happens
- **THEN** the rotated file is `app.1`

#### Scenario: Oversized record
- **WHEN** a record larger than `max_bytes` is logged
- **THEN** it is written whole, alone in a fresh file

#### Scenario: Failed rotation
- **WHEN** the rename fails
- **THEN** `handleError` is invoked and writing continues in the current file

#### Scenario: Listing failure during rotation
- **WHEN** listing the directory fails while rotating
- **THEN** `handleError` is invoked and the open file keeps receiving records

#### Scenario: Failed reopen
- **WHEN** the file cannot be reopened after a rotation
- **THEN** `handleError` is invoked, and once the file can be opened the next record is written to it

#### Scenario: Failed rename restarts the size count
- **WHEN** the rename fails and more records follow
- **THEN** the rotation is not retried until another `max_bytes` have been written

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
