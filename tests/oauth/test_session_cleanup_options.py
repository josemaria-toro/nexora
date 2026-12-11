from datetime import timedelta

import pytest

from nexora.errors import ConfigurationError
from nexora.oauth import SessionCleanupOptions
from tests.fakes.fake_configuration_provider import FakeConfigurationProvider


def test_the_default_interval_is_five_minutes() -> None:
    assert SessionCleanupOptions().interval == timedelta(seconds=300)


@pytest.mark.parametrize("seconds", [0, -1])
def test_an_interval_that_is_not_positive_is_rejected(seconds: int) -> None:
    with pytest.raises(ConfigurationError):
        SessionCleanupOptions(interval=timedelta(seconds=seconds))


def test_the_interval_is_read_from_the_configuration() -> None:
    provider = FakeConfigurationProvider({"oauth:cleanup:intervalSeconds": "60"})

    options = SessionCleanupOptions.from_configuration(provider)

    assert options.interval == timedelta(seconds=60)


def test_the_default_applies_when_the_key_is_missing() -> None:
    options = SessionCleanupOptions.from_configuration(FakeConfigurationProvider())

    assert options == SessionCleanupOptions()


def test_an_invalid_configured_interval_is_rejected() -> None:
    provider = FakeConfigurationProvider({"oauth:cleanup:intervalSeconds": "0"})

    with pytest.raises(ConfigurationError):
        SessionCleanupOptions.from_configuration(provider)
