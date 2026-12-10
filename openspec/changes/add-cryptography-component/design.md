## Context
Several components must store secrets encrypted. They need a small, synchronous, algorithm-agnostic contract, plus one concrete cipher. The stored format must match the `SecretCipher` of the sibling project `oauth-http-proxy` so existing values remain readable. Errors derive from the shared hierarchy in `nexora.errors` (`BaseError`, `CryptographyError`, `ConfigurationError`).

## Goals / Non-Goals
Goals:
- A `BaseCipher` abstract contract that consumers depend on.
- An AES-256-GCM implementation using the `cryptography` library (`AESGCM`).
- Fail-fast validation of the master key and no sensitive data in logs or errors.

Non-Goals:
- Key generation, rotation or storage.
- Associated data, streaming or async operations.
- Other algorithms.

## Decisions
- `BaseCipher` is an `ABC` with abstract `decrypt` and `encrypt`; operations are synchronous because they are CPU-only work.
- Options are a frozen dataclass validated in `__post_init__`, so an invalid options object cannot exist; `master_key` uses `field(repr=False)` to stay out of `repr`/`str`.
- Token format: base64 (standard alphabet, with padding) of a random 12-byte nonce (`os.urandom`) followed by ciphertext and 16-byte tag; no associated data.
- Decryption uses strict base64 (`validate=True`) and requires more than 12 raw bytes.
- All library and decoding errors are caught and re-raised as `CryptographyError` with fixed messages and `from None`, so no cause or context leaks the data.
- Logging: `debug` for each operation, `warning` for failures; never the key, secret or token.
- Public API exported with `__all__` from `nexora.cryptography`.
- Deltas: 9 (within the limit of 10).

## Risks / Trade-offs
- Random 96-bit nonces under one key are safe only up to a large number of encryptions (about 2^32); there is no key rotation.
- Failure messages are generic, which makes debugging harder but avoids leaking data.
- Key rotation or a versioned token format would require a format change.

## Open Questions
None.
