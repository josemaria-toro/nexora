## ADDED Requirements

### Requirement: Settings table comments
The system SHALL declare a comment on the `settings` table and on each of its columns: `key` (form `section:key`), `value` (text; base64 of nonce and ciphertext when `is_secret` is true) and `is_secret` (the value is encrypted with the master key).

#### Scenario: Table and column comments
- **WHEN** the metadata of `SettingModel` is inspected
- **THEN** the table and each of its columns, including `id`, `created_at` and `updated_at`, have a non-empty comment
