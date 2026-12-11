## 1. Retention
- [x] 1.1 Add `max_files` to `FlatFileLoggerOptions` with validation
- [x] 1.2 Delete the oldest rotated files after each rotation
- [x] 1.3 Tests for options and retention

## 2. Non-blocking handlers
- [x] 2.1 Add `non_blocking` to `BaseLoggerOptions`
- [x] 2.2 Queue and writer thread in `BaseLogger` (emit, flush, close)
- [x] 2.3 Tests for both writers

## 3. Documentation
- [x] 3.1 Update `docs/project.en.md` and `docs/project.es.md` (`### Added`, `### Changed`)
