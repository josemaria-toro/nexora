# ci Specification

## Purpose

Run the mandatory verification checks and the secret scan automatically on every change, with a hardened GitHub Actions workflow.

## Requirements

### Requirement: Verification pipeline
The system SHALL provide a GitHub Actions workflow that runs on every push to `main` and `develop` and on every pull request targeting them, and that executes in the Docker test environment black, ruff, mypy, import-linter, pip-audit, the unit tests with the coverage threshold and the integration tests against PostgreSQL.

#### Scenario: A check fails
- **WHEN** any of the checks fails in a pull request
- **THEN** the workflow run fails

#### Scenario: Integration tests run against PostgreSQL
- **WHEN** the workflow runs
- **THEN** the integration tests run with the PostgreSQL service of the test environment

### Requirement: Secret scanning
The system SHALL scan the whole repository history for secrets with gitleaks in the workflow, and SHALL provide a pre-commit configuration that runs gitleaks on staged changes.

#### Scenario: A secret is committed
- **WHEN** a commit in the history contains a secret detected by gitleaks
- **THEN** the secret scanning job fails

### Requirement: Hardened workflow
The workflow MUST pin every third-party action to a full commit SHA, MUST declare read-only repository permissions, MUST NOT use repository secrets and SHALL cancel runs superseded by a newer push to the same reference.

#### Scenario: Permissions
- **WHEN** the workflow file is inspected
- **THEN** its permissions grant only `contents: read` and every `uses:` reference is a 40-character commit SHA
