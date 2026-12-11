## Why
The database guide (section 10) requires a comment on each table and each non-obvious column, and section 9 requires personal-data columns to be identified. No model sets a table comment, the base columns (`id`, `created_at`, `updated_at`, `version`) and the foreign keys have none, and the settings columns lack the comments of guide section 10.1 (issue #37).

## What Changes
- `BaseModel` and `VersionedModel` comment their columns, so every table inherits the comments.
- Every model (`settings`, `applications`, `application_domains`, `sessions`) gets a table comment in `__table_args__`.
- The `settings` columns carry the comments of the guide (`value` holds ciphertext when `is_secret`).
- Foreign keys carry a comment and the personal-data columns of `sessions` (`ip_address`, `subject`, `user_name`, `user_email`) are marked as personal data.

## Impact
- Capabilities: `persistence` (modifies "Base model with common columns and naming convention" and "Versioned model for optimistic concurrency"), `configuration` and `oauth-sessions` (add requirements).
- Code: `nexora/persistence/base_model.py`, `versioned_model.py`, `nexora/configuration/database/setting_model.py`, `nexora/oauth/models/*.py`; tests in `tests/persistence`, `tests/configuration`, `tests/oauth`.
- Docs: changelog in `docs/project.en.md` and `docs/project.es.md`.
- Schema: comments only; no column, constraint or type changes.
