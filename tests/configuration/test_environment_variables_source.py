import logging

import pytest

from nexora.configuration import BaseSource, EnvironmentVariablesSource
from nexora.errors import ConfigurationError


def test_it_honours_the_contract() -> None:
    source = EnvironmentVariablesSource("APP__", {})

    assert isinstance(source, BaseSource)
    assert source.name == "environment variables with prefix 'APP__'"


async def test_prefixed_variables_become_normalised_entries() -> None:
    source = EnvironmentVariablesSource(
        "APP__", {"APP__SESSION__IDLE_TIME": "30", "OTHER": "1", "app__x": "2"}
    )

    entries = await source.load()

    assert [(e.key, e.value, e.is_encrypted) for e in entries] == [
        ("session:idleTime", "30", False)
    ]
    assert entries[0].source == source.name


async def test_the_master_key_is_never_loaded() -> None:
    source = EnvironmentVariablesSource(
        "CONFIG", {"CONFIG_SECRET_KEY": "k", "CONFIG_MODE": "fast"}
    )

    assert [e.key for e in await source.load()] == ["mode"]


async def test_a_variable_that_is_only_the_prefix_is_skipped() -> None:
    source = EnvironmentVariablesSource("APP__", {"APP__": "x", "APP____": "y"})

    assert await source.load() == []


def test_an_empty_prefix_is_an_error() -> None:
    with pytest.raises(ConfigurationError, match="prefix cannot be empty"):
        EnvironmentVariablesSource("", {})


async def test_a_name_that_cannot_be_normalised_names_the_variable_not_the_value(
    caplog: pytest.LogCaptureFixture,
) -> None:
    source = EnvironmentVariablesSource("APP__", {"APP__A____B": "recognisable-value"})

    with caplog.at_level(logging.DEBUG), pytest.raises(ConfigurationError) as caught:
        await source.load()

    assert "APP__A____B" in str(caught.value)
    assert "recognisable-value" not in str(caught.value)
    assert "recognisable-value" not in caplog.text
    assert caught.value.__cause__ is None


async def test_loading_is_logged_without_values(
    caplog: pytest.LogCaptureFixture,
) -> None:
    source = EnvironmentVariablesSource("APP__", {"APP__A": "recognisable-value"})

    with caplog.at_level(logging.DEBUG):
        await source.load()

    assert "1 entries" in caplog.text
    assert "recognisable-value" not in caplog.text


async def test_the_prefix_must_end_on_a_name_boundary() -> None:
    source = EnvironmentVariablesSource(
        "APP",
        {
            "APP_MODE": "1",
            "APP__SESSION__TTL": "2",
            "APPDATA": "3",
            "APPLICATION_X": "4",
            "_APP_X": "5",
            "APP": "6",
        },
    )

    assert sorted(e.key for e in await source.load()) == ["mode", "session:ttl"]


async def test_an_unrelated_variable_does_not_abort_the_load() -> None:
    source = EnvironmentVariablesSource("APP", {"APP__": "x", "APPLE__": "y"})

    assert await source.load() == []
