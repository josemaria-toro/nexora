## Why

The Python guide (10.7) requires methods with behaviour to leave log traces. Several modules declare no logger or have state-changing methods with no trace, so the DEBUG log does not show which branch was taken (session not found, refresh lock skipped, configuration default used). Closes #34.

## What Changes

- Add DEBUG flow traces (identifiers only) to `SessionsRepository`, `ApplicationsRepository`, `ApplicationDomainsRepository`, `SessionService` lookups, `ConfigurationBuilder.add_*`, `KeyNormalizer.normalize_segments`, `Convert.to_*`, `ActivityContext.parse` and `UserSession.of`.
- Log a WARNING when `SessionsRepository.lock_for_refresh` returns `None` and when an option default is used in `from_configuration`.
- No behaviour, signature or member order changes.

## Impact

- Code: `nexora/oauth`, `nexora/configuration`, `nexora/core`, `nexora/diagnostics`.
- Docs: `### Changed` entry in `docs/project.en.md` and `docs/project.es.md`.
- Log volume at DEBUG grows; at the default INFO level only the new WARNINGs appear.
