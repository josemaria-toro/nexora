## Context
`BaseLogger.format` in `nexora/logging/base_logger.py` builds the line from the format of the options. `_escape` replaces only `\r` and `\n`, and only for the message and the logger name; the traceback of `exc_info` and `stack_info` are appended raw after a newline.

## Goals / Non-Goals
Goals:
- A record is always one line followed by clearly indented continuation lines.
- No control character or Unicode line separator reaches the output unescaped.

Non-Goals:
- Escaping the backslash character itself (the escaping is for readability, not a reversible encoding).
- Changing the format template, which is configuration and not user input.

## Decisions
- One compiled pattern matches `\x00-\x1f`, `\x7f-\x9f`, U+2028, U+2029 and surrogates; `\r`, `\n` and `\t` become `\r`, `\n`, `\t` text, the others `\xNN` or `\uNNNN`. Lone surrogates are escaped so the line can be encoded as UTF-8.
- The traceback and the stack are split on `\n`, each part is escaped and prefixed with four spaces, so no physical line of them can start like a record.
- Deltas: 1 (within the limit of 10).

## Risks / Trade-offs
- Consumers that parsed an unindented traceback must account for the four-space indent.
- Tabs in messages are now written as `\t` text.

## Open Questions
None.
