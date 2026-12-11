# packaging Specification

## Purpose

Distribute the package with its type information, complete metadata and an exposed version.

## Requirements

### Requirement: Typed package marker
The distribution SHALL include the `py.typed` marker in the `nexora` package, so that type checkers use the inline annotations of nexora in consumer projects.

#### Scenario: Marker in the wheel
- **WHEN** the wheel is built
- **THEN** it contains `nexora/py.typed`

### Requirement: Package metadata
The package metadata SHALL declare the authors, keywords, classifiers (Python version, licence and typing) and project URLs, and the build system requirement MUST be bounded to a range of setuptools versions.

#### Scenario: Metadata in the distribution
- **WHEN** the installed distribution metadata is read
- **THEN** it lists the `Typing :: Typed` and MIT licence classifiers and the project URLs

### Requirement: Package version
The system SHALL expose `nexora.__version__` with the version of the installed distribution.

#### Scenario: Version matches the distribution
- **WHEN** a caller reads `nexora.__version__`
- **THEN** it equals the version in the distribution metadata
