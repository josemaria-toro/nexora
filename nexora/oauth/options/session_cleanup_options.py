import logging
from dataclasses import dataclass
from datetime import timedelta
from typing import Self

from nexora.configuration import BaseConfigurationProvider
from nexora.errors import ConfigurationError, NotFoundError

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class SessionCleanupOptions:
    """Settings of the process that deletes expired and invalid sessions.

    Args:
        interval: The time between two passes, counted from the end of a pass.

    Raises:
        ConfigurationError: If the interval is not positive.
    """

    interval: timedelta = timedelta(seconds=300)

    def __post_init__(self) -> None:
        if self.interval <= timedelta(0):
            raise ConfigurationError("The cleanup interval must be positive")

    @classmethod
    def from_configuration(cls, provider: BaseConfigurationProvider) -> Self:
        """Read the interval from the key ``oauth:cleanup:intervalSeconds``.

        A key that is missing keeps the default.

        Args:
            provider: The configuration provider.

        Returns:
            The options.

        Raises:
            ConfigurationError: If the interval is not positive.
        """
        logger.debug("Reading the session cleanup options")
        try:
            seconds = provider.get_value("oauth:cleanup:intervalSeconds", int)
        except NotFoundError:
            logger.warning("Using the default: key=oauth:cleanup:intervalSeconds")
            return cls()
        return cls(interval=timedelta(seconds=seconds))
