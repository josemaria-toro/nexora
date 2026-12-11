# errors Specification

## Purpose

Provide the root of all the errors raised by the framework, `BaseError`, and the common errors that the rest of the components share, so that callers can catch and report them uniformly.

## Requirements

### Requirement: Base error with code and message
The system SHALL provide `BaseError`, an ordinary `Exception` subclass built from a `code` and a `message`, exposing them as `code` and `message`, with `str(error)` returning the message.

#### Scenario: Attributes and text
- **WHEN** `BaseError("resource_not_found", "The resource does not exist")` is created
- **THEN** `error.code` is `"resource_not_found"`, `error.message` is `"The resource does not exist"` and `str(error)` equals the message

### Requirement: Read-only code and message
The system MUST NOT allow `code` or `message` of an error to be reassigned; assignment SHALL raise `AttributeError` and leave the values unchanged.

#### Scenario: Assigning an attribute
- **WHEN** code or message is assigned on a `BaseError`
- **THEN** `AttributeError` is raised
- **AND** the original value is kept

### Requirement: Single root for catching
Every framework error SHALL derive from `BaseError`, so that catching `BaseError` catches any of them while preserving the concrete type and code.

#### Scenario: Catching a derived error
- **WHEN** a subclass of `BaseError` is raised inside `pytest.raises(BaseError)`
- **THEN** it is caught, and the caught value is an instance of the concrete class with its own code and message

### Requirement: Copy and pickle fidelity
The system SHALL allow errors to be copied (`copy.copy`, `copy.deepcopy`) and pickled/unpickled preserving type, code and message, including subclasses whose constructor takes only a message.

#### Scenario: Round trip of a message-only subclass
- **WHEN** an error whose constructor takes only `message` is copied or pickled and restored
- **THEN** the clone has the same exact type, code and message

#### Scenario: Round trip of the base error
- **WHEN** a `BaseError` or a direct subclass is copied or pickled
- **THEN** the clone keeps type, code and message

### Requirement: Common errors with fixed codes
The system SHALL provide `NotFoundError`, `ConflictError`, `TypeCastError` and `ConfigurationError`, each constructed with only a message and having the fixed codes `not_found`, `conflict`, `type_cast` and `configuration` respectively.

#### Scenario: Fixed code
- **WHEN** `NotFoundError("Some message")` is created
- **THEN** `code` is `"not_found"`, and `message` and `str()` are `"Some message"`

#### Scenario: Caught and copied as BaseError
- **WHEN** any of these errors is raised, caught as `BaseError`, copied or pickled
- **THEN** the type is exactly the concrete class and the code is preserved

### Requirement: Argument error
The system SHALL provide `ArgumentError`, built from a message, with code `argument`, for invalid argument values.

#### Scenario: Argument error
- **WHEN** `ArgumentError("bad argument")` is created
- **THEN** `code` is `"argument"`, `message` is `"bad argument"` and it is a `BaseError`

### Requirement: Cryptography error
The system SHALL provide `CryptographyError`, built from a message, with code `cryptography`, for failed cryptographic operations.

#### Scenario: Cryptography error
- **WHEN** `CryptographyError("failure")` is created
- **THEN** `code` is `"cryptography"`, `message` and `str()` are `"failure"` and it is a `BaseError`

#### Scenario: Caught and copied as BaseError
- **WHEN** a `CryptographyError` is raised and caught as `BaseError`, or is copied, deep-copied or pickled
- **THEN** the type is exactly `CryptographyError` and code and message are preserved

### Requirement: Identity errors
The system SHALL provide `AuthenticationError` (code `authentication`) for rejected credentials and `IdentityProviderError` (code `identity_provider`) for an unreachable or failing identity provider, each built from a message.

#### Scenario: Identity error codes
- **WHEN** each error is created with a message
- **THEN** its code is the fixed one, its message is the given one and it is a `BaseError`

#### Scenario: Caught as BaseError
- **WHEN** either error is raised inside `pytest.raises(BaseError)`
- **THEN** the caught value has exactly the concrete type

### Requirement: Trace context error
The system SHALL provide `TraceContextError`, built from a message, with code `trace_context`, for invalid trace contexts or headers.

#### Scenario: Trace context error
- **WHEN** `TraceContextError("invalid header")` is created
- **THEN** `code` is `"trace_context"`, `message` and `str()` are `"invalid header"`

#### Scenario: Caught and copied as BaseError
- **WHEN** a `TraceContextError` is raised and caught as `BaseError`, or is copied, deep-copied or pickled
- **THEN** the type is exactly `TraceContextError` and code and message are preserved

### Requirement: Public exports
The `nexora.errors` package SHALL export `BaseError` and the nine specific errors through `__all__`.

#### Scenario: Import from the package
- **WHEN** any error name is imported from `nexora.errors`
- **THEN** the import succeeds and the name is listed in `__all__`

### Requirement: Rate limit error
The system SHALL provide `RateLimitError`, built from a message, with code `rate_limit`, for a client that exceeds the limit of something it may create.

#### Scenario: Rate limit error
- **WHEN** a `RateLimitError` is built with a message
- **THEN** its code is `rate_limit`, its message is the given one and it is a `BaseError`
