## MODIFIED Requirements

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
When the next line would push a non-empty active file past `max_bytes` (UTF-8 bytes), `FlatFileLogger` SHALL rename the file to `<stem>.<n><suffix>`, where n is one more than the highest number in the directory or already used, and start a new file with the configured name. A line larger than `max_bytes` MUST be written whole, alone in its file. If listing or renaming fails, the error SHALL go to `handleError` and writing MUST continue in the current file.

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
