## Why

`DatabaseSource.load` reads the settings page by page, each page with its own count and select, under the default READ COMMITTED isolation. A setting inserted or deleted while the application builds its configuration shifts the rows between pages, so a setting can be skipped (a lower-precedence value is used silently) or returned twice (the build aborts with a duplicated key). Issue #8.

## What Changes

- `SettingsRepository` gains `select_all()`, which reads the whole table in order of identifier with a single statement.
- `DatabaseSource.load` uses it, so the load sees one consistent snapshot and no longer depends on paging.
- The requirement "Database source" is modified: one statement instead of every page.

## Impact

- Affected spec: `configuration` (1 modified requirement).
- Affected code: `nexora/configuration/database/`.
- Settings tables are small, so loading them in one statement is acceptable.
