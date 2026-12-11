import logging
from dataclasses import FrozenInstanceError
from datetime import timedelta

import pytest

from nexora.configuration import ConfigurationBuilder
from nexora.errors import ConfigurationError
from nexora.oauth import SessionOptions, SessionStatus
from tests.fakes.fake_configuration_provider import FakeConfigurationProvider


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


@pytest.mark.parametrize(
    ("idle", "interval"),
    [(30, 60), (30, 30), (60, 31), (60, 60)],
)
def test_the_activity_interval_cannot_exceed_half_the_idle_timeout(
    idle: int, interval: int
) -> None:
    with pytest.raises(ConfigurationError):
        SessionOptions(
            idle_timeout=timedelta(seconds=idle),
            activity_interval=timedelta(seconds=interval),
        )


def test_an_activity_interval_of_half_the_idle_timeout_is_accepted() -> None:
    options = SessionOptions(
        idle_timeout=timedelta(seconds=60), activity_interval=timedelta(seconds=30)
    )

    assert options.activity_interval == timedelta(seconds=30)


def test_the_cookie_must_have_a_name_and_a_valid_same_site() -> None:
    with pytest.raises(ConfigurationError):
        SessionOptions(cookie_name="")
    with pytest.raises(ConfigurationError):
        SessionOptions(cookie_same_site="none")  # type: ignore[arg-type]


@pytest.mark.parametrize("name", ["__Host-session", "__Secure-sid"])
def test_a_prefixed_cookie_name_requires_a_secure_cookie(name: str) -> None:
    with pytest.raises(ConfigurationError, match="cookie_secure") as error:
        SessionOptions(cookie_name=name, cookie_secure=False)

    assert name not in str(error.value)
    assert SessionOptions(cookie_name=name, cookie_secure=True).cookie_name == name


def test_the_default_name_is_rejected_when_the_cookie_is_not_secure() -> None:
    with pytest.raises(ConfigurationError):
        SessionOptions(cookie_secure=False)


def test_an_unprefixed_name_is_accepted_when_the_cookie_is_not_secure() -> None:
    options = SessionOptions(cookie_name="sid", cookie_secure=False)

    assert options.cookie_secure is False


async def test_the_configuration_rejects_a_prefixed_name_without_secure() -> None:
    provider = (
        await ConfigurationBuilder({"APP_OAUTH__SESSION__COOKIE_SECURE": "false"})
        .add_environment_variables("APP_")
        .build()
    )

    with pytest.raises(ConfigurationError, match="cookie_secure"):
        SessionOptions.from_configuration(provider)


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


def test_the_limit_of_pending_logins_defaults_to_a_safe_value() -> None:
    assert SessionOptions().max_pending_logins_per_address == 30


@pytest.mark.parametrize("value", [0, -1])
def test_a_limit_of_pending_logins_below_one_is_rejected(value: int) -> None:
    with pytest.raises(ConfigurationError):
        SessionOptions(max_pending_logins_per_address=value)


async def test_it_reads_the_limit_of_pending_logins_from_the_configuration() -> None:
    provider = (
        await ConfigurationBuilder(
            {"APP_OAUTH__SESSION__MAX_PENDING_LOGINS_PER_ADDRESS": "5"}
        )
        .add_environment_variables("APP_")
        .build()
    )

    options = SessionOptions.from_configuration(provider)

    assert options.max_pending_logins_per_address == 5


def test_a_missing_key_logs_a_warning_with_the_key_and_no_value(
    caplog: pytest.LogCaptureFixture,
) -> None:
    provider = FakeConfigurationProvider({"oauth:session:cookieName": "sid"})

    with caplog.at_level(logging.DEBUG, logger="nexora.oauth.options"):
        SessionOptions.from_configuration(provider)

    warnings = [r.getMessage() for r in caplog.records if r.levelno == logging.WARNING]
    assert "Using the default: key=oauth:session:idleTimeoutSeconds" in warnings
    assert not any("cookieName" in message for message in warnings)
    assert any(r.levelno == logging.DEBUG for r in caplog.records)
