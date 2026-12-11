from dataclasses import dataclass
from datetime import timedelta

from nexora.errors import ConfigurationError


@dataclass(frozen=True)
class InMemoryCacheOptions:
    """Options of the in-memory cache.

    The options are validated when they are created, so an invalid set of options
    cannot exist.

    Attributes:
        max_items: The maximum number of live elements, at least 1.
        default_ttl: The time to live of the elements added without their own,
            a positive duration.
        cleanup_interval: The interval of the background cleanup of expired
            elements, a positive duration.

    Raises:
        ConfigurationError: If the maximum is below 1 or a duration is not
            positive.
    """

    max_items: int
    default_ttl: timedelta
    cleanup_interval: timedelta

    def __post_init__(self) -> None:
        if self.max_items < 1:
            raise ConfigurationError(
                f"The maximum number of live elements must be at least 1: "
                f"max_items={self.max_items}"
            )
        if self.default_ttl <= timedelta(0):
            raise ConfigurationError(
                f"The default time to live must be positive: "
                f"default_ttl={self.default_ttl}"
            )
        if self.cleanup_interval <= timedelta(0):
            raise ConfigurationError(
                f"The cleanup interval must be positive: "
                f"cleanup_interval={self.cleanup_interval}"
            )
