import logging
from dataclasses import dataclass
from typing import Self

from nexora.configuration import BaseConfigurationProvider
from nexora.errors import ConfigurationError, NotFoundError

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class OAuthSessionMiddlewareOptions:
    """Settings of the session middleware.

    Args:
        exempt_paths: The paths that do not need a session, with everything below
            them. Each starts with ``/`` and does not end with it. The default is
            the prefix of the router, so an application that mounts the router
            under another prefix must change it.

    Raises:
        ConfigurationError: If a path is not valid.
    """

    exempt_paths: tuple[str, ...] = ("/api/v1/oauth",)

    def __post_init__(self) -> None:
        for path in self.exempt_paths:
            if not path.startswith("/") or path.endswith("/"):
                raise ConfigurationError(
                    "An exempt path must start with / and must not end with it"
                )

    @classmethod
    def from_configuration(cls, provider: BaseConfigurationProvider) -> Self:
        """Read the options from the key ``oauth:middleware:exemptPaths``.

        The paths are separated by commas. A key that is missing keeps the default.

        Args:
            provider: The configuration provider.

        Returns:
            The options.

        Raises:
            ConfigurationError: If a path is not valid.
        """
        logger.debug("Reading the session middleware options")
        try:
            text = provider.get_value("oauth:middleware:exemptPaths")
        except NotFoundError:
            logger.warning("Using the default: key=oauth:middleware:exemptPaths")
            return cls()
        return cls(tuple(item.strip() for item in text.split(",") if item.strip()))
