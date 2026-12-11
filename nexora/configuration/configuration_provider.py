import logging
from collections.abc import Mapping
from typing import overload, override

from nexora.configuration.base_configuration_provider import (
    BaseConfigurationProvider,
)
from nexora.configuration.entry import Entry
from nexora.core import Convert
from nexora.cryptography import BaseCipher
from nexora.errors import (
    ConfigurationError,
    CryptographyError,
    NotFoundError,
    TypeCastError,
)

logger = logging.getLogger(__name__)


class ConfigurationProvider(BaseConfigurationProvider):
    """Typed read access to merged configuration entries.

    The provider keeps its own copy of the entries. Keys are looked up exactly as
    given. Values, secrets and encrypted texts are never logged nor included in
    errors; keys and source names are.

    Args:
        entries: The merged entries by key.
        cipher: The cipher used to decrypt secrets; without it no secret can be read.
    """

    def __init__(
        self, entries: Mapping[str, Entry], cipher: BaseCipher | None = None
    ) -> None:
        self._entries = dict(entries)
        self._cipher = cipher

    @overload
    def get_secret(self, key: str) -> str: ...

    @overload
    def get_secret[T](self, key: str, value_type: type[T]) -> T: ...

    @override
    def get_secret(self, key: str, value_type: type = str) -> object:
        """Decrypt a secret and return it in clear, converted to a type.

        The key is given to the cipher as context, so a secret encrypted for
        another key cannot be read here.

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
        logger.debug("Reading the secret %r", key)
        entry = self._find(key)
        if not entry.is_encrypted or not isinstance(entry.value, str):
            raise self._failure(f"The key {key!r} from {entry.source} is not a secret")
        if self._cipher is None:
            raise self._failure(
                f"The secret {key!r} from {entry.source} cannot be read: "
                "there is no cipher"
            )
        try:
            plain = self._cipher.decrypt(entry.value, entry.key)
        except CryptographyError:
            raise self._failure(
                f"The secret {key!r} from {entry.source} cannot be decrypted"
            ) from None
        return self._convert(entry, plain, value_type)

    @overload
    def get_value(self, key: str) -> str: ...

    @overload
    def get_value[T](self, key: str, value_type: type[T]) -> T: ...

    @override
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
        logger.debug("Reading the value %r", key)
        entry = self._find(key)
        return self._convert(entry, entry.value, value_type)

    def _convert(self, entry: Entry, value: object, value_type: type) -> object:
        try:
            return Convert.to(value, value_type)
        except TypeCastError:
            name = getattr(value_type, "__name__", None) or str(value_type)
            message = (
                f"The key {entry.key!r} from {entry.source} cannot be converted "
                f"to {name}"
            )
            logger.warning(message)
            raise TypeCastError(message) from None

    @staticmethod
    def _failure(message: str) -> ConfigurationError:
        logger.warning(message)
        return ConfigurationError(message)

    def _find(self, key: str) -> Entry:
        entry = self._entries.get(key)
        if entry is None:
            raise self._not_found(f"The configuration key {key!r} was not found")
        return entry

    @staticmethod
    def _not_found(message: str) -> NotFoundError:
        logger.warning(message)
        return NotFoundError(message)
