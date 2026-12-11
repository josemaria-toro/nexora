## 1. Domain and persistence

- [x] 1.1 Add `browser_binding_hash` to `SessionModel` and require it in `pending_has_login_data`
- [x] 1.2 Clear the binding hash in `SessionsRepository.activate`

## 2. Application

- [x] 2.1 Generate and store the binding in `SessionService.start_login` and return it in `LoginStart`
- [x] 2.2 Add `SessionService.binding_matches` with constant-time comparison and a warning trace

## 3. API

- [x] 3.1 Set the binding cookie in `/login`
- [x] 3.2 Require the binding in `/callback` and delete the cookie in every answer

## 4. Tests and documentation

- [x] 4.1 Add unit and router tests for the binding
- [x] 4.2 Update the changelog in `docs/project.en.md` and `docs/project.es.md`
