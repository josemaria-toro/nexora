## ADDED Requirements

### Requirement: Session and option traces
The session repositories and `SessionService` lookups SHALL trace their flow at DEBUG with identifiers only, `SessionsRepository.lock_for_refresh` SHALL log a WARNING when it returns `None`, and each OAuth options `from_configuration` SHALL log a WARNING naming each key whose default is used. No record MAY contain tokens, cookies, hashes or values.

#### Scenario: Lock not taken
- **WHEN** `lock_for_refresh` finds no active unlocked session
- **THEN** a WARNING with the session id is logged and `None` is returned

#### Scenario: Lookup branches
- **WHEN** `authenticate` receives an unknown cookie
- **THEN** a DEBUG record says the cookie is unknown and no record contains the cookie value

#### Scenario: Default in use
- **WHEN** `SessionOptions.from_configuration` finds no `oauth:session:idleTimeoutSeconds`
- **THEN** a WARNING `Using the default: key=oauth:session:idleTimeoutSeconds` is logged
