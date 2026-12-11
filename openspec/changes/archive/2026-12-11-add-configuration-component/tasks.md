## 1. Implementation
- [x] 1.1 Implement `KeyNormalizer`, `Entry` and the `BaseSource` contract
- [x] 1.2 Implement `EnvironmentVariablesSource`
- [x] 1.3 Implement `JsonFileSource`
- [x] 1.4 Implement `SettingModel`, `SettingsRepository` and `DatabaseSource`
- [x] 1.5 Implement `BaseConfigurationProvider` and `ConfigurationProvider`
- [x] 1.6 Implement `ConfigurationBuilder`

## 2. Unit tests
- [x] 2.1 Test key normalisation, entries and the source contract
- [x] 2.2 Test each source (environment, JSON file, database)
- [x] 2.3 Test the provider (typed values, secrets, error messages, logging)
- [x] 2.4 Test the builder (precedence, cipher resolution, duplicates, failures)

## 3. Public API
- [x] 3.1 Export the public classes from `nexora/configuration/__init__.py` with `__all__`
- [x] 3.2 Export each source from its subpackage `__init__.py` with `__all__`

## 4. Documentation
- [x] 4.1 Document the component in docs/project.en.md
- [x] 4.2 Document the component in docs/project.es.md
- [x] 4.3 Add a changelog entry
