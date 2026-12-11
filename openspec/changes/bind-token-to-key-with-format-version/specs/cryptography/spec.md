## MODIFIED Requirements

### Requirement: Cipher contract
The system SHALL provide an abstract `BaseCipher` that declares exactly the abstract synchronous operations `encrypt(secret: str, context: str | None = None) -> str` and `decrypt(token: str, context: str | None = None) -> str`. A subclass that does not implement both operations MUST NOT be instantiable.

#### Scenario: Contract is abstract
- **WHEN** `BaseCipher()` is instantiated directly
- **THEN** a `TypeError` is raised

#### Scenario: Incomplete subclass
- **WHEN** a subclass implementing only `encrypt` is instantiated
- **THEN** a `TypeError` is raised

#### Scenario: Complete subclass
- **WHEN** a subclass implements both `encrypt` and `decrypt` and is instantiated
- **THEN** the instance is created and its operations can be called

#### Scenario: Context is optional
- **WHEN** `encrypt` or `decrypt` is called without a context
- **THEN** the call is valid and behaves as before

### Requirement: Encryption format
Without a context, `Aes256GcmCipher.encrypt` SHALL return the base64 of a random 12-byte nonce followed by the AES-256-GCM ciphertext and 16-byte tag with no associated data, the same format as the `SecretCipher` of `oauth-http-proxy`. With a context it SHALL return the base64 of the version byte `0x01`, the nonce and the ciphertext with its tag, using the UTF-8 context as associated data. Each call MUST use a fresh nonce.

#### Scenario: Output layout
- **WHEN** the 3-character secret "abc" is encrypted without a context
- **THEN** the base64-decoded result has 12 + 3 + 16 bytes

#### Scenario: Versioned output layout
- **WHEN** the 3-character secret "abc" is encrypted with the context "a:b"
- **THEN** the base64-decoded result has 1 + 12 + 3 + 16 bytes and starts with the byte 0x01

#### Scenario: Non-deterministic output
- **WHEN** the same secret is encrypted twice
- **THEN** the two results are different

#### Scenario: Interoperability with the library
- **WHEN** a token produced without a context is decrypted directly with `AESGCM` using the first 12 bytes as nonce and no associated data, or one produced with a context is decrypted using bytes 1 to 13 as nonce and the context as associated data
- **THEN** the original secret is obtained

### Requirement: Round-trip decryption
`Aes256GcmCipher.decrypt` SHALL return the original secret for any token produced by `encrypt` with the same key and, for a versioned token, the same context, including empty, Unicode and very long secrets. It SHALL also decrypt legacy tokens, whatever the context given, including values created by other implementations.

#### Scenario: Round trip
- **WHEN** secrets such as "", "a", a Unicode text and a 10000-character text are encrypted and then decrypted, with and without a context
- **THEN** each decrypted value equals the original secret

#### Scenario: Value from the sibling project
- **WHEN** a value built as base64(nonce + AESGCM ciphertext) with the same key is decrypted, with or without a context
- **THEN** the original secret is returned

#### Scenario: Legacy token starting with the version byte
- **WHEN** a legacy token whose nonce starts with the byte 0x01 is decrypted
- **THEN** the original secret is returned

### Requirement: Decryption failures
`Aes256GcmCipher.decrypt` MUST raise `CryptographyError` (a `BaseError`) with the message "The secret cannot be decrypted" when the token is not strict base64, has 12 raw bytes or fewer, has been altered, was encrypted with another key, was encrypted with another context, or does not decode to UTF-8.

#### Scenario: Not base64
- **WHEN** "this is not base64!" is decrypted
- **THEN** `CryptographyError` is raised

#### Scenario: Truncated token
- **WHEN** a token containing only a 12-byte nonce is decrypted
- **THEN** `CryptographyError` is raised

#### Scenario: Altered token
- **WHEN** one bit of a valid token is flipped and the result is decrypted
- **THEN** `CryptographyError` is raised

#### Scenario: Different key
- **WHEN** a token is decrypted by a cipher with another master key
- **THEN** `CryptographyError` is raised

#### Scenario: Different context
- **WHEN** a token encrypted with the context "a:b" is decrypted with the context "a:c" or without a context
- **THEN** `CryptographyError` is raised

#### Scenario: Plaintext is not UTF-8
- **WHEN** a correctly authenticated token whose plaintext is the byte 0xFF is decrypted
- **THEN** `CryptographyError` is raised
