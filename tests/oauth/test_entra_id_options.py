import dataclasses
from datetime import timedelta

import pytest

from nexora.errors import ConfigurationError
from nexora.oauth import EntraIdOptions
from tests.fakes.fake_configuration_provider import FakeConfigurationProvider

REDIRECT = "https://api.example.com/api/v1/oauth/callback"


def test_valid_options_have_defaults() -> None:
    options = EntraIdOptions(redirect_uri=REDIRECT)

    assert options.authority == "https://login.microsoftonline.com"
    assert options.request_timeout == timedelta(seconds=10)
    assert options.clock_skew == timedelta(seconds=60)
    assert options.keys_cache_ttl == timedelta(hours=1)


def test_http_is_accepted_only_for_a_local_redirect() -> None:
    assert EntraIdOptions(redirect_uri="http://localhost:8000/callback")
    with pytest.raises(ConfigurationError):
        EntraIdOptions(redirect_uri="http://api.example.com/callback")


@pytest.mark.parametrize(
    "redirect", ["", "callback", "ftp://example.com/x", "https://"]
)
def test_an_invalid_redirect_uri_is_rejected(redirect: str) -> None:
    with pytest.raises(ConfigurationError):
        EntraIdOptions(redirect_uri=redirect)


@pytest.mark.parametrize(
    "authority", ["", "http://login.example.com", "login.example.com"]
)
def test_an_insecure_authority_is_rejected(authority: str) -> None:
    with pytest.raises(ConfigurationError):
        EntraIdOptions(redirect_uri=REDIRECT, authority=authority)


@pytest.mark.parametrize("field", ["request_timeout", "clock_skew", "keys_cache_ttl"])
def test_a_duration_that_is_not_positive_is_rejected(field: str) -> None:
    with pytest.raises(ConfigurationError):
        EntraIdOptions(redirect_uri=REDIRECT, **{field: timedelta(0)})  # type: ignore[arg-type]


def test_it_is_immutable() -> None:
    with pytest.raises(dataclasses.FrozenInstanceError):
        EntraIdOptions(redirect_uri=REDIRECT).authority = "https://other.example.com"  # type: ignore[misc]


def test_it_reads_the_configuration_and_defaults_the_rest() -> None:
    provider = FakeConfigurationProvider(
        {
            "oauth:entra:redirectUri": REDIRECT,
            "oauth:entra:authority": "https://login.example.com",
            "oauth:entra:requestTimeoutSeconds": "5",
        }
    )

    options = EntraIdOptions.from_configuration(provider)

    assert options.redirect_uri == REDIRECT
    assert options.authority == "https://login.example.com"
    assert options.request_timeout == timedelta(seconds=5)
    assert options.clock_skew == timedelta(seconds=60)


def test_the_redirect_uri_is_required_in_the_configuration() -> None:
    with pytest.raises(ConfigurationError):
        EntraIdOptions.from_configuration(FakeConfigurationProvider())


def test_values_read_from_the_configuration_are_validated() -> None:
    provider = FakeConfigurationProvider(
        {
            "oauth:entra:redirectUri": "http://example.com",
        }
    )

    with pytest.raises(ConfigurationError):
        EntraIdOptions.from_configuration(provider)
