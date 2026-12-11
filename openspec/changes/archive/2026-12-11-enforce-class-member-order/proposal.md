## Why

The Python guide requires a fixed order of class members, but nothing checks it and nine classes drifted from it (issue #33). Package `__init__.py` rules (docstring, sorted `__all__`) are not checked either.

## What Changes

- Reorder the members of the nine classes that violate the guide (pure moves, no behaviour change).
- Add architecture tests that check the class member order, the `__init__.py` docstring and the sorted `__all__`.

## Impact

- Affected spec: `test-environment` (one added requirement).
- Affected code: `nexora/cache`, `nexora/configuration`, `nexora/logging`, `nexora/oauth`, `nexora/persistence` (member order only) and `tests/architecture`.
- No public API or behaviour change.
