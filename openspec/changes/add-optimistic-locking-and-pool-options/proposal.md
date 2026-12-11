## Why
- `BaseRepository.update` loads the row, copies the values and flushes with no version check, so two concurrent updates from stale copies overwrite each other silently and `updated_at` hides the loss (#26).
- `Database` creates its engine with SQLAlchemy defaults only; `DatabaseOptions` cannot set the pool size, the wait for a free connection, the connection age or the connect timeout, so under load requests queue for 30 s and an unresponsive database blocks them without a bound (#29).

## What Changes
- New abstract `VersionedModel` (inherits `BaseModel`) with a non-null integer `version` column used as the SQLAlchemy `version_id_col`. It is opt-in: models that inherit only from `BaseModel` behave as before.
- `BaseRepository.update` raises `ConflictError` when the `version` of a versioned model is not null and differs from the stored one, or when a concurrent change makes the flush match no row.
- `DatabaseOptions` gets the optional, validated fields `pool_size`, `max_overflow`, `pool_timeout`, `pool_recycle` and `connect_timeout`; `Database` passes the ones that are set to `create_async_engine`.

## Impact
- Affected capability: `persistence` (3 modified requirements, 1 added).
- Affected code: `nexora/persistence/` (`versioned_model.py`, `base_repository.py`, `database.py`, `database_options.py`, `__init__.py`), its tests and the project documents.
- Backward compatible: every new field is optional and the versioning is opt-in. Tables of versioned models need the `version` column.
- Closes #26, #29.
