## Context

Guide section 7 orders members as: attributes, `__init__`, other special methods (alphabetical), properties, methods; within properties and methods public first, then non-public, alphabetical ignoring leading underscores.

## Goals / Non-Goals

- Goals: make the order verifiable and fix every current violation.
- Non-Goals: changing behaviour, renaming members or reordering nested classes.

## Decisions

- The test ranks members by `(group, non_public, name without leading underscores)`; `@classmethod` and `@staticmethod` are ordinary methods, `@property` is the property group, setters and deleters stay after their getter and are not ranked.
- A name is non-public when it starts with `_` (dunder names are special methods, not non-public).
- The reordering is done mechanically from the AST so that bodies are moved verbatim.
- Deltas: 1 (within the limit of 10)

## Risks / Trade-offs

- Large textual diff, mitigated by pure moves (`git diff -w --stat` shows equal insertions and deletions).

## Open Questions

None.
