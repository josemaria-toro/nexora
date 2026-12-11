## MODIFIED Requirements

### Requirement: JSON file errors
`JsonFileSource.load()` MUST raise `ConfigurationError` when a required file is missing, cannot be read, is not valid UTF-8 or valid JSON, has a root that is not an object, contains a key that cannot be normalised, or, for a secret file, holds a value that is not text. Messages SHALL name the file and MUST NOT include its content.

#### Scenario: Missing required file
- **WHEN** the file does not exist and `is_optional` is false
- **THEN** `ConfigurationError` is raised

#### Scenario: Invalid JSON
- **WHEN** the file content is not valid JSON
- **THEN** `ConfigurationError` is raised and its message and the logs do not contain the content

#### Scenario: Root is not an object
- **WHEN** the file root is an array
- **THEN** `ConfigurationError` is raised

#### Scenario: Secret file with a value that is not text
- **WHEN** the file is secret and a value is a number, boolean, null or array
- **THEN** `ConfigurationError` is raised naming the key and the file, not the value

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
`ConfigurationProvider.get_value(key, value_type=str)` SHALL return the value converted to the type without decrypting it, and `get_secret` SHALL decrypt an encrypted text value with the cipher and convert it. Keys MUST be matched exactly. `get_secret` MUST raise `NotFoundError` only for an absent key. Values, secrets and encrypted texts MUST NOT appear in errors, logs or representations.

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

#### Scenario: Missing secret
- **WHEN** `get_secret` is called for a key that does not exist
- **THEN** `NotFoundError` is raised

#### Scenario: Secret errors
- **WHEN** `get_secret` is called for a non-encrypted key, without a cipher, or with a cipher that cannot decrypt the value
- **THEN** `ConfigurationError` is raised without revealing any value

#### Scenario: Failed conversion
- **WHEN** a value cannot be converted to the requested type
- **THEN** `TypeCastError` is raised naming the key, source and type, not the value
