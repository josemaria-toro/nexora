## ADDED Requirements

### Requirement: Architecture rules
The test suite SHALL include architecture tests that fail when a class in `nexora/` does not follow the member order of the Python guide, or when a package `__init__.py` lacks a docstring or lists an unsorted `__all__`.

#### Scenario: Members out of order
- **WHEN** a class defines a public method after a non-public one or methods out of alphabetical order
- **THEN** the architecture test fails naming the class and member

#### Scenario: Unsorted exports
- **WHEN** a package `__init__.py` lists `__all__` out of alphabetical order
- **THEN** the architecture test fails
