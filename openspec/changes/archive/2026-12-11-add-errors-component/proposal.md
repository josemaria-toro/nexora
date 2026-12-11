## Why
Every component of the framework needs a common, predictable way to signal failures. A single root error with a stable machine-readable code and a technical message lets callers catch any framework failure through one type and branch on the code, without parsing text.

## What Changes
- Add `BaseError`, the root of all framework errors, exposing read-only `code` and `message`.
- Make errors copyable and picklable while preserving their concrete type, code and message, even for subclasses with their own constructor.
- Add a nine-class error family with fixed codes: `ArgumentError`, `AuthenticationError`, `ConfigurationError`, `ConflictError`, `CryptographyError`, `IdentityProviderError`, `NotFoundError`, `TraceContextError`, `TypeCastError`.
- Export all public errors from `nexora.errors` through `__all__`.

## Impact
- Capabilities: `errors`
- Affected code: `nexora/errors/`, `tests/errors/`
