import dataclasses

import pytest

from nexora.errors import ConfigurationError
from nexora.persistence import DatabaseOptions

SECRET_URL = "postgresql+asyncpg://admin:topsecret@db.internal.example:5432/payroll"


def test_valid_options_keep_the_connection_string() -> None:
    options = DatabaseOptions(SECRET_URL)

    assert options.connection_string == SECRET_URL


def test_sqlite_with_an_asynchronous_driver_is_valid() -> None:
    assert DatabaseOptions("sqlite+aiosqlite://").connection_string


def test_the_options_cannot_be_modified() -> None:
    with pytest.raises(dataclasses.FrozenInstanceError):
        DatabaseOptions(SECRET_URL).connection_string = "x"  # type: ignore[misc]


def test_an_empty_connection_string_is_rejected() -> None:
    with pytest.raises(ConfigurationError):
        DatabaseOptions("")


@pytest.mark.parametrize("value", ["not a url", "://", "postgresql//no-colon"])
def test_a_text_that_is_not_a_database_url_is_rejected(value: str) -> None:
    with pytest.raises(ConfigurationError) as error:
        DatabaseOptions(value)

    assert value not in str(error.value)
    assert error.value.__cause__ is None


def test_a_synchronous_driver_is_rejected_without_the_connection_string() -> None:
    url = "sqlite+pysqlite://user:topsecret@host/payroll"

    with pytest.raises(ConfigurationError) as error:
        DatabaseOptions(url)

    assert "asynchronous" in str(error.value)
    assert "topsecret" not in str(error.value)


def test_an_unknown_driver_is_rejected_without_the_connection_string() -> None:
    url = "nosuchdb+driver://user:topsecret@host/payroll"

    with pytest.raises(ConfigurationError) as error:
        DatabaseOptions(url)

    assert "topsecret" not in str(error.value)
    assert error.value.__cause__ is None


def test_the_connection_string_is_not_in_the_representation() -> None:
    options = DatabaseOptions(SECRET_URL)

    for text in (repr(options), str(options)):
        assert "topsecret" not in text
        assert "payroll" not in text
        assert "db.internal.example" not in text


def test_the_pool_and_timeout_values_default_to_none() -> None:
    options = DatabaseOptions(SECRET_URL)

    assert options.pool_size is None
    assert options.max_overflow is None
    assert options.pool_timeout is None
    assert options.pool_recycle is None
    assert options.connect_timeout is None


def test_valid_pool_and_timeout_values_are_kept() -> None:
    options = DatabaseOptions(
        SECRET_URL,
        pool_size=20,
        max_overflow=0,
        pool_timeout=2.5,
        pool_recycle=1800,
        connect_timeout=3,
    )

    assert (options.pool_size, options.max_overflow) == (20, 0)
    assert (options.pool_timeout, options.pool_recycle) == (2.5, 1800)
    assert options.connect_timeout == 3


@pytest.mark.parametrize(
    "values",
    [
        {"pool_size": 0},
        {"pool_size": True},
        {"pool_size": 1.5},
        {"max_overflow": -1},
        {"pool_recycle": 0},
        {"pool_timeout": 0},
        {"pool_timeout": -1},
        {"pool_timeout": float("nan")},
        {"pool_timeout": float("inf")},
        {"connect_timeout": 0},
        {"connect_timeout": "5"},
        {"connect_timeout": True},
    ],
)
def test_invalid_pool_and_timeout_values_are_rejected(
    values: dict[str, object],
) -> None:
    with pytest.raises(ConfigurationError) as error:
        DatabaseOptions(SECRET_URL, **values)  # type: ignore[arg-type]

    assert "topsecret" not in str(error.value)
