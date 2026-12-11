from enum import Enum

import pytest

from nexora.core import Convert
from nexora.errors import TypeCastError


class Color(Enum):
    """Enumeration defined only for the tests."""

    RED = 1
    BLUE = 2


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("RED", Color.RED),
        ("2", Color.BLUE),
        (" BLUE ", Color.BLUE),
        (1, Color.RED),
    ],
)
def test_converts_to_an_enumeration_by_name_or_value(
    value: object, expected: Color
) -> None:
    assert Convert.to_enum(value, Color) is expected


@pytest.mark.parametrize("value", ["GREEN", "red", "3", "", None])
def test_rejects_a_value_that_is_not_a_member(value: object) -> None:
    with pytest.raises(TypeCastError):
        Convert.to_enum(value, Color)


@pytest.mark.parametrize("value", [[1, 2], "[1, 2]", "1, 2", " 1,2 "])
def test_converts_the_supported_forms_of_a_list(value: object) -> None:
    assert Convert.to_list(value, int) == [1, 2]


def test_the_item_type_is_text_by_default() -> None:
    assert Convert.to_list("a, b") == ["a", "b"]


@pytest.mark.parametrize("value", ["", "   ", []])
def test_an_empty_value_is_an_empty_list(value: object) -> None:
    assert Convert.to_list(value) == []


def test_a_list_is_copied_not_returned() -> None:
    original = ["a"]

    result = Convert.to_list(original)

    assert result == original
    assert result is not original


def test_converts_every_item_to_the_item_type() -> None:
    assert Convert.to_list('["RED", "2"]', Color) == [Color.RED, Color.BLUE]


@pytest.mark.parametrize(
    "value",
    [5, None, {"a": 1}, "[1,", "[1, 2"],
)
def test_rejects_a_value_that_is_not_a_list(value: object) -> None:
    with pytest.raises(TypeCastError):
        Convert.to_list(value)


def test_rejects_an_item_that_cannot_be_converted() -> None:
    with pytest.raises(TypeCastError):
        Convert.to_list("1, x", int)


@pytest.mark.parametrize("item_type", [list, list[int]])
def test_rejects_nested_lists(item_type: object) -> None:
    with pytest.raises(TypeCastError, match="Nested"):
        Convert.to_list("1, 2", item_type)  # type: ignore[call-overload]


def test_to_list_rejects_deeply_nested_json() -> None:
    with pytest.raises(TypeCastError):
        Convert.to_list("[" * 100000)
