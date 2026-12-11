import time
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from uuid import UUID

import pytest

from nexora.core import IdentifierGenerator


@pytest.fixture(autouse=True)
def fresh_state() -> Iterator[None]:
    """Leave the shared state of the generator as it was found."""
    milliseconds = IdentifierGenerator._last_milliseconds
    counter = IdentifierGenerator._last_counter
    yield
    IdentifierGenerator._last_milliseconds = milliseconds
    IdentifierGenerator._last_counter = counter


def fix_time(monkeypatch: pytest.MonkeyPatch, milliseconds: list[int]) -> None:
    """Make ``time.time_ns`` report the given milliseconds, one per call."""
    values = iter(milliseconds)
    monkeypatch.setattr(time, "time_ns", lambda: next(values) * 1_000_000)


def test_the_version_and_the_variant() -> None:
    identifier = IdentifierGenerator.uuid7()

    assert isinstance(identifier, UUID)
    assert identifier.version == 7
    assert identifier.variant == "specified in RFC 4122"


def test_the_leading_bits_are_the_time_in_milliseconds(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    IdentifierGenerator._last_milliseconds = 0
    fix_time(monkeypatch, [1_700_000_000_123])

    identifier = IdentifierGenerator.uuid7()

    assert identifier.int >> 80 == 1_700_000_000_123


def test_the_time_is_the_current_one() -> None:
    before = time.time_ns() // 1_000_000

    identifier = IdentifierGenerator.uuid7()

    after = time.time_ns() // 1_000_000
    assert before <= identifier.int >> 80 <= after + 1


def test_the_same_millisecond_gives_increasing_identifiers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    IdentifierGenerator._last_milliseconds = 0
    fix_time(monkeypatch, [5_000] * 50)

    identifiers = [IdentifierGenerator.uuid7() for _ in range(50)]

    assert identifiers == sorted(identifiers)
    assert len(set(identifiers)) == 50


def test_the_counter_overflow_advances_the_millisecond(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    IdentifierGenerator._last_milliseconds = 5_000
    IdentifierGenerator._last_counter = 4_095
    fix_time(monkeypatch, [5_000, 5_000])

    first = IdentifierGenerator.uuid7()
    second = IdentifierGenerator.uuid7()

    assert first.int >> 80 == 5_001
    assert (first.int >> 64) & 0xFFF == 0
    assert first < second


def test_a_clock_going_backwards_keeps_the_order(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    IdentifierGenerator._last_milliseconds = 0
    fix_time(monkeypatch, [9_000, 8_000, 7_000])

    identifiers = [IdentifierGenerator.uuid7() for _ in range(3)]

    assert identifiers == sorted(identifiers)
    assert len(set(identifiers)) == 3


def test_the_identifiers_of_several_threads_are_unique() -> None:
    with ThreadPoolExecutor(max_workers=8) as pool:
        batches = list(
            pool.map(
                lambda _: [IdentifierGenerator.uuid7() for _ in range(1_250)],
                range(8),
            )
        )

    flat = [identifier for batch in batches for identifier in batch]
    assert len(set(flat)) == 10_000


def test_sorting_gives_the_order_of_creation() -> None:
    created = [IdentifierGenerator.uuid7() for _ in range(5_000)]

    assert sorted(created) == created
    assert sorted(str(identifier) for identifier in created) == [
        str(identifier) for identifier in created
    ]


def test_it_needs_no_instance() -> None:
    assert IdentifierGenerator.uuid7() != IdentifierGenerator.uuid7()
