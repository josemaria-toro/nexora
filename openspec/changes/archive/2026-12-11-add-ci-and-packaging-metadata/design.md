## Context
Tests already run in Docker (`docker-compose.test.yml`, `Dockerfile.test`) with a PostgreSQL service. The guides require the verification checks locally and in CI. The package has no `py.typed` and minimal metadata.

## Goals / Non-Goals
- Goal: one workflow that runs every mandatory check and fails on any of them.
- Goal: a pre-commit gitleaks hook, as the security guide requires.
- Goal: ship `py.typed` and complete the metadata.
- Non-goal: branch protection settings, SBOM, scheduled audits, publishing to PyPI.

## Decisions
- The checks run inside the `tests` container of `docker-compose.test.yml` (black, ruff, mypy, lint-imports, pip-audit, pytest and `pytest -m integration --no-cov`), so CI and local runs use the same environment. No Python setup action is needed.
- gitleaks runs from its pinned official container image (`ghcr.io/gitleaks/gitleaks:v8.30.1`) over a full-history checkout, avoiding the licensed gitleaks action.
- Third-party actions are pinned to a full commit SHA with the version in a comment (`actions/checkout` v7.0.1). The workflow sets `permissions: contents: read`, a per-ref concurrency group that cancels superseded runs, job timeouts and no secrets. It triggers on pushes to `main` and `develop` and on pull requests to them.
- Jobs: `verify` (build, static checks, unit tests, integration tests, teardown) and `secrets` (gitleaks), running in parallel.
- `requires-python` stays `>=3.12`: a library does not cap the Python version. The build requirement becomes `setuptools>=75,<85`.
- `authors` carries the owner's name only (no email address). `__version__` is read from the installed distribution metadata so there is a single source of truth.
- A test checks that `py.typed` exists and that `__version__` matches the distribution; the wheel content is verified by building it.
- Two new capabilities, `ci` and `packaging`, because no existing capability covers repository tooling or distribution. Their Purpose is written by hand after archiving.
- Deltas: 6 (within the limit of 10).

## Risks / Trade-offs
- The workflow cannot be run locally: its YAML syntax is validated and every command it runs is executed with the verification script.
- Pinning to SHAs requires manual updates; accepted for supply-chain safety.
- The required-status-check setting is a GitHub repository setting, left to the owner.

## Open Questions
None.
