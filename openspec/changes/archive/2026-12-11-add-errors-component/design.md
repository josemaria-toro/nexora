## Context
All framework components raise errors defined in `nexora.errors`. Errors must be machine-identifiable (code), human-readable (message), safe to log (no secrets) and safe to move across process boundaries (copy, pickle).

## Goals / Non-Goals
- Goals: one root type; stable codes; read-only attributes; copy/pickle fidelity; one-argument specific errors.
- Non-Goals: error translation, localisation of messages, HTTP mapping, chaining or extra context fields.

## Decisions
- `BaseError(Exception)` takes `(code, message)`, calls `Exception.__init__(code, message)` and stores private `_code` and `_message`, exposed through read-only properties. `__str__` returns only the message.
- `__reduce__` returns `(_rebuild_error, (type(self), self.args), self.__dict__)`. `_rebuild_error` uses `__new__` and `Exception.__init__`, bypassing constructors, so subclasses whose constructor signature differs (message only) can be copied and unpickled.
- Each concrete error is a thin subclass taking only `message` and passing a fixed lowercase code (for example `not_found`, `type_cast`, `identity_provider`).
- Docstrings state the convention that messages never contain secrets, credentials, keys or client-controlled header text; this is a convention, not enforced.
- Codes are lowercase with words separated by `_`.
- Deltas: 10 (within the limit of 10).

## Risks / Trade-offs
- Bypassing constructors on rebuild means subclass `__init__` validation is not re-run; acceptable because state is restored from `__dict__`.
- The no-secrets rule relies on callers.
- Subclass code must not rely on extra constructor arguments being preserved except via `__dict__`.

## Open Questions
None.
