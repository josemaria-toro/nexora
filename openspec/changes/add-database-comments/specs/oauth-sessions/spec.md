## ADDED Requirements

### Requirement: OAuth table comments
The system SHALL declare a comment on the tables `applications`, `application_domains` and `sessions` and on every column, including foreign keys. The comment of each personal-data column of `sessions` (`ip_address`, `subject`, `user_name`, `user_email`) MUST state that it holds personal data.

#### Scenario: Table and column comments
- **WHEN** the metadata of the OAuth models is inspected
- **THEN** each table and each column has a non-empty comment

#### Scenario: Personal data marked
- **WHEN** the comment of `sessions.user_email` is read
- **THEN** it states that the column holds personal data
