## 1. Implementation
- [x] 1.1 Implement `ActivityTraceFlags` in `nexora/diagnostics/activity_trace_flags.py`
- [x] 1.2 Implement `ActivityContext` (validation, `parse`, `try_parse`, `to_traceparent`)
- [x] 1.3 Implement `Activity` (identity, lifecycle, timing, `current`, context-variable isolation)

## 2. Unit tests
- [x] 2.1 Add `tests/diagnostics/test_activity_trace_flags.py`
- [x] 2.2 Add `tests/diagnostics/test_activity_context.py`
- [x] 2.3 Add `tests/diagnostics/test_activity.py` including asyncio and thread cases

## 3. Public API
- [x] 3.1 Export `Activity`, `ActivityContext` and `ActivityTraceFlags` in `nexora/diagnostics/__init__.py` with `__all__`

## 4. Documentation
- [x] 4.1 Document the component in `docs/project.en.md`
- [x] 4.2 Document the component in `docs/project.es.md`
- [x] 4.3 Add a changelog entry
