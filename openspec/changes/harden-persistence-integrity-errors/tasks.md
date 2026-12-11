## 1. Implementation
- [ ] 1.1 Map integrity errors on `delete` inside a savepoint to `ConflictError`
- [ ] 1.2 Raise `ConflictError` only for unique violations on `insert` and `update`; otherwise `ArgumentError`
- [ ] 1.3 Bound the page number with `MAX_PAGE` in `select_many`

## 2. Tests
- [ ] 2.1 Unit tests for delete of a referenced row, non-unique violations and the page bound

## 3. Documentation
- [ ] 3.1 Add the `### Fixed` entry to `docs/project.en.md` and `docs/project.es.md`
