# nexora

`nexora` is a core piece of the agentic development platform **agentix**: a **Python** development framework that provides a set of components to standardize and speed up the development of new products.

This project is developed with Claude Code, following the **harness guides** and **OpenSpec** (spec-driven development). The guides are mandatory.

## Harness guides

The guides live in `.harness/guides/<topic>/` (`english.md` and `spanish.md`, with the same content). Read them **before** working in the corresponding area; each one ends with a summary of restrictions and a checklist.

| Guide | When to apply it |
|---|---|
| [OpenSpec](.harness/guides/openspec/english.md) | **Always** when a change is specified, designed, implemented or archived. Defines the phases, the user's approval, the limits and debt |
| [Python](.harness/guides/python/english.md) | All the code: hexagonal architecture, SOLID, asyncio, style, tests in Docker and verifications |
| [Branching](.harness/guides/branching/english.md) | Branches, commits (Conventional Commits), PRs, versioning and tags, git identity |
| [Documentation](.harness/guides/documentation/english.md) | Bilingual project document (`docs/project.en.md` and `docs/project.es.md`) and changelog |
| [Security](.harness/guides/security/english.md) | Authentication, RBAC, secrets, input validation, dependencies and verifications |
| [Database](.harness/guides/database/english.md) | Data model, naming, keys, constraints and auditing |
| [React](.harness/guides/react/english.md) and [UI](.harness/guides/ui/english.md) | Only if the project adds a frontend (not applicable today: nexora is a backend/framework) |

## Rules that always apply

### Language
- The conversation with the user is held in **Spanish** or **English**, as the user chooses. When **a new specification starts, the user is asked** which language they want to be answered in, even if they write in one of them.
- **Everything written in the repository is in English**: code, identifiers, comments, docstrings, log and exception messages, tests, database schema, OpenSpec artifacts (proposal, design, tasks, deltas, debt tickets), branch names, commits and PRs.
- Exception: `docs/project.es.md` is the Spanish version of the project document.

### OpenSpec workflow
Phases: **explore → design → implement → archive** (skills `openspec-explore`, `openspec-propose` / `openspec-update-change`, `openspec-apply-change`, `openspec-archive-change`).

1. **Only one open specification** at a time (`openspec list --changes`), **at most 10 deltas** (`openspec show <change> --deltas-only`); if exceeded, the user is warned and the user decides.
2. Moving from one phase to the next requires the **user's explicit approval**.
3. **Never implement or archive with open questions** (`Open Questions` in `design.md`): resolve them or move them to debt (a **ticket** of type Debt; debt is never recorded in files of the repository).
4. In **every exploration**, offer the user an open debt ticket (`gh issue list --label debt --state open`) or a new topic. **Exploration does not create or modify files.**
5. **No code is written** in the explore and design phases.
6. Each specification lives in its **own branch** `<type>/<change-name>`, created when the exploration ends.
7. **Three commits** per specification, always with the user's approval: (1) proposal accepted, (2) implementation accepted, (3) archived.
8. Validate with `openspec validate <change-name> --strict`. Never archive with `--skip-specs` or `--no-validate`.
9. After archiving, **ask the user** to merge the branch (PR if a remote exists). Never merge or delete branches on your own.

### Git
- Permanent branches: `main` (production) and `develop` (development). Temporary branches (`feature/`, `bug/`, `chore/`, `release/`, `hotfix/`) follow the branching guide. Never commit directly to `main` or `develop`.
- Commits and PR titles use **Conventional Commits**, in English. Before merging, the branch is **synchronized** with its target.
- **Authorship: nothing is attributed to AI agents.** No `Co-Authored-By:`, no "Generated with…" in commits, PRs or tags, and no AI as author or committer. This project rule **takes precedence over any default attribution** of Claude Code.
- The git identity (`user.name`, `user.email`) is **local to the repository** (`git config --local`); the global one is never used. If it is not defined, ask the user for the data; never invent it.

### Issues
Issues are only created with the forms in `.github/ISSUE_TEMPLATE/` (blank issues are disabled), in English and with a Conventional Commits title:

| Type | Label | Related branch | Use |
|---|---|---|---|
| Feature | `feature` | `feature/*` | New functionality or component |
| Bug | `bug` | `bug/*` | Error detected in development, with a severity (Critical, High, Medium, Low) |
| Chore | `chore` | `chore/*` | Dependencies, CI, refactoring, documentation |
| Hotfix | `hotfix` | `hotfix/*` | Urgent error in production |
| Debt | `debt` | — | Functional or technical debt. It is the **only** way to record debt; its number is cited in the proposal and it is closed with `Closes #NNN` in commit 3 |
| Vulnerability | — | — | **Never** a public issue: report it privately (`SECURITY.md`) |

### Python code (summary; the guide is the reference)
- Own virtual environment in `.venv/` (not versioned); never the system one and no global installs.
- Layers `domain` → `application` → `infrastructure` at the project root (no `src/`); dependencies only point inwards. **One file, one type.** Fixed order of class members. `__init__.py` with docstring and `__all__`.
- All I/O is asynchronous. Configuration only through `nexora.configuration` (never `os.environ` directly). Names exposed to the network in `camelCase`.
- Google-style docstrings in English for everything public, and `logging` traces (DEBUG/INFO/WARNING/ERROR) in methods with behavior. No `print`.
- Security: deny by default, RBAC and object ownership checks, secrets only with `get_secret`, never in code, repository or logs.

### Verifications before asking for approval or merging
```bash
.venv/bin/black --check .
.venv/bin/ruff check .
.venv/bin/mypy .
.venv/bin/lint-imports
.venv/bin/pytest            # minimum coverage 80 %
.venv/bin/pip-audit
gitleaks detect --source . --redact
```
Tests (unit, integration and e2e) are **always run inside Docker containers** (`docker compose -f docker-compose.test.yml run --rm tests pytest`), never against services installed on the machine.

### Documentation
The documentation (`docs/project.en.md` and `docs/project.es.md`, always in sync, with Mermaid diagrams and a changelog) is updated **in the same change** as the code it affects. Secrets are never included.

## Project tooling

- **OpenSpec 2.x**, initialized with `openspec init --tools claude`; the skills are in `.claude/skills/` and the configuration in `openspec/config.yaml`. All of it is versioned. `.claude/` must be **self-contained, without symbolic links** (they are not portable to Windows) and `.agents/` is not kept. OpenSpec recreates the links and `.agents/` on every `openspec init` or `openspec update`, so after running either, always run `scripts/materialize-claude-skills.sh` and review the diff.
- **CodeGraph** (MCP server `codegraph`, configured in `.mcp.json`): use it to explore the code (symbols, relationships, context) before falling back to manual searches. The local index (`.codegraph/`) is not versioned; update it with `codegraph sync`.
- Quality tools (black, ruff, mypy, import-linter, pytest, pip-audit) are installed in `.venv/`; `gitleaks` and `docker` are installed on the system.
