import dataclasses

import pytest

from nexora.persistence import Page


def test_the_pages_are_the_total_divided_by_the_size_rounded_up() -> None:
    assert Page([], 1, 10, 25).total_pages == 3
    assert Page([], 1, 10, 30).total_pages == 3
    assert Page([], 1, 10, 1).total_pages == 1


def test_without_rows_there_are_no_pages_and_no_next() -> None:
    page: Page[str] = Page([], 1, 10, 0)

    assert page.total_pages == 0
    assert page.has_next is False


@pytest.mark.parametrize(
    ("number", "expected"), [(1, True), (2, True), (3, False), (4, False)]
)
def test_there_is_a_next_page_only_before_the_last(number: int, expected: bool) -> None:
    assert Page([], number, 10, 25).has_next is expected


def test_it_is_immutable() -> None:
    page = Page(["a"], 1, 10, 1)

    with pytest.raises(dataclasses.FrozenInstanceError):
        page.total = 2  # type: ignore[misc]
