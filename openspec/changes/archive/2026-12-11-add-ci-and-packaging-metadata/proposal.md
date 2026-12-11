## Why
The repository has no continuous integration: nothing enforces black, ruff, mypy, import-linter, pytest (coverage >= 80), pip-audit or gitleaks, and the integration tests against PostgreSQL are never run automatically (issue #30). The package is fully typed but does not ship the `py.typed` marker, so consumers running mypy see every nexora type as `Any`, and the package metadata is incomplete (issue #32).

## What Changes
- Add a GitHub Actions workflow that runs, in the Docker test environment, black, ruff, mypy, import-linter, pip-audit, the unit tests with the coverage threshold and the integration tests against PostgreSQL, plus a gitleaks scan of the full history. Actions are pinned to commit SHAs and the workflow has read-only permissions.
- Add a pre-commit configuration with the gitleaks hook.
- Ship the `nexora/py.typed` marker as package data.
- Complete the `[project]` metadata (authors, keywords, classifiers, urls), bound the setuptools build requirement and expose `nexora.__version__`.

## Impact
- Capabilities: `ci` (new) and `packaging` (new).
- Affected files: `.github/workflows/ci.yml`, `.pre-commit-config.yaml`, `pyproject.toml`, `nexora/__init__.py`, `nexora/py.typed`, `tests/test_packaging.py`, `docs/project.en.md`, `docs/project.es.md`.
- Closes issues #30 and #32.
- Out of scope: making the workflow a required status check (a repository setting the owner configures on GitHub), SBOM generation on release, a scheduled dependency audit, and installing the pre-commit hook on each clone.
