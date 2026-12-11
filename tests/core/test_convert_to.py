import logging
from decimal import Decimal
from enum import Enum

import pytest

from nexora.core import Convert
from nexora.errors import BaseError, TypeCastError

SENSITIVE = "s3cr3t-value"


class Color(Enum):
    """Enumeration defined only for the tests."""

    RED = 1
    BLUE = 2


def test_converts_to_every_supported_type() -> None:
    assert Convert.to("42", int) == 42
    assert Convert.to("1.5", float) == 1.5
    assert Convert.to("yes", bool) is True
    assert Convert.to(7, str) == "7"
    assert Convert.to("1.10", Decimal) == Decimal("1.10")
    assert Convert.to("RED", Color) is Color.RED


def test_converts_to_lists() -> None:
    assert Convert.to("1,2,3", list[int]) == [1, 2, 3]
    assert Convert.to(["1", "2"], list[int]) == [1, 2]
    assert Convert.to("a, b", list) == ["a", "b"]
    assert Convert.to("a, b", list[str]) == ["a", "b"]


def test_a_nested_list_type_is_rejected() -> None:
    with pytest.raises(TypeCastError, match="Nested"):
        Convert.to("1", list[list[int]])


@pytest.mark.parametrize("target", [dict, set, bytes, object, list | None])
def test_an_unsupported_type_raises_a_type_cast_error(target: object) -> None:
    with pytest.raises(TypeCastError, match="Unsupported type"):
        Convert.to("x", target)  # type: ignore[arg-type]


def test_every_failure_is_a_type_cast_error_caught_as_a_base_error() -> None:
    with pytest.raises(BaseError) as caught:
        Convert.to("abc", int)

    assert isinstance(caught.value, TypeCastError)
    assert caught.value.code == "type_cast"


@pytest.mark.parametrize("target", [int, float, bool, Decimal, Color, list[int], str])
def test_failures_do_not_expose_the_value(
    target: object, caplog: pytest.LogCaptureFixture
) -> None:
    value: object = [SENSITIVE] if target is str else SENSITIVE
    with caplog.at_level(logging.DEBUG), pytest.raises(TypeCastError) as caught:
        Convert.to(value, target)  # type: ignore[arg-type]

    assert SENSITIVE not in caught.value.message
    assert SENSITIVE not in caplog.text
    assert any(record.levelno == logging.WARNING for record in caplog.records)


def test_a_failure_in_a_list_item_does_not_expose_the_value(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.DEBUG), pytest.raises(TypeCastError) as caught:
        Convert.to(f"1, {SENSITIVE}", list[int])

    assert SENSITIVE not in caught.value.message
    assert SENSITIVE not in caplog.text


def test_a_conversion_leaves_a_debug_trace_of_the_requested_type(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.DEBUG):
        Convert.to("42", int)

    assert any("target=" in record.getMessage() for record in caplog.records)
