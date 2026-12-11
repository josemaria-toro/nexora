from dataclasses import dataclass


@dataclass(frozen=True)
class InMemoryCacheEntry:
    """An element stored in the in-memory cache.

    Attributes:
        value: The stored element.
        expires_at: The instant, read from the clock of the cache, from which the
            element is expired.
    """

    value: object
    expires_at: float
