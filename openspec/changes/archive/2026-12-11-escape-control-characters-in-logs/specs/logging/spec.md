## MODIFIED Requirements

### Requirement: Line escaping and traceback
Control characters (C0, DEL, C1, U+2028, U+2029) and lone surrogates in the message and the logger name MUST be escaped as literal text (`\r`, `\n`, `\t`, `\xNN`, `\uNNNN`) so a record is one line. The traceback of `exc_info` and the `stack_info` SHALL follow the line, with every physical line escaped the same way and indented by four spaces.

#### Scenario: Escaping and traceback
- **WHEN** a message contains a newline and the record has exception info
- **THEN** the newline is written as `\n` text and the traceback follows on indented lines

#### Scenario: Other control characters
- **WHEN** a message or logger name contains ESC, a vertical tab, U+0085, U+2028 or a lone surrogate
- **THEN** each is written as escaped text and no raw control character remains

#### Scenario: Exception text with line breaks
- **WHEN** an exception message contains a newline followed by text that looks like a record
- **THEN** that text is written indented and escaped, and never at the start of a physical line
