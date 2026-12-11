import logging
from dataclasses import dataclass
from typing import Self

from nexora.configuration import BaseConfigurationProvider
from nexora.errors import ConfigurationError, NotFoundError

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class OAuthRouterOptions:
    """Settings of the OAuth router.

    Args:
        prefix: The prefix of the routes; it starts with ``/`` and does not end
            with it.
        behind_proxy: Whether the service is behind a proxy that sets the
            ``X-Forwarded-For`` header. Set it only when the proxy overwrites the
            header, because otherwise a client can choose its own address.

    Raises:
        ConfigurationError: If the prefix is not valid.
    """

    prefix: str = "/api/v1/oauth"
    behind_proxy: bool = False

    def __post_init__(self) -> None:
        if not self.prefix.startswith("/") or self.prefix.endswith("/"):
            raise ConfigurationError(
                "The route prefix must start with / and must not end with it"
            )

    @classmethod
    def from_configuration(cls, provider: BaseConfigurationProvider) -> Self:
        """Read the options from the keys ``oauth:router:*`` of a provider.

        The keys are ``prefix`` and ``behindProxy``; a key that is missing keeps
        its default.

        Args:
            provider: The configuration provider.

        Returns:
            The options.

        Raises:
            ConfigurationError: If the resulting options are not valid.
        """
        logger.debug("Reading the OAuth router options")
        defaults = cls()
        try:
            prefix = provider.get_value("oauth:router:prefix")
        except NotFoundError:
            logger.warning("Using the default: key=oauth:router:prefix")
            prefix = defaults.prefix
        try:
            behind_proxy = provider.get_value("oauth:router:behindProxy", bool)
        except NotFoundError:
            logger.warning("Using the default: key=oauth:router:behindProxy")
            behind_proxy = defaults.behind_proxy
        return cls(prefix=prefix, behind_proxy=behind_proxy)
