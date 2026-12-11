# test-environment Specification

## Purpose

The Docker test environment is reproducible (exact dependency versions and base images pinned by digest) and runs as an unprivileged user.

## Requirements

### Requirement: Reproducible and unprivileged test image
The Docker test environment SHALL install the exact dependency versions recorded in a committed constraints file, SHALL pin its base images by digest, and SHALL run the tests and quality tools as an unprivileged user.

#### Scenario: Exact dependency versions
- **WHEN** the test image is built from a given commit
- **THEN** every installed third-party package has the version listed in `constraints.txt`

#### Scenario: Pinned base images
- **WHEN** the test image or the PostgreSQL service is built or pulled
- **THEN** the base image is selected by digest rather than by a floating tag alone

#### Scenario: Unprivileged execution
- **WHEN** a command runs inside the tests container
- **THEN** it runs as a non-root user that can write the project cache files

### Requirement: Architecture rules
The test suite SHALL include architecture tests that fail when a class in `nexora/` does not follow the member order of the Python guide, or when a package `__init__.py` lacks a docstring or lists an unsorted `__all__`.

#### Scenario: Members out of order
- **WHEN** a class defines a public method after a non-public one or methods out of alphabetical order
- **THEN** the architecture test fails naming the class and member

#### Scenario: Unsorted exports
- **WHEN** a package `__init__.py` lists `__all__` out of alphabetical order
- **THEN** the architecture test fails
