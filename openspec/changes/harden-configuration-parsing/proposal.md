## Why

Four defects in how the configuration capability parses its inputs let wrong
configuration load silently or fail confusingly:

- A JSON file saved with a UTF-8 byte order mark (BOM) is rejected as "not valid
  JSON" (#3).
- A JSON file with duplicate object names keeps only the last value, and `NaN` or
  `Infinity` are accepted as numbers (#4).
- Key normalisation drops every character that is not an ASCII letter or digit, so
  `client-secret`, `client.secret` and `Über` silently become other keys (#5).
- An environment prefix such as `APP` also matches `APPDATA` or `APPLICATION_X`,
  and unrelated variables can abort the build (#6).

## What Changes

- `JsonFileSource` reads the file with `utf-8-sig` so a leading BOM is ignored.
- `JsonFileSource` rejects duplicate object names and the constants `NaN`,
  `Infinity` and `-Infinity` with `ConfigurationError`.
- `KeyNormalizer` rejects any segment that contains a character other than ASCII
  letters, digits and `_` with `ConfigurationError`.
- `EnvironmentVariablesSource` matches the prefix on a name boundary: the next
  character after the prefix must be `_` (unless the prefix already ends with `_`).

## Impact

- Specs: `configuration` (4 modified requirements).
- Code: `nexora/configuration/key_normalizer.py`,
  `nexora/configuration/json_file/json_file_source.py`,
  `nexora/configuration/environment_variables/environment_variables_source.py`.
- Behaviour change: keys with `-`, `.`, spaces or non-ASCII letters now fail instead
  of being rewritten. Issues: #3, #4, #5, #6.
