## MODIFIED Requirements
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
