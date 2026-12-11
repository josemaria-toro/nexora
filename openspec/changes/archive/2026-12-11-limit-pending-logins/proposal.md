## Why

`GET /login` is unauthenticated and every call stores a `PENDING` session with an encrypted code verifier. The client address is stored but never used, so a client with a valid public `clientId` and a registered redirect URL can fill the sessions table until the cleanup removes the rows after `login_timeout`, degrading the database and the cleanup job (issue #18).

## What Changes

- `SessionOptions` gets `max_pending_logins_per_address` (default 30, at least 1, key `oauth:session:maxPendingLoginsPerAddress`).
- `SessionsRepository.count_pending_by_address` counts the live `PENDING` sessions of an address.
- `SessionService.start_login` refuses, with a new `RateLimitError`, a login when the address already has that many logins in progress, and logs a WARNING without secrets.
- `GET {prefix}/login` answers `429` `TOO_MANY_LOGINS` with `Retry-After`, creating nothing.
- The errors component gets `RateLimitError` (code `rate_limit`).

## Impact

- Code: `nexora/errors`, `nexora/oauth` (options, repository, service, router, error codes), tests and both project documents.
- Behaviour: a client address with 30 or more unexpired pending logins is refused until some end or expire; this is the safe default and can be raised through the options.
- Not a replacement for a rate limiter in front of the router: the limit is per address within `login_timeout`, not per time.
- Closes #18.
