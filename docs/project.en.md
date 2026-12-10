# nexora

> Spanish version: [project.es.md](project.es.md)

| Field | Content |
|---|---|
| Project | nexora |
| Owner | José María Toro |
| Repository | https://github.com/josemaria-toro/nexora |
| Status | In development |
| Latest version | None published yet |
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

The behaviour of each component is described in its OpenSpec specification (`openspec/specs/`); this section is completed with the main classes as the specifications are archived.

```mermaid
classDiagram
    class BaseError
    class ConfigurationBuilder
    class ConfigurationProvider
    class Database
    class UnitOfWork
    ConfigurationBuilder --> ConfigurationProvider : builds
    UnitOfWork --> Database : uses
```

## 5. Usage examples

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e ".[dev]"
```

Examples for each component are added together with its documentation.

## 6. Configuration

The framework itself reads no configuration; each product builds its settings with `nexora.configuration`. The keys used by the components are documented in their specifications.

| Key | Description | Type | Default | Required | Source |
|---|---|---|---|---|---|
| — | No keys defined by the framework itself | — | — | — | — |

## 7. Use cases

### UC-01 Build the configuration of a product

| Field | Content |
|---|---|
| Actors | Product developer |
| Preconditions | The product defines its environment variables prefix and sources |
| Main flow | 1. Create a `ConfigurationBuilder`. 2. Add the sources. 3. Build the provider. 4. Read values with `get_value` or `get_secret`. |
| Alternative flows and errors | A missing key raises a not-found error; an invalid value raises a type-cast error |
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
```

### Generated artifacts
A Python wheel named `nexora-<version>`. Production versions match the `v<major>.<minor>.<revision>` tag of `main`.

### CI pipeline
Not defined yet.

## 11. Deployment

The library is published as a wheel; there is no runtime deployment. Rolling back means pinning the previous version in the consuming product.

## 12. Changelog

## [Unreleased]

### Added
- Initial project structure: guides, OpenSpec configuration, issue forms and packaging.

[Unreleased]: https://github.com/josemaria-toro/nexora/commits/develop
