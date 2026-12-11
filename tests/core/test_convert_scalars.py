from decimal import Decimal

import pytest

from nexora.core import Convert
from nexora.errors import TypeCastError


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (7, "7"),
        (1.5, "1.5"),
        (Decimal("1.10"), "1.10"),
        ("abc", "abc"),
        (True, "true"),
        (False, "false"),
    ],
)
def test_converts_to_string(value: object, expected: str) -> None:
    assert Convert.to_string(value) == expected


@pytest.mark.parametrize("value", [[1, 2], None, object()])
def test_rejects_a_value_that_is_not_text_like(value: object) -> None:
    with pytest.raises(TypeCastError):
        Convert.to_string(value)


@pytest.mark.parametrize(
    ("value", "expected"),
    [(12, 12), (3.0, 3), (" 12 ", 12), ("-5", -5)],
)
def test_converts_to_integer(value: object, expected: int) -> None:
    result = Convert.to_integer(value)

    assert result == expected
    assert type(result) is int


@pytest.mark.parametrize("value", [True, False, 3.5, "abc", "", "1.5", None, [1]])
def test_rejects_a_value_that_is_not_an_integer(value: object) -> None:
    with pytest.raises(TypeCastError):
        Convert.to_integer(value)


@pytest.mark.parametrize(
    ("value", "expected"), [(2, 2.0), (2.5, 2.5), (" 2.5 ", 2.5), ("-1", -1.0)]
)
def test_converts_to_float(value: object, expected: float) -> None:
    result = Convert.to_float(value)

    assert result == expected
    assert type(result) is float


@pytest.mark.parametrize("value", [True, "abc", "", None, [1]])
def test_rejects_a_value_that_is_not_a_number(value: object) -> None:
    with pytest.raises(TypeCastError):
        Convert.to_float(value)


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (" 1.10 ", Decimal("1.10")),
        (5, Decimal(5)),
        (0.1, Decimal("0.1")),
    ],
)
def test_converts_to_decimal(value: object, expected: Decimal) -> None:
    result = Convert.to_decimal(value)

    assert result == expected
    assert str(result) == str(expected)


@pytest.mark.parametrize("value", [True, "abc", "", None, [1]])
def test_rejects_a_value_that_is_not_a_decimal(value: object) -> None:
    with pytest.raises(TypeCastError):
        Convert.to_decimal(value)


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (True, True),
        (False, False),
        (1, True),
        (0, False),
        (" Yes ", True),
        ("on", True),
        ("TRUE", True),
        ("1", True),
        ("OFF", False),
        ("no", False),
        ("0", False),
        ("false", False),
    ],
)
def test_converts_to_boolean(value: object, expected: bool) -> None:
    assert Convert.to_boolean(value) is expected


@pytest.mark.parametrize("value", ["maybe", "", 2, -1, 1.0, None, [1]])
def test_rejects_a_value_that_is_not_a_boolean(value: object) -> None:
    with pytest.raises(TypeCastError):
        Convert.to_boolean(value)


@pytest.mark.parametrize(
    "value", ["nan", "inf", "-inf", "1e999", float("nan"), float("inf")]
)
def test_to_float_rejects_non_finite_and_huge_values(value: object) -> None:
    with pytest.raises(TypeCastError):
        Convert.to_float(value)


@pytest.mark.parametrize(
    "value",
    ["NaN", "sNaN", "Infinity", "-Infinity", float("nan"), float("inf")],
)
def test_to_decimal_rejects_non_finite_and_huge_values(value: object) -> None:
    with pytest.raises(TypeCastError):
        Convert.to_decimal(value)


@pytest.mark.parametrize("value", ["1_0", "\N{FULLWIDTH DIGIT NINE}", "+", "-"])
def test_to_integer_rejects_non_ascii_digit_text_and_huge_text(value: object) -> None:
    with pytest.raises(TypeCastError):
        Convert.to_integer(value)


def test_to_integer_accepts_signed_ascii_digits() -> None:
    assert Convert.to_integer(" -12 ") == -12
    assert Convert.to_integer("+7") == 7


def test_to_string_rejects_a_huge_integer() -> None:
    with pytest.raises(TypeCastError):
        Convert.to_string(10**5000)


def test_to_enum_rejects_a_huge_integer() -> None:
    import enum

    class Color(enum.Enum):
        RED = "red"

    with pytest.raises(TypeCastError):
        Convert.to_enum(10**5000, Color)


def test_to_float_rejects_an_integer_above_the_float_range() -> None:
    with pytest.raises(TypeCastError):
        Convert.to_float(10**400)


def test_to_decimal_rejects_a_huge_integer() -> None:
    with pytest.raises(TypeCastError):
        Convert.to_decimal(10**5000)


def test_to_integer_rejects_huge_text() -> None:
    with pytest.raises(TypeCastError):
        Convert.to_integer("1" * 5000)


def test_each_scalar_conversion_is_traced_without_the_value(
    caplog: pytest.LogCaptureFixture,
) -> None:
    import logging

    with caplog.at_level(logging.DEBUG):
        Convert.to_boolean("true")
        Convert.to_integer("424242")
        Convert.to_string("recognisable-value")

    messages = [record.getMessage() for record in caplog.records]
    assert messages == [
        "Converting to boolean",
        "Converting to integer",
        "Converting to string",
    ]
