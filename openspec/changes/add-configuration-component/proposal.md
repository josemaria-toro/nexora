## Why
Applications built on nexora need one consistent way to read settings from environment variables, JSON files and a database table, to merge them with predictable precedence, and to read secrets without leaking them. The component already exists; this change documents its observable behaviour as a specification.

## What Changes
- Add `KeyNormalizer`, which turns raw keys into `<section>:<key>` camelCase keys.
- Add the sources `EnvironmentVariablesSource`, `JsonFileSource` and `DatabaseSource` (with `SettingModel` and `SettingsRepository`), all implementing `BaseSource` and producing `Entry` objects.
- Add `ConfigurationBuilder`, which loads the sources, merges them by precedence and builds a provider.
- Add `ConfigurationProvider` (contract `BaseConfigurationProvider`) with typed `get_value` and `get_secret`.
- Guarantee that values, secrets and encrypted texts never appear in logs, errors or representations.

## Impact
- Capabilities: `configuration`
- Affected code: `nexora/configuration/`, `tests/configuration/`
