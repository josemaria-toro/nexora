## 1. Implementation
- [ ] 1.1 Implement `Convert` (`to`, `to_string`, `to_integer`, `to_float`, `to_decimal`, `to_boolean`, `to_enum`, `to_list`) in `nexora/core/convert.py`
- [ ] 1.2 Implement `IdentifierGenerator.uuid7` in `nexora/core/identifier_generator.py`
- [ ] 1.3 Use `TypeCastError` from `nexora.errors` for every conversion failure, without exposing values in messages or logs

## 2. Unit tests
- [ ] 2.1 Scalar conversion tests in `tests/core/test_convert_scalars.py`
- [ ] 2.2 Enum and list conversion tests in `tests/core/test_convert_collections.py`
- [ ] 2.3 Dispatcher, error and logging tests in `tests/core/test_convert_to.py`
- [ ] 2.4 UUID7 version, ordering, overflow, clock regression and threading tests in `tests/core/test_identifier_generator.py`

## 3. Public API
- [ ] 3.1 Export `Convert` and `IdentifierGenerator` from `nexora/core/__init__.py` with `__all__`

## 4. Documentation
- [ ] 4.1 Document the component in `docs/project.en.md`
- [ ] 4.2 Document the component in `docs/project.es.md`
- [ ] 4.3 Add a changelog entry
