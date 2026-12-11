## Why
Encrypted configuration that cannot be decrypted is reported too late and with the wrong error:
- `build()` succeeds when there are encrypted entries and no cipher (`CONFIG_SECRET_KEY` unset), and a secret JSON file may hold values that are not text. The application starts and only fails at the first `get_secret`, with a misleading `NotFoundError` (#1).
- `get_secret` raises `NotFoundError` for a non-secret key, a missing cipher and a decryption failure. Callers that catch `NotFoundError` to apply defaults silently fall back to the default after a key rotation or a corrupted value, instead of surfacing the error (#2).

## What Changes
- `ConfigurationBuilder.build()` raises `ConfigurationError` naming the keys (never the values) when the merged configuration holds encrypted entries and there is no cipher.
- `JsonFileSource.load()` raises `ConfigurationError` when the file is secret and a value is not text.
- `get_secret` raises `NotFoundError` only when the key is absent; a non-secret key, a missing cipher and a decryption failure raise `ConfigurationError`.

## Impact
- Affected capability: `configuration` (3 modified requirements).
- Affected code: `nexora/configuration/configuration_builder.py`, `configuration_provider.py`, `json_file/json_file_source.py`, their tests and the project documents.
- Behaviour change: builds with encrypted entries and no cipher now fail; `get_secret` no longer raises `NotFoundError` for non-secret keys, a missing cipher or decryption failures. The database source needs no change: `settings.value` is a non-null text column.
- Closes #1, #2.
