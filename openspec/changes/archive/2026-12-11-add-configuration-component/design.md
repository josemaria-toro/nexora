## Context
The configuration component lives in `nexora/configuration/`. It depends on `nexora.errors` (`ConfigurationError`, `NotFoundError`, `TypeCastError`), `nexora.core.Convert` for type conversion, `nexora.cryptography` (`BaseCipher`, `Aes256GcmCipher`) for secrets and `nexora.persistence` (`BaseModel`, `BaseRepository`) for the database table.

## Goals / Non-Goals
- Goals: uniform normalised keys across sources; deterministic precedence; typed reads; secrets decrypted only on explicit request; no sensitive data in logs or errors.
- Non-Goals: reloading or watching sources at runtime; writing configuration; key lookup with normalisation at read time (lookups are exact); YAML, TOML or other formats.

## Decisions
- Abstract contracts `BaseSource` and `BaseConfigurationProvider` (ABC) so the builder and applications depend on types, not implementations.
- `Entry` is a frozen dataclass whose `value` is excluded from `repr`, because it may be a secret.
- Keys are normalised once, at load time, by the stateless `KeyNormalizer`; the provider looks keys up exactly as given.
- Precedence is fixed by source kind (environment < JSON files < database), not by call order; the builder keeps three lists and merges in that order, so the last source of a kind wins.
- Failures of sources are wrapped into `ConfigurationError` naming the source and never the cause, to avoid leaking content.
- The database source reads in pages of 100 inside a savepoint (`begin_nested`), expunges rows and never commits or closes the caller's session.
- The cipher is injected or created from the environment variable `CONFIG_SECRET_KEY`, which is never loaded as a setting.
- Deltas: 9 (within the limit of 10).

## Risks / Trade-offs
- Normalisation can make distinct raw keys collide; this is reported as an error only within a single source.
- The database source name is fixed as `database table 'public.settings'`, coupling messages to the schema.
- Secret read failures are all reported as `NotFoundError` to avoid revealing why a secret is unreadable.

## Open Questions
None.
