## Why
The loggers only escape `\r` and `\n` in the message and the logger name. The traceback and the stack of a record are appended raw, and other control characters (ESC, VT, FF, NEL, U+2028, U+2029, lone surrogates) are written as they come. Text influenced by users, for example inside an exception message, can therefore start extra physical lines that look like genuine records or alter what a terminal shows.

## What Changes
- Escape every C0 and C1 control character, DEL, U+2028, U+2029 and lone surrogate in the message and the logger name as literal text.
- Escape the same characters in the traceback and the stack of a record, and indent each of their physical lines, so a record always stays one logical entry.

## Impact
- Affected spec: `logging` (one modified requirement).
- Affected code: `nexora/logging/base_logger.py`, tests in `tests/logging/`, `docs/project.en.md` and `docs/project.es.md`.
- Output change: traceback and stack lines are now indented by four spaces.
