# configuration Specification

## Purpose

Provide a configuration provider that merges environment variables, JSON files and the database with a fixed precedence, reads typed values and decrypts secrets with the master key.

## Requirements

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

### Requirement: Entries and source contract
The system SHALL represent each loaded value as an immutable `Entry` (key, value, is_encrypted, source) whose `repr` MUST NOT contain the value. Every source SHALL implement `BaseSource`, exposing a `name` and an async `load()` that returns normalised entries.

#### Scenario: Entry representation hides the value
- **WHEN** the `repr` of an `Entry` is taken
- **THEN** the value does not appear in it

#### Scenario: Entry is immutable
- **WHEN** a field of an `Entry` is assigned
- **THEN** the assignment fails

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

### Requirement: Builder merge and precedence
`ConfigurationBuilder` SHALL provide chainable `add_environment_variables(prefix)`, `add_json_file(file_name, is_optional, is_secret)` and `add_database(session)`, and `build()` SHALL return a provider merging all sources. For a key defined in several sources, database MUST override JSON files and JSON files MUST override environment variables, whatever the order of the calls; among sources of the same kind the last one added prevails.

#### Scenario: Precedence is independent of call order
- **WHEN** the same key is defined in an environment source, a JSON file and the database, added in any order
- **THEN** the provider returns the database value, or the JSON value if there is no database entry

#### Scenario: Last source of a kind wins
- **WHEN** two JSON files define the same key
- **THEN** the value of the file added last is returned

#### Scenario: Chaining and defaults
- **WHEN** the add methods are called
- **THEN** each returns the builder, and the process environment is used if no `environ` was given

### Requirement: Builder failures and cipher resolution
`build()` MUST raise `ConfigurationError` when a source fails (wrapped in a message naming the source, not the cause), a source defines a normalised key twice, the master key is invalid, or encrypted entries exist and there is no cipher (naming keys, not values). The builder SHALL use the given `cipher`; otherwise, with a non-empty `CONFIG_SECRET_KEY` it SHALL create an `Aes256GcmCipher`; otherwise there is no cipher.

#### Scenario: Duplicate key in one source
- **WHEN** a JSON file has keys `max_size` and `maxSize` in the same object
- **THEN** `build()` raises `ConfigurationError` naming the source and the key

#### Scenario: Cipher from the environment
- **WHEN** no cipher is given and `CONFIG_SECRET_KEY` is set to a valid key
- **THEN** secrets can be read through the provider

#### Scenario: Given cipher wins
- **WHEN** both a cipher and `CONFIG_SECRET_KEY` are supplied
- **THEN** the given cipher is used

#### Scenario: No master key
- **WHEN** `CONFIG_SECRET_KEY` is missing or empty, no cipher is given and an entry is encrypted
- **THEN** `build()` raises `ConfigurationError` naming the key and not the value

#### Scenario: No master key without encrypted entries
- **WHEN** `CONFIG_SECRET_KEY` is missing and no entry is encrypted
- **THEN** `build()` succeeds

### Requirement: Provider typed reads and secrets
`ConfigurationProvider.get_value(key, value_type=str)` SHALL return the value converted to the type without decrypting it, and `get_secret` SHALL decrypt an encrypted text value with the cipher, using the normalised key as the cipher context, and convert it. Keys MUST be matched exactly. `get_secret` MUST raise `NotFoundError` only for an absent key. Values, secrets and encrypted texts MUST NOT appear in errors, logs or representations.

#### Scenario: Typed value
- **WHEN** `get_value("session:idleTime", int)` is called for the text `30`
- **THEN** the integer 30 is returned

#### Scenario: Missing key or different case
- **WHEN** `get_value` is called with a key that does not exist exactly as given
- **THEN** `NotFoundError` is raised

#### Scenario: Provider keeps its own copy
- **WHEN** the mapping passed to the provider is modified afterwards
- **THEN** the provider's reads are unchanged

#### Scenario: Encrypted value read as value
- **WHEN** `get_value` is called for an encrypted entry
- **THEN** the encrypted text is returned undecrypted

#### Scenario: Secret is decrypted
- **WHEN** `get_secret` is called for an encrypted entry and the cipher matches
- **THEN** the clear text is returned, converted if a type is given

#### Scenario: Legacy secret is decrypted
- **WHEN** `get_secret` is called for an entry whose text was encrypted without a context
- **THEN** the clear text is returned

#### Scenario: Secret bound to another key
- **WHEN** the text encrypted with the context of one key is stored under another key and `get_secret` is called for it
- **THEN** `ConfigurationError` is raised without revealing any value

#### Scenario: Missing secret
- **WHEN** `get_secret` is called for a key that does not exist
- **THEN** `NotFoundError` is raised

#### Scenario: Secret errors
- **WHEN** `get_secret` is called for a non-encrypted key, without a cipher, or with a cipher that cannot decrypt the value
- **THEN** `ConfigurationError` is raised without revealing any value

#### Scenario: Failed conversion
- **WHEN** a value cannot be converted to the requested type
- **THEN** `TypeCastError` is raised naming the key, source and type, not the value

### Requirement: Builder and key normalizer traces
`ConfigurationBuilder.add_database`, `add_environment_variables` and `add_json_file` SHALL log a DEBUG record per source added, and `KeyNormalizer.normalize_segments` SHALL log a DEBUG record on entry and a WARNING when it rejects a key. No record MAY contain key text, prefixes, file names or values.

#### Scenario: Rejected key
- **WHEN** `KeyNormalizer.normalize("Session:bad key")` fails with DEBUG logging enabled
- **THEN** one DEBUG and one WARNING record are logged and neither contains `bad key`
### Requirement: Settings table comments
The system SHALL declare a comment on the `settings` table and on each of its columns: `key` (form `section:key`), `value` (text; base64 of nonce and ciphertext when `is_secret` is true) and `is_secret` (the value is encrypted with the master key).

#### Scenario: Table and column comments
- **WHEN** the metadata of `SettingModel` is inspected
- **THEN** the table and each of its columns, including `id`, `created_at` and `updated_at`, have a non-empty comment
