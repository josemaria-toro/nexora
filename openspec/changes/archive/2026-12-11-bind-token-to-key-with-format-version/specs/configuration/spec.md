## MODIFIED Requirements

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
