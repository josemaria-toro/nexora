## MODIFIED Requirements

### Requirement: Database source
`DatabaseSource(session)` SHALL read the table `public.settings` (`SettingModel`, `SettingsRepository`) with a single statement, in order of identifier, so concurrent writes cannot skip or repeat a row, and return one entry per row, with a normalised key and `is_encrypted` equal to `is_secret`. It MUST only read, inside a savepoint, and MUST raise `ConfigurationError` without values when the table cannot be read or a key cannot be normalised.

#### Scenario: Rows become entries
- **WHEN** the table has the rows `Session:IDLE_TIME` and a row with `is_secret` true
- **THEN** `load()` returns normalised keys and the secret entry has `is_encrypted` true

#### Scenario: More than one page
- **WHEN** the table holds more rows than one page
- **THEN** all rows are returned, each exactly once, with one statement

#### Scenario: Read failure
- **WHEN** the database raises an error while reading
- **THEN** `ConfigurationError` is raised and the session remains usable

#### Scenario: Session is not committed or closed
- **WHEN** `load()` finishes
- **THEN** the caller's session is neither committed nor closed
