## 1. Entra ID client
- [x] 1.1 Take the email only from the `email` claim and document it as informational
- [x] 1.2 Bound `expires_in` and handle `OverflowError`

## 2. Router
- [x] 2.1 Re-check that the application is enabled in the callback
- [x] 2.2 Log rejections at WARNING, logouts at INFO and trace the handlers at DEBUG

## 3. Sessions
- [x] 3.1 Reject an `activity_interval` above half of `idle_timeout`
- [x] 3.2 Expose `UserSession.access_token_expires_at`
- [x] 3.3 Log the activation, the closing of sessions and the middleware rejections

## 4. Tests and documentation
- [x] 4.1 Tests for each finding
- [x] 4.2 Update `docs/project.en.md` and `docs/project.es.md`
