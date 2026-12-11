## Context
`ConfigurationBuilder.build()` resolves an optional cipher but never checks whether the merged entries need one. `ConfigurationProvider.get_secret` maps every failure to `NotFoundError`, the type that callers catch to apply defaults. `JsonFileSource` marks every entry encrypted for a secret file without checking the value type.

## Goals / Non-Goals
Goals:
- Fail fast at build time when secrets cannot be decrypted for lack of a cipher.
- Distinguish an absent key (`NotFoundError`) from an integrity or configuration failure (`ConfigurationError`).
- Reject non-text values in a secret JSON file.

Non-Goals:
- Decrypting every secret at build time (a wrong key or tampered token still fails on read).
- Changing the database source: its value column is non-null text.

## Decisions
- After merging, if the cipher is `None`, `build()` collects the sorted keys of the encrypted entries and raises `ConfigurationError` listing the keys only. Overridden entries are not considered, since only the merged result matters.
- `get_secret` raises `ConfigurationError` for a non-secret key, a missing cipher and a `CryptographyError`; the original cause is not chained, so no value leaks.
- `JsonFileSource._flatten` raises `ConfigurationError` naming the key and the file when `is_secret` is true and the value is not a `str`.

Deltas: 3 (within the limit of 10).

## Risks / Trade-offs
- Products that built a provider with secret sources and no key (and never read the secrets) now fail at startup; that is the intended behaviour.
- Callers that relied on `NotFoundError` from `get_secret` for non-secret keys must catch `ConfigurationError`.

## Open Questions
None.
