# Project documentation guide

This guide defines what documentation every project must have, where it lives, what it contains as a minimum, and how it is kept up to date.

> [Spanish version](spanish.md)

## 1. Overview

Every project has **one project document**, available in **English and Spanish**, containing at least these sections:

| # | Section | What it is for |
|---|---|---|
| 1 | Context and objectives | Understand why the project exists and what it must achieve |
| 2 | Architecture diagram | See the whole system and its surroundings at a glance |
| 3 | Component diagram | Know the internal pieces and how they relate |
| 4 | Class diagram | Know the domain model and the main classes |
| 5 | Usage examples | Start using the project quickly |
| 6 | Configuration | Know what can be configured and how |
| 7 | Use cases and sequence diagrams | Understand the behaviour step by step |
| 8 | Integration with other systems | Know the external dependencies and contracts |
| 9 | Available environments | Know where each environment is deployed and how to access it |
| 10 | Artifact generation | Be able to build the project reproducibly |
| 11 | Deployment | Be able to deploy, verify and roll back |
| 12 | Changelog | Know what changed in each version |

Golden rules:

1. Every project has its project document from the first commit on `main`/`develop`.
2. The document exists in **English and Spanish**, and both versions are kept **in sync**.
3. Diagrams are written **as code** (Mermaid), not as images.
4. Documentation is updated **in the same PR** as the change that affects it.
5. Secrets (passwords, tokens, keys) are never included in the documentation.
6. Every release (merge into `main`) updates the changelog with the version of the corresponding tag.

Conventions that this guide assumes in projects:

- There are two permanent branches: `main` (the version deployed to production) and `develop` (the version deployed to development). Changes enter `develop` through a merge or PR from temporary `feature/*`, `bug/*` and `chore/*` branches; `main` only receives changes from `release/*` branches (created from `develop`) or `hotfix/*` branches (created from `main`), never directly from `develop`, and both are also merged into `develop`. Temporary branches are deleted once merged.
- Every merge into `main` produces a SemVer tag `v<major>.<minor>.<revision>`.
- Commits and PRs follow *Conventional Commits* and, together with branch names (lowercase ASCII only, digits and hyphens) and tag messages, are written in English.

## 2. Location, name and languages

```
<repository>/
├── README.md                  # short: what the project is + links to the documentation
└── docs/
    ├── project.en.md          # project document (English)
    └── project.es.md          # project document (Spanish)
```

- `README.md` contains at most the name, a one-paragraph description, the command to get started and links to `docs/project.en.md` and `docs/project.es.md`. It does not duplicate content from the project document.
- File names are in English, lowercase, with a language suffix (`.en.md`, `.es.md`).
- Both versions have **the same section structure in the same order**, so they can be compared easily.
- Each version links to the other at the top of the document.
- **If the versions disagree, the English one is the reference.** It is the same language that, by convention, is used for branches, commits and PRs.
- Identifiers (class names, component names, configuration keys, endpoints, commands) are **not translated** in either version; only the explanatory text is.
- If the project needs more detail (runbooks, ADRs, large API contracts), it may add more files under `docs/`, but the project document remains the entry point and links to them.

## 3. Document header

Every project document starts with a title and a metadata table:

| Field | Content |
|---|---|
| Project | Name |
| Owner | Team or contact person |
| Repository | URL |
| Status | `In development`, `Production`, `Deprecated`… |
| Latest version | Latest published tag (`v1.2.0`) |
| Last updated | Date (ISO 8601: `YYYY-MM-DD`) |

## 4. Minimum content per section

### 4.1 Context and objectives

Minimum content:

- **Context**: the problem or business need behind the project.
- **Objectives**: what it must achieve, preferably measurable.
- **Scope**: what it includes and what it does **not** include.
- **Users and actors**: who uses it or interacts with it.
- **Glossary**: domain terms or acronyms that are not obvious.
- **Constraints and assumptions**: technical, legal, schedule-related, etc.

### 4.2 Architecture diagram

A **high-level** view of the system in its environment: users, the project as a unit, its main data stores and the external systems it talks to.

- One overall diagram, plus a short text description of each element and of the relevant architectural decisions (style, key technologies, reasons).
- State the direction and protocol of communications.
- Levels 1 (context) and 2 (containers) of the [C4 model](https://c4model.com/) are recommended as a conceptual reference.

Example:

```mermaid
flowchart LR
    user([User]) --> web[Web application]
    web -->|HTTPS / JSON| api[Orders API]
    api --> db[(PostgreSQL)]
    api --> broker{{Message broker}}
    api -.->|HTTPS| pay[Payments gateway]
```

### 4.3 Component diagram

An **internal** view of each relevant deployable unit: modules or components, their responsibilities and the dependencies between them.

- One diagram per deployable unit (or a single one with subgraphs if it is small).
- A table or list with the responsibility of each component.
- Show which components talk to external systems or data stores.

Example:

```mermaid
flowchart TB
    subgraph api["Orders API"]
        controller[OrderController] --> service[OrderService]
        service --> repository[OrdersRepository]
        service --> client[PaymentClient]
    end
    repository --> db[(PostgreSQL)]
    client --> pay[Payments gateway]
```

### 4.4 Class diagram

The **domain** model and main classes: relevant attributes and methods, and relationships (association, composition, inheritance, dependency) with their cardinality.

- Not every class needs to be drawn: only the domain ones and those that help understand the design.
- For large systems, one diagram per module or bounded context.
- If the project is not object-oriented, use the equivalent (data model, types, entities) and say so explicitly.

Example:

```mermaid
classDiagram
    class Order {
        +UUID id
        +OrderStatus status
        +addItem(item) void
        +total() Money
    }
    class OrderItem {
        +String sku
        +int quantity
    }
    class OrderStatus {
        <<enumeration>>
        PENDING
        PAID
        CANCELLED
    }
    Order "1" *-- "*" OrderItem : contains
    Order --> OrderStatus
```

### 4.5 Usage examples

**Real, runnable** examples that let someone get started quickly:

- How to run the project locally (requirements and commands).
- Representative examples depending on the project type: API calls (request and response), CLI commands with their output, or library usage in code.
- Each example states clearly what it does and what result is expected.
- Examples must be **tested** whenever the interfaces change. Use fictitious data, never real data.

### 4.6 Configuration

A complete reference of the project's configuration, as a table:

| Key | Description | Type | Default | Required | Source |
|---|---|---|---|---|---|
| `database:url` | Database connection URL | string | — | Yes | Environment (`ORDERS_DATABASE__URL`) |
| `http:port` | Listening port | int | `8080` | No | JSON file |
| `database:password` | Database password (secret) | string | — | Yes | Database (`settings` table, encrypted) |

- The key is the configuration provider key, in the form `<section>:<key>` in `camelCase` (the environment variable name may be added). State the **source** of each value (environment, JSON file or database, following the precedence of the Python guide) and in which environments it changes.
- **Secret values are not documented**: only their name and where they come from (for example, "secrets manager, path `…`"), never their value.
- Document profiles or feature flags, if any.

### 4.7 Use cases and sequence diagrams

Each relevant use case is described with this template and accompanied by **at least one sequence diagram**:

| Field | Content |
|---|---|
| ID and name | `UC-01 Create order` |
| Actors | Who is involved (user, external system…) |
| Preconditions | What must hold beforehand |
| Main flow | Numbered steps |
| Alternative flows and errors | Variants and how they are handled |
| Postconditions | Resulting state |

Sequence diagram example:

```mermaid
sequenceDiagram
    actor User
    participant API as Orders API
    participant DB as Database
    participant Pay as Payments gateway
    User->>API: POST /orders
    API->>DB: save order (PENDING)
    API->>Pay: request payment
    Pay-->>API: payment confirmed
    API->>DB: update order (PAID)
    API-->>User: 201 Created
```

The diagram participants must match the components and systems in sections 2 and 3.

### 4.8 Integration with other systems

One row for each system the project integrates with:

| System | Direction | Protocol / format | Authentication | Contract | Contact | Failure behaviour |
|---|---|---|---|---|---|---|
| Payments gateway | Outbound | HTTPS / JSON | OAuth2 client credentials | Link to OpenAPI | Payments team | Retries with backoff; the order stays `PENDING` |

- Always link the **contract** (OpenAPI, event schema, WSDL…) instead of copying it.
- State relevant limits (quotas, SLAs, maintenance windows).
- A project with no integrations says so explicitly ("No external integrations").

### 4.9 Available environments

| Environment | Purpose | Deployed branch / version | URL | Access | Owner |
|---|---|---|---|---|---|
| Development | Continuous integration of changes | `develop` | `https://dev.example.com` | Development team | Team |
| Production | Real usage | `main` (latest tag `v<x.y.z>`) | `https://example.com` | End users | Team |

- The `develop` branch is deployed to the development environment and the `main` branch to production. If there are more environments (testing, pre-production…), document them too.
- State how to request access, what data each environment holds (real, anonymised, synthetic) and the relevant differences between environments.

### 4.10 Artifact generation

Everything needed to build the project **reproducibly**:

- **Requirements**: tools and versions (SDK, compiler, package manager, Docker…).
- **Build steps**: the exact commands to compile, run the tests and package. Tests run in Docker containers, so the exact command is documented (for example, `docker compose run`).
- **Generated artifacts**: type (JAR, container image, package…), name, and how they are versioned. The version of production artifacts matches the `v<major>.<minor>.<revision>` tag on `main`; those built from `develop` carry no release tag and are identified by the commit (for example, `develop-<short-sha>`).
- **Where they are published**: artifact registry or repository.
- **CI pipeline**: which stages it runs and what triggers each one.
- Integrity, if applicable: signatures, checksums, SBOM.

### 4.11 Deployment

How an artifact is taken to each environment:

- **Process per environment**: manual or automated, who can run it and what triggers it (merge into `develop`, merge into `main`/tag…).
- **Ordered steps**: including database migrations and configuration changes.
- **Infrastructure requirements** and dependencies needed before deploying.
- **Post-deployment verification**: health checks and smoke tests that confirm the deployment went well.
- **Rollback**: how to return to the previous version and when to do so.
- A diagram of the deployment pipeline is recommended.

### 4.12 Changelog

The [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) format is followed, with [SemVer](https://semver.org/) versions matching the tags on `main`.

```markdown
## [Unreleased]

### Added
- Card payment support.

## [1.2.0] - 2026-12-02

### Added
- OAuth login.

### Fixed
- Duplicate charge when retrying a payment.

[Unreleased]: https://example.com/repo/compare/v1.2.0...HEAD
[1.2.0]: https://example.com/repo/compare/v1.1.0...v1.2.0
```

- Versions are listed from newest to oldest and carry an ISO 8601 date.
- Categories: `Added`, `Changed`, `Deprecated`, `Removed`, `Fixed`, `Security`.
- Entries are written for **people** (what changes for whoever uses or maintains the project), not as a dump of `git log`.
- Breaking changes are marked with `**BREAKING**` at the start of the entry.

Mapping from Conventional Commits:

| Commit | Changelog category |
|---|---|
| `feat` | `Added` |
| `fix` | `Fixed` |
| `perf`, `refactor` (if it affects whoever uses the project) | `Changed` |
| `!` or `BREAKING CHANGE` | `Changed` or `Removed`, marked `**BREAKING**` |
| Vulnerability fixes | `Security` |
| `docs`, `style`, `test`, `build`, `ci`, `chore` | Usually not recorded |

## 5. Diagrams as code

- They are written in **[Mermaid](https://mermaid.js.org/)** inside ```` ```mermaid ```` blocks, which GitHub, GitLab and most Markdown viewers render directly.
- Benefits: they are versioned, reviewed in the PR and compared in the diff.
- Types to use: `flowchart` (architecture and components), `classDiagram` (classes) and `sequenceDiagram` (sequences).
- If another tool is needed (PlantUML, draw.io, etc.), the **source file** is versioned next to the exported image, and the image is never updated without updating the source.
- Every diagram has a title or an introductory paragraph and is never left unexplained.
- Keep them readable: a diagram should fit on one screen; if it grows, split it.
- Diagram texts are translated in each version of the document; identifiers are not.

## 6. Maintenance

### When to update

| Change | Sections to review |
|---|---|
| New functionality or use case | 4, 5, 7 and, where relevant, 2, 3 and 8 |
| Model or class change | 4 |
| Component or architecture change | 2 and 3 |
| New or changed configuration key | 6 |
| New integration or contract change | 8 and 7 |
| New environment or access change | 9 |
| Tooling, build or pipeline change | 10 and 11 |
| Any user-visible change | 12 (`Unreleased`) |

### Workflow with branches

- Documentation is changed **in the same branch and the same PR** (or merge, if there is no remote) as the code change, and in both languages at once.
- Changes that only affect the documentation go in a `chore/*` branch (for example, `chore/update-architecture-diagram`) from `develop`, like any other temporary branch.
- Every PR with visible changes adds its entry under `## [Unreleased]` in the changelog.
- **Release (`develop` → `main`)**: the move to production is always made from a temporary `release/<x-y-z>` branch created from `develop` (for example, `release/1-2-0` for `v1.2.0`; branch names do not allow dots). **On that branch**, the version and the changelog are updated (`Unreleased` is renamed to the new version with its date and a new empty `Unreleased` is added), along with the document header and links, the rest of the affected documentation and any file that declares the project version. The branch is merged into `main` (where the `v<x.y.z>` tag is created) and also into `develop`, so that both branches keep the updated changelog. The version is calculated with SemVer according to the commits included since the last tag.
- **Hotfix**: the documentation, the changelog and the version are updated in the `hotfix/*` branch itself (with the new revision version), and the branch is merged into `main` and into `develop`. When syncing it with `develop`, any conflict is resolved by leaving `Unreleased` at the top and the hotfix entry below it.
- Documentation commit messages use the `docs` type (for example, `docs(changelog): add v1.2.0 entry`).

### PR review

- [ ] Changes that affect the documentation update it in the same PR.
- [ ] The English and Spanish versions have the same content and structure.
- [ ] Diagrams render correctly and reflect the code.
- [ ] Usage examples still work.
- [ ] There are no secrets or real data in the documentation.
- [ ] The changelog includes the change, if it is visible to whoever uses the project.

## 7. Summary of restrictions

| Action | Allowed |
|---|---|
| A project without a project document | ❌ |
| A document in a single language | ❌ |
| Changing code without updating the affected documentation | ❌ |
| Updating one language without updating the other | ❌ |
| Diagrams only as images, without source | ❌ |
| Including secrets or real data in the documentation | ❌ |
| Merging into `main` without updating the changelog | ❌ |
| Translating identifiers (classes, keys, commands) | ❌ |

## 8. Template

Copy into `docs/project.en.md` and `docs/project.es.md` (the latter with the headings translated according to the Spanish version of this guide).

````markdown
# <Project name>

> Spanish version: [project.es.md](project.es.md)

| Field | Content |
|---|---|
| Project | <name> |
| Owner | <team or contact> |
| Repository | <url> |
| Status | <In development / Production / Deprecated> |
| Latest version | <vX.Y.Z> |
| Last updated | <YYYY-MM-DD> |

## 1. Context and objectives

### Context
### Objectives
### Scope
### Users and actors
### Glossary
### Constraints and assumptions

## 2. Architecture diagram

```mermaid
flowchart LR
    user([User]) --> system[System]
```

## 3. Component diagram

```mermaid
flowchart TB
    a[Component A] --> b[Component B]
```

| Component | Responsibility |
|---|---|
| | |

## 4. Class diagram

```mermaid
classDiagram
    class Entity
```

## 5. Usage examples

## 6. Configuration

| Key | Description | Type | Default | Required | Source |
|---|---|---|---|---|---|
| | | | | | |

## 7. Use cases

### UC-01 <Name>

| Field | Content |
|---|---|
| Actors | |
| Preconditions | |
| Main flow | |
| Alternative flows and errors | |
| Postconditions | |

```mermaid
sequenceDiagram
    actor User
    participant S as System
    User->>S: request
    S-->>User: response
```

## 8. Integration with other systems

| System | Direction | Protocol / format | Authentication | Contract | Contact | Failure behaviour |
|---|---|---|---|---|---|---|
| | | | | | | |

## 9. Available environments

| Environment | Purpose | Deployed branch / version | URL | Access | Owner |
|---|---|---|---|---|---|
| Development | | `develop` | | | |
| Production | | `main` | | | |

## 10. Artifact generation

### Requirements
### Build steps
### Generated artifacts
### CI pipeline

## 11. Deployment

### Process per environment
### Steps
### Post-deployment verification
### Rollback

## 12. Changelog

## [Unreleased]

### Added
- 

[Unreleased]: <url>/compare/<latest-tag>...HEAD
````
