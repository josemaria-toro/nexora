## Why
Components need to protect secrets (for example stored credentials) without depending on a concrete algorithm or library. The `cryptography` component provides a cipher contract and an AES-256-GCM implementation whose output format is compatible with the sibling `oauth-http-proxy` project. This change documents the behaviour already implemented.

## What Changes
- Add the abstract `BaseCipher` contract with the synchronous operations `encrypt` and `decrypt`.
- Add `Aes256GcmCipherOptions`, a frozen and self-validating options object holding the base64 master key.
- Add `Aes256GcmCipher`, which encrypts to base64 of nonce + ciphertext + tag and decrypts it back.
- Map every failure to `CryptographyError` (and invalid options to `ConfigurationError`) without leaking key, secret or encrypted text.
- Export the public API from `nexora.cryptography`.

## Impact
- Capabilities: `cryptography`
- Affected code: `nexora/cryptography/`, `tests/cryptography/`
