## 1. Implementation
- [x] 1.1 Implement `Convert` (`to`, `to_string`, `to_integer`, `to_float`, `to_decimal`, `to_boolean`, `to_enum`, `to_list`) in `nexora/core/convert.py`
- [x] 1.2 Implement `IdentifierGenerator.uuid7` in `nexora/core/identifier_generator.py`
- [x] 1.3 Use `TypeCastError` from `nexora.errors` for every conversion failure, without exposing values in messages or logs

## 2. Unit tests
- [x] 2.1 Scalar conversion tests in `tests/core/test_convert_scalars.py`
- [x] 2.2 Enum and list conversion tests in `tests/core/test_convert_collections.py`
- [x] 2.3 Dispatcher, error and logging tests in `tests/core/test_convert_to.py`
- [x] 2.4 UUID7 version, ordering, overflow, clock regression and threading tests in `tests/core/test_identifier_generator.py`

## 3. Public API
- [x] 3.1 Export `Convert` and `IdentifierGenerator` from `nexora/core/__init__.py` with `__all__`

## 4. Documentation
- [x] 4.1 Document the component in `docs/project.en.md`
- [x] 4.2 Document the component in `docs/project.es.md`
- [x] 4.3 Add a changelog entry
