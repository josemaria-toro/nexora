from dataclasses import FrozenInstanceError
from datetime import timedelta

import pytest

from nexora.configuration import ConfigurationBuilder
from nexora.errors import ConfigurationError
from nexora.oauth import SessionOptions, SessionStatus


def test_the_defaults_are_valid() -> None:
    options = SessionOptions()

    assert options.idle_timeout == timedelta(minutes=30)
    assert options.absolute_timeout == timedelta(hours=8)
    assert options.cookie_name == "__Host-session"
    assert options.cookie_secure is True
    assert options.cookie_same_site == "lax"


@pytest.mark.parametrize(
    "field",
    [
        "idle_timeout",
        "absolute_timeout",
        "login_timeout",
        "refresh_window",
        "activity_interval",
    ],
)
@pytest.mark.parametrize("value", [timedelta(0), timedelta(seconds=-1)])
def test_a_duration_that_is_not_positive_is_rejected(
    field: str, value: timedelta
) -> None:
    with pytest.raises(ConfigurationError):
        SessionOptions(**{field: value})  # type: ignore[arg-type]


def test_the_idle_timeout_cannot_be_longer_than_the_absolute_one() -> None:
    with pytest.raises(ConfigurationError):
        SessionOptions(
            idle_timeout=timedelta(hours=2), absolute_timeout=timedelta(hours=1)
        )


def test_the_cookie_must_have_a_name_and_a_valid_same_site() -> None:
    with pytest.raises(ConfigurationError):
        SessionOptions(cookie_name="")
    with pytest.raises(ConfigurationError):
        SessionOptions(cookie_same_site="none")  # type: ignore[arg-type]


def test_it_is_immutable() -> None:
    with pytest.raises(FrozenInstanceError):
        SessionOptions().cookie_name = "other"  # type: ignore[misc]


async def test_it_reads_the_keys_of_the_configuration_and_defaults_the_rest() -> None:
    provider = (
        await ConfigurationBuilder(
            {
                "APP_OAUTH__SESSION__IDLE_TIMEOUT_SECONDS": "600",
                "APP_OAUTH__SESSION__COOKIE_NAME": "sid",
                "APP_OAUTH__SESSION__COOKIE_SECURE": "false",
                "APP_OAUTH__SESSION__COOKIE_SAME_SITE": "Strict",
            }
        )
        .add_environment_variables("APP_")
        .build()
    )

    options = SessionOptions.from_configuration(provider)

    assert options.idle_timeout == timedelta(seconds=600)
    assert options.cookie_name == "sid"
    assert options.cookie_secure is False
    assert options.cookie_same_site == "strict"
    assert options.absolute_timeout == SessionOptions().absolute_timeout


async def test_values_read_from_the_configuration_are_validated() -> None:
    provider = (
        await ConfigurationBuilder({"APP_OAUTH__SESSION__IDLE_TIMEOUT_SECONDS": "0"})
        .add_environment_variables("APP_")
        .build()
    )

    with pytest.raises(ConfigurationError):
        SessionOptions.from_configuration(provider)


def test_the_statuses_are_the_values_of_the_table() -> None:
    assert {status.value for status in SessionStatus} == {
        "PENDING",
        "ACTIVE",
        "INVALIDATED",
    }
