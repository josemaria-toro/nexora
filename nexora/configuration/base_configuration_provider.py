from abc import ABC, abstractmethod
from typing import overload


class BaseConfigurationProvider(ABC):
    """Contract of the typed read access to the configuration.

    It has no implementation: applications depend on this type and a concrete
    provider implements it. Keys are looked up exactly as given. Implementations
    never log nor include in errors a value, a secret or an encrypted text.
    """

    @overload
    def get_secret(self, key: str) -> str: ...

    @overload
    def get_secret[T](self, key: str, value_type: type[T]) -> T: ...

    @abstractmethod
    def get_secret(self, key: str, value_type: type = str) -> object:
        """Decrypt a secret and return it in clear, converted to a type.

        Args:
            key: The key of a value marked as encrypted.
            value_type: The requested type, text by default.

        Returns:
            The decrypted value converted to the requested type.

        Raises:
            NotFoundError: If the key does not exist.
            ConfigurationError: If the key is not marked as encrypted, there is
                no cipher, or the value cannot be decrypted.
            TypeCastError: If the decrypted value cannot be converted.
        """

    @overload
    def get_value(self, key: str) -> str: ...

    @overload
    def get_value[T](self, key: str, value_type: type[T]) -> T: ...

    @abstractmethod
    def get_value(self, key: str, value_type: type = str) -> object:
        """Return the value of a key converted to a type, without decrypting it.

        Args:
            key: The key of the value.
            value_type: The requested type, text by default.

        Returns:
            The value converted to the requested type.

        Raises:
            NotFoundError: If the key does not exist.
            TypeCastError: If the value cannot be converted.
        """
