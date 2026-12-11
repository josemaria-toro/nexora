# core Specification

## Purpose

Provide conversion of external values (text, numbers, booleans, enumerations and lists) into typed values with uniform errors, and generation of time-ordered UUID version 7 identifiers.

## Requirements

### Requirement: Public API of the core component
The system SHALL export `Convert` and `IdentifierGenerator` from `nexora.core`, and `__all__` MUST list exactly those two names.

#### Scenario: Import from the package
- **WHEN** a caller runs `from nexora.core import Convert, IdentifierGenerator`
- **THEN** both classes are available

### Requirement: Type-directed conversion
The system SHALL provide `Convert.to(value, target)` that converts a value to `str`, `int`, `float`, `bool`, `Decimal`, any `Enum` subclass, or `list` / `list[T]` of those, delegating to the matching specific converter. A bare `list` SHALL mean a list of text. Any other target type MUST raise `TypeCastError` with a message starting "Unsupported type".

#### Scenario: Supported targets
- **WHEN** `Convert.to("42", int)`, `Convert.to("yes", bool)` and `Convert.to("1,2,3", list[int])` are called
- **THEN** they return `42`, `True` and `[1, 2, 3]`

#### Scenario: Bare list means text items
- **WHEN** `Convert.to("a, b", list)` is called
- **THEN** it returns `["a", "b"]`

#### Scenario: Unsupported target
- **WHEN** `Convert.to("x", dict)` is called (also `set`, `bytes`, `object`, `list | None`)
- **THEN** `TypeCastError` is raised with "Unsupported type" in the message

### Requirement: Text, integer and float conversion
The system SHALL provide `to_string`, `to_integer` and `to_float`. `to_string` MUST accept `str`, `int`, `float`, `Decimal` and booleans (as `true`/`false`). `to_integer` MUST accept integers, integral floats and text made of an optional sign and ASCII digits; `to_float` MUST accept integers, floats and text, and return a finite `float`. Surrounding spaces are ignored; booleans are rejected by the numeric converters and other inputs MUST raise `TypeCastError`.

#### Scenario: Valid conversions
- **WHEN** `to_string(True)`, `to_integer(" 12 ")`, `to_integer(3.0)` and `to_float(2)` are called
- **THEN** they return `"true"`, `12`, `3` (an `int`) and `2.0` (a `float`)

#### Scenario: Invalid integer
- **WHEN** `to_integer` receives `True`, `3.5`, `"1.5"`, `""`, `None`, `[1]`, `"1_0"` or a non-ASCII digit such as `"９"`
- **THEN** `TypeCastError` is raised

#### Scenario: Invalid float and text
- **WHEN** `to_float` receives `True`, `"abc"`, `""` or `None`, or `to_string` receives a list, `None` or an arbitrary object
- **THEN** `TypeCastError` is raised

#### Scenario: Non-finite float
- **WHEN** `to_float` receives `"nan"`, `"inf"`, `"-inf"`, `"1e999"`, `float("nan")` or `float("inf")`
- **THEN** `TypeCastError` is raised

### Requirement: Decimal conversion
The system SHALL provide `Convert.to_decimal` accepting text (surrounding spaces ignored), integers and floats; floats MUST be converted through their textual form so no binary noise appears. Booleans, non-finite results (`NaN`, `sNaN`, infinity) and any other input, including unparsable text and empty text, MUST raise `TypeCastError`.

#### Scenario: Float without noise
- **WHEN** `to_decimal(0.1)` is called
- **THEN** the result is `Decimal("0.1")`

#### Scenario: Text keeps its precision
- **WHEN** `to_decimal(" 1.10 ")` is called
- **THEN** the result's string form is `"1.10"`

#### Scenario: Invalid decimal
- **WHEN** `to_decimal` receives `True`, `"abc"`, `""`, `None` or `[1]`
- **THEN** `TypeCastError` is raised

#### Scenario: Non-finite decimal
- **WHEN** `to_decimal` receives `"NaN"`, `"sNaN"`, `"Infinity"`, `"-Infinity"` or `float("nan")`
- **THEN** `TypeCastError` is raised

### Requirement: Boolean conversion
The system SHALL provide `Convert.to_boolean` accepting booleans, the integers 0 and 1, and text equal (ignoring case and surrounding spaces) to `true`, `1`, `yes`, `on` (true) or `false`, `0`, `no`, `off` (false). Everything else MUST raise `TypeCastError`.

#### Scenario: Accepted forms
- **WHEN** `to_boolean(" Yes ")`, `to_boolean("OFF")`, `to_boolean(1)` are called
- **THEN** they return `True`, `False`, `True`

#### Scenario: Rejected values
- **WHEN** `to_boolean` receives `"maybe"`, `""`, `2`, `-1`, `1.0`, `None` or `[1]`
- **THEN** `TypeCastError` is raised

### Requirement: Enumeration conversion
The system SHALL provide `Convert.to_enum(value, target)` that returns the member of `target` whose name, or whose value as text, equals the text of `value` after stripping surrounding spaces. Matching MUST be case-sensitive, and when no member matches `TypeCastError` MUST be raised.

#### Scenario: By name or by value
- **WHEN** `to_enum("RED", Color)`, `to_enum(" BLUE ", Color)` and `to_enum(1, Color)` are called, with `RED = 1` and `BLUE = 2`
- **THEN** they return `Color.RED`, `Color.BLUE` and `Color.RED`

#### Scenario: Not a member
- **WHEN** `to_enum` receives `"GREEN"`, `"red"`, `"3"`, `""` or `None`
- **THEN** `TypeCastError` is raised

### Requirement: List conversion
The system SHALL provide `Convert.to_list(value, item_type=str)` accepting a list, JSON list text or comma-separated text, converting every item with `Convert.to(item, item_type)`. Blank text MUST give an empty list and an input list MUST be copied. Any other input, invalid or too deeply nested JSON, an unconvertible item or a nested list item type MUST raise `TypeCastError`.

#### Scenario: Supported forms
- **WHEN** `to_list(value, int)` is called with `[1, 2]`, `"[1, 2]"`, `"1, 2"` or `" 1,2 "`
- **THEN** each returns `[1, 2]`

#### Scenario: Empty and copy
- **WHEN** `to_list` receives `""`, `"   "` or `[]`, or a non-empty list object
- **THEN** it returns an empty list, or a new list equal to but not identical with the input

#### Scenario: Items converted to the item type
- **WHEN** `to_list('["RED", "2"]', Color)` is called
- **THEN** it returns `[Color.RED, Color.BLUE]`

#### Scenario: Invalid list inputs
- **WHEN** `to_list` receives `5`, `None`, `{"a": 1}`, `"[1,"`, or `"1, x"` with `int`, or `item_type` is `list` or `list[int]`
- **THEN** `TypeCastError` is raised (with "Nested" in the message for nested item types)

#### Scenario: Deeply nested JSON
- **WHEN** `to_list` receives a text of 100000 opening brackets
- **THEN** `TypeCastError` is raised

### Requirement: Conversion error and logging contract
Every conversion failure of `Convert` SHALL raise `TypeCastError` (a `BaseError` whose `code` is `type_cast`) and log one WARNING record. Neither the error message nor any log record MUST contain the offending value, including when a list item fails, and each call to `Convert.to` SHALL log a DEBUG record that includes the requested target type.

#### Scenario: Failure is a BaseError
- **WHEN** `Convert.to("abc", int)` fails
- **THEN** the raised exception is caught as `BaseError`, is a `TypeCastError`, and has `code == "type_cast"`

#### Scenario: Secret not leaked
- **WHEN** `Convert.to("s3cr3t-value", int)` (or float, bool, Decimal, an enum, `list[int]`) fails, or `Convert.to("1, s3cr3t-value", list[int])` fails
- **THEN** neither the error message nor the captured logs contain the value, and a WARNING was logged

#### Scenario: Debug trace
- **WHEN** `Convert.to("42", int)` is called with DEBUG logging enabled
- **THEN** a log record whose message contains `target=` is emitted

### Requirement: Time-ordered unique identifiers
The system SHALL provide the static method `IdentifierGenerator.uuid7()` returning a `uuid.UUID` of version 7 (RFC 9562, RFC 4122 variant) whose leading 48 bits are the Unix time in milliseconds. Identifiers created by one process MUST be unique and strictly increasing, even within one millisecond, across threads and when the clock goes backwards, so sorting them gives the creation order.

#### Scenario: Version and variant
- **WHEN** `IdentifierGenerator.uuid7()` is called
- **THEN** the result is a `UUID` with `version == 7` and `variant == "specified in RFC 4122"`

#### Scenario: Timestamp prefix
- **WHEN** the clock reports 1700000000123 ms and an identifier is created
- **THEN** `identifier.int >> 80` equals 1700000000123

#### Scenario: Same millisecond
- **WHEN** 50 identifiers are created while the clock stays at the same millisecond
- **THEN** they are all distinct and already in sorted order

#### Scenario: Counter overflow
- **WHEN** the 12-bit counter is at 4095 in the current millisecond and two identifiers are created
- **THEN** the first has the next millisecond and a counter of 0, and is less than the second

#### Scenario: Clock going backwards
- **WHEN** the clock reports 9000, 8000, 7000 ms on three successive calls
- **THEN** the three identifiers are distinct and in increasing order

#### Scenario: Concurrency
- **WHEN** 8 threads each create 1250 identifiers
- **THEN** all 10000 identifiers are distinct

### Requirement: Only TypeCastError for extreme input
Every `Convert` conversion SHALL raise `TypeCastError`, and no other exception, for any input, including integers above the float range, integers of thousands of digits and deeply nested JSON text.

#### Scenario: Huge integers
- **WHEN** `to_float`, `to_decimal`, `to_string` or `to_enum` receives an integer of 5000 digits, or `to_float` receives `10**400`
- **THEN** `TypeCastError` is raised, with no `ValueError` or `OverflowError`

#### Scenario: Huge integer text
- **WHEN** `to_integer` receives a text of 5000 digits
- **THEN** `TypeCastError` is raised

### Requirement: Conversion method traces
Each `Convert.to_boolean`, `to_decimal`, `to_enum`, `to_float`, `to_integer`, `to_list` and `to_string` call SHALL log a DEBUG record naming the target and never the value.

#### Scenario: Scalar conversions
- **WHEN** `to_boolean`, `to_integer` and `to_string` are called with DEBUG logging enabled
- **THEN** one DEBUG record per call is logged and none contains the value
