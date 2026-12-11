## ADDED Requirements

### Requirement: Builder and key normalizer traces
`ConfigurationBuilder.add_database`, `add_environment_variables` and `add_json_file` SHALL log a DEBUG record per source added, and `KeyNormalizer.normalize_segments` SHALL log a DEBUG record on entry and a WARNING when it rejects a key. No record MAY contain key text, prefixes, file names or values.

#### Scenario: Rejected key
- **WHEN** `KeyNormalizer.normalize("Session:bad key")` fails with DEBUG logging enabled
- **THEN** one DEBUG and one WARNING record are logged and neither contains `bad key`
