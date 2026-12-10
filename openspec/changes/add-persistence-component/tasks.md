## 1. Implementation
- [ ] 1.1 Implement `BaseModel` with common columns and naming convention
- [ ] 1.2 Implement `Page` with `total_pages` and `has_next`
- [ ] 1.3 Implement `DatabaseOptions` validation
- [ ] 1.4 Implement `Database` (engine, sessions, dispose, context manager)
- [ ] 1.5 Implement `UnitOfWork`
- [ ] 1.6 Implement `BaseRepository` (insert, select, select_many, update, delete)

## 2. Tests
- [ ] 2.1 Unit tests in `tests/persistence/` for each class on SQLite, with PostgreSQL marked `integration`
- [ ] 2.2 Test helpers in `tests/database.py` (`open_engine`, `open_database`)
- [ ] 2.3 Tests that secrets and row values never reach errors, reprs or logs

## 3. Public API
- [ ] 3.1 Export `BaseModel`, `BaseRepository`, `Database`, `DatabaseOptions`, `Page`, `UnitOfWork` in `nexora/persistence/__init__.py` with `__all__`

## 4. Documentation
- [ ] 4.1 Document the component in `docs/project.en.md`
- [ ] 4.2 Document the component in `docs/project.es.md`
- [ ] 4.3 Add a changelog entry
