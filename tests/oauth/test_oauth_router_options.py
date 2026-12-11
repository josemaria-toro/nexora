import pytest

from nexora.errors import ConfigurationError
from nexora.oauth import OAuthErrorCode, OAuthRouterOptions
from tests.fakes.fake_configuration_provider import FakeConfigurationProvider


def test_the_defaults_are_valid() -> None:
    options = OAuthRouterOptions()

    assert options.prefix == "/api/v1/oauth"
    assert options.behind_proxy is False


@pytest.mark.parametrize("prefix", ["", "api", "/api/", "/"])
def test_an_invalid_prefix_is_rejected(prefix: str) -> None:
    with pytest.raises(ConfigurationError):
        OAuthRouterOptions(prefix=prefix)


def test_the_options_are_read_from_the_configuration() -> None:
    provider = FakeConfigurationProvider(
        {"oauth:router:prefix": "/auth", "oauth:router:behindProxy": "true"}
    )

    options = OAuthRouterOptions.from_configuration(provider)

    assert options == OAuthRouterOptions(prefix="/auth", behind_proxy=True)


def test_the_defaults_fill_the_missing_keys() -> None:
    options = OAuthRouterOptions.from_configuration(FakeConfigurationProvider())

    assert options == OAuthRouterOptions()


def test_an_invalid_configured_prefix_is_rejected() -> None:
    provider = FakeConfigurationProvider({"oauth:router:prefix": "auth"})

    with pytest.raises(ConfigurationError):
        OAuthRouterOptions.from_configuration(provider)


def test_the_error_codes_are_the_catalogue() -> None:
    assert {code.value for code in OAuthErrorCode} == {
        "ACCESS_DENIED",
        "IDP_UNAVAILABLE",
        "INTERNAL_ERROR",
        "INVALID_CLIENT",
        "INVALID_REDIRECT_URL",
        "INVALID_STATE",
        "INVALID_TOKEN",
        "TOKEN_EXCHANGE_FAILED",
        "TOO_MANY_LOGINS",
        "UNAUTHENTICATED",
    }
