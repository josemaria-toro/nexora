# nexora

> Spanish version: [project.es.md](project.es.md)

| Field | Content |
|---|---|
| Project | nexora |
| Owner | José María Toro |
| Repository | https://github.com/josemaria-toro/nexora |
| Status | Released |
| Latest version | 1.0.0 |
| Last updated | 2026-12-11 |

## 1. Context and goals

### Context
`nexora` is a core piece of the agentic development platform **agentix**. It is a Python development framework that offers a set of components to standardize and speed up the development of new Python-based products.

### Goals
- Provide reusable, well-tested components (configuration, persistence, security, logging, caching…) so that products do not reimplement them.
- Enforce one way of working: hexagonal architecture, asynchronous I/O and the project guides in `.harness/guides/`.

### Scope
Included: the components listed in section 3. Not included: product-specific business logic, user interfaces and deployment of the products built with the framework.

### Users and actors
Developers of agentix products that depend on `nexora`, and the coding agents that work on them.

### Glossary
| Term | Meaning |
|---|---|
| Component | A subpackage of `nexora/` with its own public API (for example, `nexora.cache`) |
| agentix | The agentic development platform that `nexora` belongs to |
| Specification | An OpenSpec change that describes the behaviour of a component |

### Constraints and assumptions
Python 3.12 or later; all I/O is asynchronous; PostgreSQL is the target database (SQLite is used in unit tests); identity is delegated to an external provider (Microsoft Entra ID).

## 2. Architecture diagram

`nexora` is a library: it runs inside the products that import it.

```mermaid
flowchart LR
    dev([Product developer]) --> product[Product built on nexora]
    product --> nexora[nexora framework]
    nexora -->|SQL / asyncpg| db[(PostgreSQL)]
    nexora -.->|HTTPS / OIDC| idp[Microsoft Entra ID]
```

## 3. Component diagram

Arrows point to the component that is used.

```mermaid
flowchart TB
    oauth --> configuration
    oauth --> persistence
    oauth --> cache
    oauth --> cryptography
    configuration --> persistence
    configuration --> cryptography
    configuration --> core
    persistence --> core
    logging --> diagnostics
    cache --> errors
    core --> errors
    cryptography --> errors
    diagnostics --> errors
    persistence --> errors
```

| Component | Responsibility |
|---|---|
| `errors` | Common error types of the framework |
| `core` | Value conversion and identifier generation |
| `diagnostics` | Activities and trace context propagation |
| `logging` | Console and flat-file loggers |
| `cryptography` | AES-256-GCM encryption |
| `cache` | In-memory cache |
| `configuration` | Configuration provider (environment, JSON files, database) and secrets |
| `persistence` | Database access, repositories, pagination and unit of work |
| `oauth` | Server-side sessions and login through the identity provider |

## 4. Class diagram

The behaviour of each component is described in its OpenSpec specification (`openspec/specs/`). The diagram shows the public classes grouped by component.

```mermaid
classDiagram
    class BaseError
    BaseError <|-- ArgumentError
    BaseError <|-- AuthenticationError
    BaseError <|-- ConfigurationError
    BaseError <|-- ConflictError
    BaseError <|-- CryptographyError
    BaseError <|-- IdentityProviderError
    BaseError <|-- NotFoundError
    BaseError <|-- RateLimitError
    BaseError <|-- TraceContextError
    BaseError <|-- TypeCastError

    class BaseCipher {
        <<abstract>>
        +encrypt(secret, context) str
        +decrypt(token, context) str
    }
    BaseCipher <|-- Aes256GcmCipher

    class BaseCache {
        <<abstract>>
        +add(key, value, ttl) None
        +set(key, value, ttl) None
        +get(key, expected_type) T
        +remove(key) None
    }
    BaseCache <|-- InMemoryCache

    class BaseSource {
        <<abstract>>
        +load() list~Entry~
    }
    BaseSource <|-- EnvironmentVariablesSource
    BaseSource <|-- JsonFileSource
    BaseSource <|-- DatabaseSource
    class ConfigurationBuilder {
        +add_environment_variables(prefix) Self
        +add_json_file(file_name) Self
        +add_database(session) Self
        +build() BaseConfigurationProvider
    }
    class BaseConfigurationProvider {
        <<abstract>>
        +get_value(key, type) T
        +get_secret(key, type) T
    }
    BaseConfigurationProvider <|-- ConfigurationProvider
    ConfigurationBuilder --> BaseSource : loads
    ConfigurationBuilder --> ConfigurationProvider : builds
    ConfigurationProvider --> BaseCipher : decrypts secrets

    class Database {
        +session() AsyncSession
        +dispose() None
    }
    class UnitOfWork {
        +session AsyncSession
    }
    class BaseRepository~M~ {
        +insert(model) M
        +select(identifier) M
        +select_many(page) Page
        +update(model) M
        +delete(target) None
    }
    UnitOfWork --> Database : uses
    BaseRepository --> BaseModel : persists

    class BaseLogger
    BaseLogger <|-- ConsoleLogger
    BaseLogger <|-- FlatFileLogger
    class Activity
    class ActivityContext
    Activity --> ActivityContext : has

    class SessionService
    class OAuthSessionMiddleware
    class OAuthEntraIDRouter
    class EntraIdClient
    BaseIdentityProviderClient <|-- EntraIdClient
    OAuthEntraIDRouter --> EntraIdClient : uses
    OAuthEntraIDRouter --> SessionService : uses
    OAuthSessionMiddleware --> SessionService : uses
```

## 5. Usage examples

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e ".[dev]"
```

Read configuration from environment variables and use the in-memory cache (tested example):

```python
import asyncio
from datetime import timedelta

from nexora.cache import InMemoryCache, InMemoryCacheOptions
from nexora.configuration import ConfigurationBuilder


async def main() -> None:
    environ = {"ORDERS_HTTP__PORT": "8080", "ORDERS_SESSION__IDLE_TIME": "30"}
    provider = await (
        ConfigurationBuilder(environ).add_environment_variables("ORDERS_").build()
    )
    print(provider.get_value("http:port", int))  # 8080
    print(provider.get_value("session:idleTime", int))  # 30

    options = InMemoryCacheOptions(
        max_items=100,
        default_ttl=timedelta(minutes=5),
        cleanup_interval=timedelta(seconds=30),
    )
    async with InMemoryCache(options) as cache:
        await cache.add("answer", 42)
        print(await cache.get("answer", int))  # 42


asyncio.run(main())
```

## 6. Configuration

The framework reads no configuration of its own besides the master key; each product builds its settings with `nexora.configuration`. The keys used by the components are documented in their specifications.

| Key | Description | Type | Default | Required | Source |
|---|---|---|---|---|---|
| `CONFIG_SECRET_KEY` | Master key (AES-256-GCM) that decrypts the secrets of the sources; bootstrap secret injected by the environment or a secrets manager (value never documented) | string | — | Only if secrets are read | Environment |

## 7. Use cases

### UC-01 Build the configuration of a product

| Field | Content |
|---|---|
| Actors | Product developer |
| Preconditions | The product defines its environment variables prefix and sources |
| Main flow | 1. Create a `ConfigurationBuilder`. 2. Add the sources. 3. Build the provider. 4. Read values with `get_value` or `get_secret`. |
| Alternative flows and errors | A missing key raises a not-found error; an invalid value raises a type-cast error; building with encrypted entries and no cipher, or reading a secret that is not encrypted or cannot be decrypted, raises a configuration error |
| Postconditions | A typed, immutable settings object is available |

```mermaid
sequenceDiagram
    actor Dev as Product developer
    participant B as ConfigurationBuilder
    participant P as ConfigurationProvider
    Dev->>B: add sources
    Dev->>B: build()
    B-->>Dev: provider
    Dev->>P: get_value(key)
    P-->>Dev: typed value
```

## 8. Integration with other systems

| System | Direction | Protocol / format | Authentication | Contract | Contact | Failure behaviour |
|---|---|---|---|---|---|---|
| PostgreSQL | Outbound | SQL over asyncpg | Database credentials (secret) | SQLAlchemy models | Product owner | Errors surface to the caller |
| Microsoft Entra ID | Outbound | HTTPS / OIDC | Confidential client | OpenID Connect | Product owner | Login fails with an identity provider error |

## 9. Available environments

`nexora` is a library and is not deployed on its own.

| Environment | Purpose | Branch / version | URL | Access | Owner |
|---|---|---|---|---|---|
| Development | Integration of changes | `develop` | — | Development team | José María Toro |
| Production | Published releases | `main` (latest tag `v<x.y.z>`) | — | Consumers of the library | José María Toro |

## 10. Artifact generation

### Requirements
Python 3.12 or later, Docker (tests run in containers).

### Build steps
```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e ".[dev]"
.venv/bin/python -m pip wheel . --no-deps -w dist
docker compose -f docker-compose.test.yml run --rm tests pytest
docker compose -f docker-compose.test.yml run --rm tests pytest -m integration --no-cov
docker compose -f docker-compose.test.yml down -v
```

The test image is reproducible and unprivileged: `Dockerfile.test` pins the Python base image (and the PostgreSQL image in `docker-compose.test.yml`) by digest, pins pip, installs the dependencies with the exact versions of `constraints.txt` (`-c constraints.txt`) and runs as the non-root user `nexora`. Refresh the versions monthly, and whenever the ranges in `pyproject.toml` change, as follows, then review the diff and run `pip-audit`:

```bash
docker run --rm -v "$PWD":/src:ro python:3.12-slim sh -c 'cp -r /src /w && cd /w && python -m venv /v && /v/bin/python -m pip install -q "pip==26.3.1" && /v/bin/python -m pip install -q -e ".[dev]" && /v/bin/python -m pip freeze --exclude-editable' > constraints.txt
docker compose -f docker-compose.test.yml build --no-cache tests
docker compose -f docker-compose.test.yml run --rm tests pip-audit
```

To update a base image, replace its digest (`docker buildx imagetools inspect <image>:<tag>`).

### Generated artifacts
A Python wheel named `nexora-<version>`. Production versions match the `v<major>.<minor>.<revision>` tag of `main`.

### CI pipeline
`.github/workflows/ci.yml` runs on every push to `main` and `develop` and on every pull request targeting them, with read-only permissions and actions pinned to commit SHAs.

```mermaid
flowchart LR
    trigger([push or pull request]) --> verify
    trigger --> secrets
    subgraph verify [Job verify, Docker test environment]
        direction LR
        b[black] --> r[ruff] --> m[mypy] --> l[lint-imports] --> a[pip-audit] --> u[pytest] --> i[pytest integration]
    end
    secrets[Job secrets: gitleaks over the full history]
```

Making the workflow a required status check on `main` and `develop` is a repository setting. `.pre-commit-config.yaml` adds the gitleaks hook (`pre-commit install`).

## 11. Deployment

The library is published as a wheel; there is no runtime deployment. Rolling back means pinning the previous version in the consuming product.

## 12. Changelog

## [Unreleased]

## [1.0.0] - 2026-12-11

### Added
- Initial project structure: guides, OpenSpec configuration, issue forms and packaging.
- `nexora.errors` component: the `BaseError` root and the common, argument, cryptography, identity provider and trace context errors.
- `nexora.core` component: value conversion (`Convert`) and time-ordered UUID version 7 generation (`IdentifierGenerator`).
- `nexora.diagnostics` component: W3C Trace Context activities (`Activity`, `ActivityContext`, `ActivityTraceFlags`) with a current activity per execution context.
- `nexora.cryptography` component: the `BaseCipher` contract and the AES-256-GCM cipher (`Aes256GcmCipher`).
- `nexora.cache` component: the `BaseCache` contract and an in-memory cache (`InMemoryCache`) with expiry and background cleanup.
- `nexora.cache`: `BaseCache.set` (and `InMemoryCache.set`) stores a value under a key replacing the existing element, with the capacity check applied only to new keys. Third-party `BaseCache` implementations must now implement `set`.
- `nexora.persistence` component: database access over SQLAlchemy (`Database`, `UnitOfWork`), `BaseModel`, `BaseRepository` and pagination (`Page`).
- `nexora.logging` component: console and flat-file loggers (`ConsoleLogger`, `FlatFileLogger`) with size-based rotation and trace context.
- `nexora.configuration` component: configuration provider built from environment variables, JSON files and the database, with encrypted secrets and typed reads.
- `nexora.oauth` sessions: server-side sessions with an opaque cookie (`SessionService`, `SessionCleanup`, `OAuthSessionMiddleware`), applications and their repositories.
- `nexora.oauth` login limit: `SessionOptions.max_pending_logins_per_address` (default 30, key `oauth:session:maxPendingLoginsPerAddress`) caps the unexpired pending logins of a client address; `GET /login` answers `429` `TOO_MANY_LOGINS` with `Retry-After`, and `SessionService.start_login` raises the new `RateLimitError` (code `rate_limit`) and logs a WARNING without secrets. The check is not atomic with the insert, so concurrent requests can exceed the limit by a few, and it does not replace a rate limiter in front of the router.
- `nexora.oauth` Entra ID login: identity provider client (`EntraIdClient`) and the login, callback and logout router (`OAuthEntraIDRouter`).
- `nexora.persistence`: optional optimistic concurrency with `VersionedModel` (a `version` column; `BaseRepository.update` raises `ConflictError` when the given `version` is stale or the row changed meanwhile), and the optional `DatabaseOptions` fields `pool_size`, `max_overflow`, `pool_timeout`, `pool_recycle` and `connect_timeout`, validated and passed to the engine.
- `nexora.cryptography`: the versioned token format of `Aes256GcmCipher`: `encrypt(secret, context)` binds the token to a context (base64 of the version byte `0x01`, the nonce and the ciphertext, with the context as AES-GCM associated data) and `decrypt(token, context)` only opens it with that same context. Without a context the format is unchanged.
- `nexora.logging`: `FlatFileLoggerOptions.max_files` (default `None`, keep every file) limits the rotated files kept: after each rotation the ones with the lowest numbers beyond the limit are deleted, never the active file or files with other names; and `BaseLoggerOptions.non_blocking` (default `False`) makes `ConsoleLogger` and `FlatFileLogger` build the line on the calling thread and write it from one background thread through a bounded queue (10 000 records; a full queue drops the record through `handleError`), drained by `flush` and `close`.
- CI pipeline (`.github/workflows/ci.yml`) that runs black, ruff, mypy, import-linter, pip-audit, the unit tests with coverage and the integration tests in the Docker test environment, and a gitleaks scan of the full history; plus a pre-commit configuration with the gitleaks hook.
- Packaging: the `py.typed` marker is shipped so consumers get the type information, the package metadata (authors, keywords, classifiers, URLs) is complete, the setuptools requirement is bounded and `nexora.__version__` exposes the installed version.
- `nexora.persistence`, `nexora.configuration` and `nexora.oauth`: every table and every column of the models has a database comment (the base columns `id`, `created_at`, `updated_at` and `version`, the `settings` columns as in the database guide, the foreign keys), and the personal-data columns of `sessions` (`ip_address`, `subject`, `user_name`, `user_email`) are marked as personal data.

### Changed
- Docker test image: the dependencies are installed with the exact versions of the new `constraints.txt`, the Python and PostgreSQL base images are pinned by digest, pip is pinned and the tests run as the unprivileged user `nexora`.
- `nexora.cache`: `InMemoryCache` keeps a lower bound of the earliest expiry and skips the scan for expired elements while none can have expired, so adding to a full cache of live elements no longer scans every element on each call.
- `nexora.oauth` Entra ID login: the signing keys are cached with a single `BaseCache.set`, so a failed cache write no longer drops the previously cached keys.
- `nexora.cryptography`: `BaseCipher.encrypt` and `decrypt` take an optional `context`; third-party implementations must accept it. Tokens already produced (format without version, also used by `oauth-http-proxy`) still decrypt, ignoring the context.
- `nexora.configuration`: `get_secret` decrypts with the normalised key as context, so a secret encrypted for one key and copied to another key is rejected with `ConfigurationError`. Secrets in the old format keep working but stay unbound until they are encrypted again with their key as context.
- `nexora.logging`: `BaseLogger` gains `flush` (waits for the queue when `non_blocking`) and `close` (drains it); with the defaults the behaviour is unchanged, but `non_blocking` writers can lose queued records on a hard crash.
- Log traces: the session repositories and service, the OAuth options (`from_configuration`), `UserSession.of`, `ConfigurationBuilder.add_*`, `KeyNormalizer.normalize_segments`, `Convert.to_*` and `ActivityContext.parse` now trace their flow at DEBUG with identifiers only; a refresh lock that is not taken and an option default in use are logged as WARNING. Tokens, cookies, hashes and values are never logged.
- Class members: `BaseCache`, `InMemoryCache`, `ConfigurationProvider`, `BaseLogger`, `FlatFileLogger`, `BaseRepository`, `SessionService`, `OAuthSessionMiddleware` and `OAuthEntraIDRouter` follow the order required by the Python guide (public methods first, then non-public, alphabetical). The order, the `__init__.py` docstring and the sorted `__all__` are now enforced by architecture tests. No behaviour change.

### Fixed
- `nexora.core`: `Convert` raises only `TypeCastError`, also for integers above the float range, integers of thousands of digits and deeply nested JSON lists; `to_float` and `to_decimal` reject `nan`, infinity and `sNaN`, and `to_integer` accepts only text made of an optional sign and ASCII digits.
- `nexora.oauth` Entra ID login: the signing-key cache is only an optimization; a cache write that fails with `ConflictError` or `OverflowError` is logged and the fetched keys are used, and a cached element of another type is treated as a miss, so no cache failure fails a login.
- `nexora.persistence`: `BaseRepository.delete` maps integrity errors to `ConflictError` and keeps the session usable; `insert` and `update` raise `ConflictError` only for unique violations (other integrity violations raise `ArgumentError`); `select_many` rejects pages above `MAX_PAGE` (10000).
- `nexora.oauth` login: the pending login is bound to the browser that started it through a short-lived `HttpOnly` cookie scoped to the callback path; the callback rejects, with `INVALID_STATE`, a request that does not carry the matching value.
- `nexora.logging`: control characters, U+2028, U+2029 and lone surrogates are escaped in the message and the logger name, and the traceback and stack of a record are escaped and indented, so a record always stays one logical entry.
- `nexora.logging`: `FlatFileLogger` creates the directory with mode `0o700` and the file with mode `0o600`, never follows a symbolic link at the file path, and writes characters that cannot be encoded as backslash escapes instead of dropping the record (`ConsoleLogger` does the same for narrow stream encodings); a failure listing the directory closes the stream and raises `ConfigurationError` at start-up, and is reported through `handleError` during rotation keeping the current file in use.
- `nexora.configuration`: `ConfigurationBuilder.build` fails with `ConfigurationError` (naming the keys, never the values) when encrypted entries exist and there is no cipher; a secret JSON file rejects values that are not text; `get_secret` raises `NotFoundError` only for an absent key and `ConfigurationError` for a non-secret key, a missing cipher or a decryption failure.
- `nexora.oauth` sessions and Entra ID login: the callback rejects (`INVALID_CLIENT`) a login whose application was disabled meanwhile; the email is only the `email` claim and is informational (never `preferred_username`); a token lifetime out of range (above 24 hours, huge or infinite) is an `IdentityProviderError`; `SessionOptions` rejects an `activity_interval` above half the `idle_timeout`; `UserSession.access_token_expires_at` lets the application detect an expired access token; rejected logins, rejected sessions, logins and logouts are logged at WARNING and INFO without secrets.
- `nexora.configuration`: JSON files accept a leading UTF-8 byte order mark and reject duplicate object names and `NaN`/`Infinity`; `KeyNormalizer` rejects segments with characters other than ASCII letters, digits and `_` instead of silently dropping them; an environment prefix matches only on a name boundary (`APP` loads `APP_X` but not `APPDATA`).
- `nexora.configuration`: `DatabaseSource` reads the settings table with a single statement (`SettingsRepository.select_all`) instead of page by page, so an insert or delete made while the configuration is built can no longer skip a setting or return it twice.
- `nexora.diagnostics`: `ActivityContext.parse` discards (sets to `None`) a `tracestate` that does not follow the W3C Trace Context grammar (printable ASCII `key=value` members, valid keys and values, at most 32 members) instead of carrying it, so control characters, CR/LF or non-ASCII text cannot be propagated to outgoing headers or logs.
- `nexora.oauth` sessions: `SessionOptions` raises `ConfigurationError` when the cookie name has the `__Host-` or `__Secure-` prefix and `cookie_secure` is false (browsers discard such a cookie, which caused a silent login loop); for local HTTP development use a name without the prefix and `oauth:session:cookieSecure=false`.
- `nexora.logging`: `FlatFileLogger` keeps working after a failed reopen during rotation: the error goes to `handleError`, the file is reopened on the next record until it succeeds (also with `non_blocking`), and after a failed rename the size count restarts so the rotation is not retried on every record.

[Unreleased]: https://github.com/josemaria-toro/nexora/compare/v1.0.0...HEAD
[1.0.0]: https://github.com/josemaria-toro/nexora/releases/tag/v1.0.0
