## Why
The Docker test image resolves dependencies from the version ranges of `pyproject.toml`, upgrades pip without a pin, builds from floating tags (`python:3.12-slim`, `postgres:16-alpine`) and runs the tests as root. Two builds of the same commit can therefore install different versions, a failure cannot be reproduced from an old commit and a compromised release would be pulled in silently (issue #36).

## What Changes
- Add a committed `constraints.txt` with the exact versions resolved for the `dev` extra inside the test image; the image installs with `-c constraints.txt`.
- Pin the Python and PostgreSQL base images by digest and pin pip.
- Run the test image as an unprivileged user.
- Document how to refresh the constraints and the non-root behaviour in the build section of both project documents.

## Impact
- Capability: `test-environment` (new, 1 requirement).
- Code: `Dockerfile.test`, `docker-compose.test.yml`, new `constraints.txt`.
- Docs: build section and changelog in `docs/project.en.md` and `docs/project.es.md`.
- Closes issue #36.
