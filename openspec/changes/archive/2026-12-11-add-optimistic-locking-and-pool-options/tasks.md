## 1. Implementation
- [x] 1.1 Add `VersionedModel` with the `version` column and `version_id_col`
- [x] 1.2 Compare the version in `BaseRepository.update` and map `StaleDataError` to `ConflictError`
- [x] 1.3 Add the validated pool and timeout fields to `DatabaseOptions`
- [x] 1.4 Pass the set values to `create_async_engine` in `Database`

## 2. Tests
- [x] 2.1 Unit tests for versioned updates (matching, stale, missing version, concurrent change)
- [x] 2.2 Unit tests for the option validation and their effect on the engine

## 3. Documentation
- [x] 3.1 Add the `### Added` entry to `docs/project.en.md` and `docs/project.es.md`
