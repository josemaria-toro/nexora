## Context

The `configuration` capability flattens JSON files and environment variables into
normalised keys. The parsing steps are lenient: `json.loads` defaults, a regular
expression that ignores unknown characters, and a plain `startswith` prefix check.

## Goals / Non-Goals

**Goals:**
- Accept a BOM; reject duplicate names and non-finite numbers in JSON.
- Never rewrite a key silently; reject unsupported characters.
- Load only variables that belong to the prefix.

**Non-Goals:**
- Supporting non-ASCII or punctuated key names.
- Changing precedence, encryption or the database source.

## Decisions

- Read with `encoding="utf-8-sig"`: it strips an optional BOM and decodes plain
  UTF-8 identically.
- `json.loads` gets an `object_pairs_hook` that raises on a repeated name and a
  `parse_constant` that raises on `NaN`/`Infinity`/`-Infinity`; the reason is
  recorded and reported without including any key or value.
- `KeyNormalizer` validates each segment with `^[A-Za-z0-9_]+$` (full match)
  before extracting words; the error names the segment, as it already did.
- The environment prefix matches when the name starts with it and either the prefix
  ends with `_` or the next character is `_`. A name equal to the prefix is skipped.
  Matching variables that cannot be normalised still raise, naming the variable.
- Deltas: 4 (within the limit of 10).

## Risks / Trade-offs

- Existing JSON keys with `-`, `.` or spaces now fail at startup. This is intended:
  the previous result was a silent rewrite.
- Prefix `APP` no longer loads `APPLICATION_X`; callers relying on that must use a
  more specific prefix.

## Open Questions

None.
