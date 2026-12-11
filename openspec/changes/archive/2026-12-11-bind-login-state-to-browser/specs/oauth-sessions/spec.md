## MODIFIED Requirements

### Requirement: Session and application persistence
The system SHALL persist applications (`ApplicationModel`), their allowed origins (`ApplicationDomainModel`) and sessions (`SessionModel`, status `PENDING`, `ACTIVE` or `INVALIDATED`). The database MUST reject an unknown status, a pending session without login data (state hash, nonce hash, encrypted code verifier or browser binding hash) and an active one without user data, and MUST NOT allow deleting an application that has sessions.

#### Scenario: Active session without user data is rejected
- **WHEN** an `ACTIVE` session is stored without a token hash, subject, access token or access token expiration
- **THEN** the repository raises `ConflictError`

#### Scenario: Pending session without login data is rejected
- **WHEN** a `PENDING` session is stored without a state hash, nonce hash, encrypted code verifier or browser binding hash, or a session is stored with an unknown status
- **THEN** the repository raises `ConflictError`

#### Scenario: Application with sessions
- **WHEN** an application that has sessions is deleted
- **THEN** the database refuses with an integrity error, whereas deleting an application without sessions also deletes its origins

#### Scenario: Application lookup
- **WHEN** `find_by_client_id` is called with a known and then an unknown identifier
- **THEN** it returns the application for the first and `None` for the second

#### Scenario: Origin lookup is exact
- **WHEN** `exists` is called with an origin registered for another application, with a different port or with an unregistered host
- **THEN** it returns false, and true only for the exact origin of that application

### Requirement: Login start without storing secrets
`SessionService.start_login` SHALL create a `PENDING` session for an application, redirect URL and client IP, expiring after `login_timeout`, returning a `LoginStart` with the random state, nonce, PKCE verifier and browser binding. The database MUST keep only the SHA-256 of the state, nonce and binding and the encrypted verifier, all excluded from the `repr` of `LoginStart`. `binding_matches` SHALL compare in constant time.

#### Scenario: Pending session created
- **WHEN** `start_login` is called
- **THEN** a `PENDING` session exists with the redirect URL and IP, none of the returned values is stored in the clear, `state_hash` is the SHA-256 of the returned state, and `code_verifier(session)` returns the returned verifier

#### Scenario: Fresh credentials
- **WHEN** `start_login` is called twice
- **THEN** the two states, nonces, bindings and code verifiers differ, and each verifier has at least 43 characters

#### Scenario: Pending lookup and expiry
- **WHEN** `find_pending` is called with an unknown state, with the state after `login_timeout` has passed, or after the session is no longer `PENDING`
- **THEN** it returns `None`, whereas within the login duration it returns the session

#### Scenario: Nonce comparison
- **WHEN** `nonce_matches` is called with the original nonce, and then with a different one
- **THEN** it returns true for the first and false for the second

#### Scenario: Binding comparison
- **WHEN** `binding_matches` is called with the original binding, with a different one, with an empty one and with `None`
- **THEN** it returns true only for the first, and the others log a warning that contains no secret

#### Scenario: Representation hides secrets
- **WHEN** a `LoginStart` is converted with `repr`
- **THEN** it contains neither the state, the nonce, the code verifier nor the binding
