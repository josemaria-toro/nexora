## 1. Implementation
- [x] 1.1 Make the stream optional and reopen it lazily, reporting failures through `handleError`
- [x] 1.2 Restart the size count after a failed rename and skip pruning after a failed reopen

## 2. Tests
- [x] 2.1 Test a failing reopen, the lazy recovery, a failing rename and the non-blocking path

## 3. Documentation
- [x] 3.1 Add the entry to the changelog in `docs/project.en.md` and `docs/project.es.md`
