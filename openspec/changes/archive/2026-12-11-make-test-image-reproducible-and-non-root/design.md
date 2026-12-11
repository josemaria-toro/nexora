## Context
`Dockerfile.test` runs `pip install -e ".[dev]"` against ranges, so the resolved set changes over time. The container runs as root and `pip-audit` runs inside it as one of the verifications.

## Goals / Non-Goals
- Goal: the same commit builds the same dependency set and the same base images.
- Goal: tests and quality tools run without root.
- Non-goal: hash-checking (`--require-hashes`); wheels differ per CPU architecture and the developers use more than one, so hashes would not be portable.
- Non-goal: a CI pipeline (none exists yet).

## Decisions
- `constraints.txt` is generated from the resolved environment of the image itself (`pip freeze --exclude-editable` of `pip install -e ".[dev]"` run in the pinned base image) and committed; the project itself is excluded.
- The Dockerfile installs with `-c constraints.txt`, so `pyproject.toml` keeps its ranges (library compatibility) while the test environment is exact.
- Base images are pinned as `<tag>@sha256:<digest>` (the tag stays for readability); pip is pinned through a build argument.
- The image creates the user `nexora` (no login shell, no password) and switches to it after installing; `/app` is owned by it so pytest and coverage can write their caches.
- `pip-audit` keeps working as the unprivileged user: it audits the environment, which needs no write access.
- Refresh procedure (monthly, or when `pyproject.toml` changes): regenerate `constraints.txt`, run `pip-audit`, and review the diff. It is documented in the project documents.
- Deltas: 1 (within the limit of 10).

## Risks / Trade-offs
- Pins age: new security fixes are not picked up until the constraints are refreshed; mitigated by the monthly refresh with `pip-audit`.
- Pinned digests must be bumped by hand to receive base image patches.

## Open Questions
None.
