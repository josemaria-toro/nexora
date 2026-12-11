## Context

Guide 10.7: flow at DEBUG, milestones at INFO, abnormal controlled situations (defaults, rejected requests) at WARNING, never secrets or values. `BaseRepository` already traces its operations; the listed modules do not.

## Goals / Non-Goals

- Goals: make the branch taken observable from the DEBUG log; keep secrets out.
- Non-Goals: member order (issue #33), database model files, abstract contracts and validation-only `__post_init__` methods.

## Decisions

- Repository state changes are traced at DEBUG; the INFO milestones stay in `SessionService`, to avoid duplicate INFO records.
- `lock_for_refresh` returning `None` is a WARNING in the repository only (the service traces at DEBUG).
- Each missing configuration key that falls back to its default is a WARNING with the key name and no value.
- `ActivityContext.parse` traces only the success path, so an invalid header still yields a single WARNING.
- `Convert.to_*` trace the target only, never the value.
- Deltas: 4 (within the limit of 10).

## Risks / Trade-offs

- Option defaults at WARNING can be noisy for applications that rely on defaults; accepted as the guide asks for it.
- Tests asserting an exact record list may be affected; existing ones were reviewed.

## Open Questions

None.
