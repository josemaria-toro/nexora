## MODIFIED Requirements

### Requirement: Insert models
`BaseRepository.insert(model)` SHALL generate a UUID v7 when the model has no `id`, keep a given `id`, set `created_at` and `updated_at` to the same clock time, flush, and return the model. It MUST raise `ConflictError` when the identifier exists (also in the session) or a unique value is repeated, and `ArgumentError` for any other integrity violation, without values in the message; the session MUST remain usable.

#### Scenario: Generated identifier and dates
- **WHEN** a model without `id` is inserted with a fixed clock
- **THEN** it has a UUID v7 `id` and `created_at` equals `updated_at` equals the clock time

#### Scenario: Given identifier
- **WHEN** a model with an `id` is inserted
- **THEN** that `id` is kept

#### Scenario: Conflict
- **WHEN** a model with an existing `id` or a repeated unique value is inserted
- **THEN** `ConflictError` is raised, its message does not contain the values, and later operations on the session work

#### Scenario: Other integrity violation
- **WHEN** a model that violates a foreign key or a not null constraint is inserted
- **THEN** `ArgumentError` is raised instead of `ConflictError`, its message does not contain the values, and later operations on the session work

#### Scenario: Caller owns the transaction
- **WHEN** the caller rolls back after an insert
- **THEN** `select` of that id raises `NotFoundError`

### Requirement: Select and delete by identifier
`BaseRepository.select(identifier)` SHALL return the model with that identifier, and `delete(target)` SHALL remove the row identified by a UUID or by a model and flush. Both MUST raise `NotFoundError` when the row does not exist, and `delete` MUST raise `ConflictError` without values when the row is still referenced, keeping the session usable. Debug logs MUST name the model and the id but never row values.

#### Scenario: Select missing
- **WHEN** `select` is called with an unknown UUID
- **THEN** `NotFoundError` is raised

#### Scenario: Delete by id or model
- **WHEN** `delete` is called with a UUID or with a model of an existing row
- **THEN** the row is removed and a later `select` raises `NotFoundError`

#### Scenario: Delete missing
- **WHEN** `delete` is called for a missing row
- **THEN** `NotFoundError` is raised

#### Scenario: Delete a referenced row
- **WHEN** `delete` is called for a row that a foreign key still references
- **THEN** `ConflictError` is raised, its message does not contain the values, and later operations on the session work

### Requirement: Paged selection
`BaseRepository.select_many(criteria, page, page_size, order_by=())` SHALL return a `Page` of the models that meet all criteria combined with AND, with the total count, ordered by `order_by` and then by `id` ascending. The page MUST be an integer from 1 to `MAX_PAGE` (10000 by default, not a bool) and the page size one of `PAGE_SIZES` (10, 25, 50, 100); otherwise `ArgumentError` is raised.

#### Scenario: Pagination and filter
- **WHEN** 12 rows exist and page 2 of size 10 is requested without criteria
- **THEN** 2 items ordered by `id` are returned with total 12

#### Scenario: Criteria and ordering
- **WHEN** criteria and `order_by` expressions are given
- **THEN** only matching rows are returned in the requested order, with ties broken by `id`

#### Scenario: No results
- **WHEN** nothing matches or the page is beyond the last one but not above `MAX_PAGE`
- **THEN** the page has no items

#### Scenario: Invalid arguments
- **WHEN** the page is 0, negative, a bool, not an int or above `MAX_PAGE`, or the size is not in `PAGE_SIZES`
- **THEN** `ArgumentError` is raised

### Requirement: Partial update
`BaseRepository.update(model)` SHALL load the row by `model.id`, copy the model's non-null column values except `id`, `created_at` and `updated_at`, set `updated_at` to the clock time, flush and return the stored row. It MUST raise `NotFoundError` if the row does not exist or the id is missing, `ConflictError` when a unique value is repeated, and `ArgumentError` for any other integrity violation.

#### Scenario: Only non-null values
- **WHEN** a model with a new `status` and `status` null in another field is passed
- **THEN** the new value is stored, null fields keep their stored value, and `updated_at` changes while `created_at` and `id` do not

#### Scenario: Stored instance
- **WHEN** the model passed is the instance already in the session
- **THEN** only `updated_at` is refreshed and it is returned

#### Scenario: Missing row
- **WHEN** the id is unknown or null
- **THEN** `NotFoundError` is raised

#### Scenario: Repeated unique value
- **WHEN** the update repeats a unique value of another row
- **THEN** `ConflictError` is raised

#### Scenario: Other integrity violation
- **WHEN** the update violates a foreign key or a check constraint
- **THEN** `ArgumentError` is raised instead of `ConflictError` and the session remains usable
