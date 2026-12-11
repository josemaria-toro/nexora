import logging
from dataclasses import dataclass
from datetime import timedelta
from typing import Self
from urllib.parse import urlparse

from nexora.configuration import BaseConfigurationProvider
from nexora.errors import ConfigurationError, NotFoundError

logger = logging.getLogger(__name__)


def _is_secure(url: str, allow_local_http: bool) -> bool:
    parsed = urlparse(url)
    if not parsed.hostname:
        return False
    if parsed.scheme == "https":
        return True
    return (
        allow_local_http and parsed.scheme == "http" and parsed.hostname == "localhost"
    )


@dataclass(frozen=True)
class EntraIdOptions:
    """Options of the EntraID client.

    Args:
        redirect_uri: The URL EntraID sends the user back to, registered in the
            application of the identity provider. It must be ``https`` (``http`` is
            accepted only for ``localhost``).
        authority: The base URL of the identity provider; it must be ``https``.
        request_timeout: The maximum time of every call to the identity provider.
        clock_skew: The tolerance of the clock when the identity token is checked.
        keys_cache_ttl: How long the signing keys of a tenant are kept.

    Raises:
        ConfigurationError: If the redirect URI or the authority is not valid or a
            duration is not positive.
    """

    redirect_uri: str
    authority: str = "https://login.microsoftonline.com"
    request_timeout: timedelta = timedelta(seconds=10)
    clock_skew: timedelta = timedelta(seconds=60)
    keys_cache_ttl: timedelta = timedelta(hours=1)

    def __post_init__(self) -> None:
        if not self.redirect_uri:
            raise ConfigurationError("The redirect URI is not set")
        if not _is_secure(self.redirect_uri, allow_local_http=True):
            raise ConfigurationError("The redirect URI must use https")
        if not _is_secure(self.authority, allow_local_http=False):
            raise ConfigurationError("The authority must use https")
        if any(
            duration <= timedelta(0)
            for duration in (self.request_timeout, self.clock_skew, self.keys_cache_ttl)
        ):
            raise ConfigurationError("The durations must be positive")

    @classmethod
    def from_configuration(cls, provider: BaseConfigurationProvider) -> Self:
        """Read the options from the keys ``oauth:entra:*`` of a provider.

        The keys are ``redirectUri`` (required), ``authority`` and, in seconds,
        ``requestTimeoutSeconds``, ``clockSkewSeconds`` and ``keysCacheTtlSeconds``.
        A missing key keeps its default.

        Args:
            provider: The configuration provider.

        Returns:
            The options.

        Raises:
            ConfigurationError: If the redirect URI is missing or an option is not
                valid.
        """
        logger.debug("Reading the Entra ID options")
        defaults = cls(redirect_uri="https://localhost")

        def seconds(name: str, default: timedelta) -> timedelta:
            try:
                return timedelta(
                    seconds=provider.get_value(f"oauth:entra:{name}Seconds", int)
                )
            except NotFoundError:
                logger.warning("Using the default: key=oauth:entra:%sSeconds", name)
                return default

        try:
            redirect_uri = provider.get_value("oauth:entra:redirectUri")
        except NotFoundError:
            logger.warning("The redirect URI is not configured")
            raise ConfigurationError("The redirect URI is not configured") from None
        try:
            authority = provider.get_value("oauth:entra:authority")
        except NotFoundError:
            logger.warning("Using the default: key=oauth:entra:authority")
            authority = defaults.authority
        return cls(
            redirect_uri=redirect_uri,
            authority=authority,
            request_timeout=seconds("requestTimeout", defaults.request_timeout),
            clock_skew=seconds("clockSkew", defaults.clock_skew),
            keys_cache_ttl=seconds("keysCacheTtl", defaults.keys_cache_ttl),
        )
