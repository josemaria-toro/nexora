## 1. Implementation

- [ ] 1.1 Add `RateLimitError` to `nexora.errors`
- [ ] 1.2 Add `max_pending_logins_per_address` to `SessionOptions` and its configuration key
- [ ] 1.3 Add `SessionsRepository.count_pending_by_address`
- [ ] 1.4 Enforce the limit in `SessionService.start_login` with a WARNING log
- [ ] 1.5 Answer `429` `TOO_MANY_LOGINS` with `Retry-After` in the login endpoint

## 2. Tests and documentation

- [ ] 2.1 Unit tests for the error, the options, the repository, the service and the router
- [ ] 2.2 Add `### Added` entries to `docs/project.en.md` and `docs/project.es.md` and update the affected sections
