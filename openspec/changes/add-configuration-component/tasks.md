## 1. Implementation
- [ ] 1.1 Implement `KeyNormalizer`, `Entry` and the `BaseSource` contract
- [ ] 1.2 Implement `EnvironmentVariablesSource`
- [ ] 1.3 Implement `JsonFileSource`
- [ ] 1.4 Implement `SettingModel`, `SettingsRepository` and `DatabaseSource`
- [ ] 1.5 Implement `BaseConfigurationProvider` and `ConfigurationProvider`
- [ ] 1.6 Implement `ConfigurationBuilder`

## 2. Unit tests
- [ ] 2.1 Test key normalisation, entries and the source contract
- [ ] 2.2 Test each source (environment, JSON file, database)
- [ ] 2.3 Test the provider (typed values, secrets, error messages, logging)
- [ ] 2.4 Test the builder (precedence, cipher resolution, duplicates, failures)

## 3. Public API
- [ ] 3.1 Export the public classes from `nexora/configuration/__init__.py` with `__all__`
- [ ] 3.2 Export each source from its subpackage `__init__.py` with `__all__`

## 4. Documentation
- [ ] 4.1 Document the component in docs/project.en.md
- [ ] 4.2 Document the component in docs/project.es.md
- [ ] 4.3 Add a changelog entry
