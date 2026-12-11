import dataclasses

import pytest

from nexora.configuration import Entry


def test_it_holds_its_data() -> None:
    entry = Entry("session:idleTime", "30", False, "environment")

    assert entry.key == "session:idleTime"
    assert entry.value == "30"
    assert entry.is_encrypted is False
    assert entry.source == "environment"


def test_it_cannot_be_modified() -> None:
    entry = Entry("a", "1", False, "source")

    with pytest.raises(dataclasses.FrozenInstanceError):
        entry.value = "2"  # type: ignore[misc]


def test_the_value_is_not_in_the_representation() -> None:
    entry = Entry("a:b", "recognisable-value", True, "source")

    assert "recognisable-value" not in repr(entry)
    assert "recognisable-value" not in str(entry)
