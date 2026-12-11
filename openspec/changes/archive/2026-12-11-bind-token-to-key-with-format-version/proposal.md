## Why
The encrypted token is `nonce || ciphertext` with no associated data, no version and no key identity (#7):
- Any valid token decrypts under any configuration key, so someone with write access to the settings table but without the master key can copy the ciphertext of one secret onto another key and make a different secret be used than the one configured.
- There is no place to add a key identifier later, so rotating the master key cannot be gradual.

## What Changes
- `BaseCipher.encrypt` and `decrypt` accept an optional `context` text. `Aes256GcmCipher` uses it as AES-GCM associated data in a new versioned token format: base64 of a version byte (`0x01`), the 12-byte nonce and the ciphertext with its tag.
- `encrypt` without a context keeps producing the legacy format (compatible with `oauth-http-proxy` and with every token already stored); with a context it produces the versioned format.
- `decrypt` reads both formats: a versioned token only decrypts with the context it was encrypted with; a legacy token still decrypts (its context is ignored because it cannot be bound).
- `ConfigurationProvider.get_secret` passes the normalised key as the context.

## Impact
- Affected capabilities: `cryptography` (4 modified requirements), `configuration` (1 modified requirement).
- Affected code: `nexora/cryptography/`, `nexora/configuration/configuration_provider.py`, their tests and the project documents.
- Behaviour change: configuration secrets encrypted with the key as context are bound to that key; existing tokens keep working. Third-party `BaseCipher` implementations must accept the optional `context` argument.
- Closes #7.
