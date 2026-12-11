## MODIFIED Requirements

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

## ADDED Requirements

### Requirement: Only TypeCastError for extreme input
Every `Convert` conversion SHALL raise `TypeCastError`, and no other exception, for any input, including integers above the float range, integers of thousands of digits and deeply nested JSON text.

#### Scenario: Huge integers
- **WHEN** `to_float`, `to_decimal`, `to_string` or `to_enum` receives an integer of 5000 digits, or `to_float` receives `10**400`
- **THEN** `TypeCastError` is raised, with no `ValueError` or `OverflowError`

#### Scenario: Huge integer text
- **WHEN** `to_integer` receives a text of 5000 digits
- **THEN** `TypeCastError` is raised
