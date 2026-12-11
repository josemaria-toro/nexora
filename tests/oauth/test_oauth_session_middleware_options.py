import pytest

from nexora.errors import ConfigurationError
from nexora.oauth import OAuthSessionMiddlewareOptions
from tests.fakes.fake_configuration_provider import FakeConfigurationProvider


def test_the_default_exempts_the_router() -> None:
    assert OAuthSessionMiddlewareOptions().exempt_paths == ("/api/v1/oauth",)


@pytest.mark.parametrize("path", ["", "health", "/health/", "/"])
def test_an_invalid_path_is_rejected(path: str) -> None:
    with pytest.raises(ConfigurationError):
        OAuthSessionMiddlewareOptions(exempt_paths=(path,))


def test_the_paths_are_read_from_the_configuration() -> None:
    provider = FakeConfigurationProvider(
        {"oauth:middleware:exemptPaths": "/health, /docs,"}
    )

    options = OAuthSessionMiddlewareOptions.from_configuration(provider)

    assert options.exempt_paths == ("/health", "/docs")


def test_the_default_applies_when_the_key_is_missing() -> None:
    options = OAuthSessionMiddlewareOptions.from_configuration(
        FakeConfigurationProvider()
    )

    assert options == OAuthSessionMiddlewareOptions()


def test_an_invalid_configured_path_is_rejected() -> None:
    provider = FakeConfigurationProvider({"oauth:middleware:exemptPaths": "health"})

    with pytest.raises(ConfigurationError):
        OAuthSessionMiddlewareOptions.from_configuration(provider)
