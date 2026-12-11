## MODIFIED Requirements

### Requirement: Base model with common columns and naming convention
The system SHALL provide `BaseModel`, an abstract declarative base whose tables have a UUID primary key `id` and the non-null, timezone-aware columns `created_at` and `updated_at`, each with a column comment. Constraints and indexes MUST be named `pk_`, `fk_`, `uq_`, `ck_` or `ix_` followed by the table and column names.

#### Scenario: Common columns
- **WHEN** a model inherits from `BaseModel`
- **THEN** its table has primary key `id` of UUID type and `created_at` and `updated_at` as `DateTime(timezone=True)` with nullable false

#### Scenario: Common column comments
- **WHEN** a model inherits from `BaseModel`
- **THEN** its columns `id`, `created_at` and `updated_at` have a non-empty comment

#### Scenario: Constraint names
- **WHEN** the table `orders` has a unique column `reference`
- **THEN** the primary key is named `pk_orders` and the unique constraint `uq_orders_reference`

### Requirement: Versioned model for optimistic concurrency
The system SHALL provide the abstract `VersionedModel`, a `BaseModel` that adds the non-null integer column `version`, with a column comment, set to 1 on insert and incremented by every update through the SQLAlchemy `version_id_col` mechanism. Models that do not inherit from it MUST NOT get the column or any version check.

#### Scenario: Version column
- **WHEN** a model inherits from `VersionedModel`
- **THEN** its table has the column `version` as an integer with nullable false and a non-empty comment

#### Scenario: First version
- **WHEN** a versioned model is inserted
- **THEN** its `version` is 1
