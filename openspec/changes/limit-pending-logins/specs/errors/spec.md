## ADDED Requirements

### Requirement: Rate limit error
The system SHALL provide `RateLimitError`, built from a message, with code `rate_limit`, for a client that exceeds the limit of something it may create.

#### Scenario: Rate limit error
- **WHEN** a `RateLimitError` is built with a message
- **THEN** its code is `rate_limit`, its message is the given one and it is a `BaseError`
