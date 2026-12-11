## MODIFIED Requirements

### Requirement: Key normalisation
The system SHALL normalise keys with `KeyNormalizer.normalize` and `normalize_segments` into sections joined by `:`, each section in camelCase. It MUST raise `ConfigurationError` when there are no segments or a segment is empty or has a character other than ASCII letters, digits and `_`.

#### Scenario: Mixed styles are normalised
- **WHEN** `KeyNormalizer.normalize` receives `Session:IDLE_TIME`, `HTTPServer` or `a_b_c`
- **THEN** it returns `session:idleTime`, `httpServer` and `aBC` respectively

#### Scenario: Empty segment is rejected
- **WHEN** `KeyNormalizer.normalize` receives `a::b`, `___` or an empty string
- **THEN** it raises `ConfigurationError` saying the segment has no words

#### Scenario: Unsupported character is rejected
- **WHEN** `KeyNormalizer.normalize` receives `client-secret`, `client.secret`, `client secret` or `Über`
- **THEN** it raises `ConfigurationError` naming the segment

#### Scenario: No segments
- **WHEN** `KeyNormalizer.normalize_segments` receives an empty list
- **THEN** it raises `ConfigurationError` saying the key cannot be empty

### Requirement: Environment variables source
`EnvironmentVariablesSource(prefix, environ)` SHALL load only variables whose name starts with the case-sensitive prefix followed by `_` (or whose prefix already ends with `_`), remove the prefix, treat `__` as section separator and `_` as word separator, and return non-encrypted entries. It MUST skip `CONFIG_SECRET_KEY` and variables that are only the prefix, and MUST raise `ConfigurationError` for an empty prefix or a name that cannot be normalised (naming the variable, not its value).

#### Scenario: Prefixed variables become entries
- **WHEN** the prefix is `APP__` and the environment has `APP__SESSION__IDLE_TIME=30`
- **THEN** `load()` returns an entry with key `session:idleTime`, value `30` and `is_encrypted` false

#### Scenario: Prefix matches on a name boundary
- **WHEN** the prefix is `APP` and the environment has `APP_MODE=x`, `APPDATA=y` and `APPLICATION_X=z`
- **THEN** `load()` returns only the entry `mode`

#### Scenario: Master key is never loaded
- **WHEN** `CONFIG_SECRET_KEY` is present and matches the prefix
- **THEN** no entry is returned for it

#### Scenario: Empty prefix
- **WHEN** the source is created with an empty prefix
- **THEN** `ConfigurationError` is raised

#### Scenario: Invalid variable name
- **WHEN** a prefixed variable name has a segment with no words
- **THEN** `load()` raises `ConfigurationError` mentioning the variable name and not the value

### Requirement: JSON file source
`JsonFileSource(file_name, is_optional, is_secret)` SHALL read a UTF-8 JSON file, with or without a leading byte order mark, whose root is an object, flatten nested objects joining names with `:`, normalise keys, keep arrays as lists under their parent key and keep scalar JSON types. Entries SHALL be marked encrypted if and only if `is_secret` is true.

#### Scenario: Nested objects are flattened
- **WHEN** the file contains `{"Database": {"MAX_SIZE": 5, "hosts": ["a", "b"]}}`
- **THEN** `load()` returns `database:maxSize` with the integer 5 and `database:hosts` with the list `["a", "b"]`

#### Scenario: Byte order mark is ignored
- **WHEN** the file starts with a UTF-8 byte order mark
- **THEN** `load()` returns its entries as if it had none

#### Scenario: Secret file
- **WHEN** the source is created with `is_secret=True`
- **THEN** every entry has `is_encrypted` true

#### Scenario: Missing optional file
- **WHEN** the file does not exist and `is_optional` is true
- **THEN** `load()` returns no entries

### Requirement: JSON file errors
`JsonFileSource.load()` MUST raise `ConfigurationError` when a required file is missing, cannot be read, is not valid UTF-8 or valid JSON, repeats a name within an object, contains `NaN`, `Infinity` or `-Infinity`, has a root that is not an object, contains a key that cannot be normalised, or, for a secret file, holds a value that is not text. Messages SHALL name the file and MUST NOT include its content.

#### Scenario: Missing required file
- **WHEN** the file does not exist and `is_optional` is false
- **THEN** `ConfigurationError` is raised

#### Scenario: Invalid JSON
- **WHEN** the file content is not valid JSON
- **THEN** `ConfigurationError` is raised and its message and the logs do not contain the content

#### Scenario: Duplicate name
- **WHEN** an object in the file has the same name twice
- **THEN** `ConfigurationError` is raised naming the file, not the content

#### Scenario: Non-finite number
- **WHEN** the file contains `NaN`, `Infinity` or `-Infinity` as a value
- **THEN** `ConfigurationError` is raised

#### Scenario: Root is not an object
- **WHEN** the file root is an array
- **THEN** `ConfigurationError` is raised

#### Scenario: Secret file with a value that is not text
- **WHEN** the file is secret and a value is a number, boolean, null or array
- **THEN** `ConfigurationError` is raised naming the key and the file, not the value
