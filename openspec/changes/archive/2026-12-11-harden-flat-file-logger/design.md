## Context

`FlatFileLogger` opens its file with `Path.open`, creates the directory with default permissions, computes the size with strict UTF-8 and lists the directory outside the guarded block. `ConsoleLogger` writes the line as is to a stream whose encoding may be narrow.

## Goals / Non-Goals

**Goals:** no record is lost for encoding reasons; logs are private to the owner and never written through a symbolic link; listing failures neither leak nor break the logger.

**Non-Goals:** configurable modes, changing permissions of an existing directory or file, Windows ACLs, multi-process safety.

## Decisions

- Open with `os.open(O_WRONLY | O_APPEND | O_CREAT | O_NOFOLLOW, 0o600)` and wrap it with `os.fdopen(..., errors="backslashreplace")`; `O_NOFOLLOW` is used when the platform defines it. The size is taken with `os.fstat` on the opened descriptor and counted with the same `backslashreplace` encoding.
- `mkdir(mode=0o700, parents=True, exist_ok=True)`; an existing directory is left untouched.
- `_highest_number` moves inside the start-up guarded block (closing the stream on failure) and is computed before closing the stream in `_rotate`; a failure there goes to `handleError` and the current file keeps being used.
- The console writer encodes the line with the stream encoding and `backslashreplace` when the stream declares one.
- Deltas: 3 (within the limit of 10).

## Risks / Trade-offs

- Existing logs keep their previous permissions. Escaped characters change the text of the line only when it could not be encoded.

## Open Questions

None.
