## Context
`Aes256GcmCipher` encrypts with `AESGCM.encrypt(nonce, data, None)` and the token has no version. The configuration provider decrypts the stored text of an entry without telling the cipher which key it belongs to. The legacy format is intentionally shared with `oauth-http-proxy` and is used by the OAuth sessions.

## Goals / Non-Goals
Goals:
- Bind a token to a context (the configuration key) so it cannot be moved to another one.
- Add a format version marker so a key identifier can be added later without breaking tokens.
- Keep every existing token decryptable and the legacy output when no context is used.

Non-Goals:
- Master key rotation or a key identifier (only the version marker that makes it possible).
- Rejecting legacy tokens when a context is given (that would break stored data; a later change can add a strict mode).
- Changing the OAuth session encryption.

## Decisions
- `BaseCipher.encrypt(secret, context=None)` and `decrypt(token, context=None)`; the context is optional text.
- Versioned token: base64(`0x01` || 12-byte nonce || ciphertext || tag), the context encoded as UTF-8 is the associated data. It is produced only when a context is given; without one the legacy format is produced, so interoperability and existing flows do not change.
- `decrypt` tries the versioned format first when the first byte is `0x01` and the token is long enough, then the legacy format (no associated data). A legacy token whose random first byte is `0x01` therefore still decrypts through the fallback, and a failed versioned attempt never leaks which step failed.
- A legacy token ignores the context, so old tokens remain copyable until they are re-encrypted with the key as context; this is the price of backward compatibility.
- `ConfigurationProvider.get_secret` passes the normalised key of the entry as context.
- Logs and errors keep their fixed messages; no context, key or token is logged.

Deltas: 5 (within the limit of 10).

## Risks / Trade-offs
- Existing secrets stay unbound until they are encrypted again with the key as context.
- A `BaseCipher` subclass that does not accept `context` fails when used by the configuration provider; the contract change is documented in the changelog.
- A secret encrypted with a context cannot be read by tools that only know the legacy format.

## Open Questions
None.
