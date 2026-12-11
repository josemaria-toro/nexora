from abc import ABC, abstractmethod
from datetime import timedelta


class BaseCache(ABC):
    """Contract of an asynchronous key-value cache.

    It has no implementation: applications depend on this type and a concrete
    cache implements it. Keys are texts and must not contain secrets, because
    implementations may log them. Values are never logged.
    """

    @abstractmethod
    async def add(self, key: str, value: object, ttl: timedelta | None = None) -> None:
        """Add an element under a unique key.

        Args:
            key: The unique key of the element.
            value: The element to store.
            ttl: The time to live of the element, a positive duration. When it is
                ``None`` the default time to live of the cache is used.

        Raises:
            ConflictError: If the key already holds an element that has not
                expired.
            OverflowError: If no more live elements fit in the cache.
            ValueError: If the time to live is not positive.
        """

    @abstractmethod
    async def get[T](self, key: str, expected_type: type[T]) -> T:
        """Get the element stored under a key.

        The element returned is the same object that was stored.

        Args:
            key: The key of the element.
            expected_type: The runtime class the element must be an instance of.
                Parametrised generics such as ``list[int]`` are not supported.

        Returns:
            The element, typed as the expected type.

        Raises:
            NotFoundError: If the key does not exist or its element has expired.
            TypeCastError: If the element is not an instance of the expected type.
        """

    @abstractmethod
    async def remove(self, key: str) -> None:
        """Remove the element stored under a key.

        Args:
            key: The key of the element.

        Raises:
            NotFoundError: If the key does not exist or its element has expired.
        """

    @abstractmethod
    async def set(self, key: str, value: object, ttl: timedelta | None = None) -> None:
        """Store an element under a key, replacing the one it already holds.

        Unlike ``add`` it never fails because the key exists, so a value can be
        refreshed in a single operation.

        Args:
            key: The key of the element.
            value: The element to store.
            ttl: The time to live of the element, a positive duration. When it is
                ``None`` the default time to live of the cache is used.

        Raises:
            OverflowError: If the key holds no live element and no more live
                elements fit in the cache. The existing element is kept.
            ValueError: If the time to live is not positive. The existing element
                is kept.
        """
