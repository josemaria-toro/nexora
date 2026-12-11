import logging
import os
from collections.abc import Mapping
from typing import Self

from sqlalchemy.ext.asyncio import AsyncSession

from nexora.configuration.base_configuration_provider import (
    BaseConfigurationProvider,
)
from nexora.configuration.base_source import BaseSource
from nexora.configuration.configuration_provider import (
    ConfigurationProvider,
)
from nexora.configuration.database.database_source import DatabaseSource
from nexora.configuration.entry import Entry
from nexora.configuration.environment_variables.environment_variables_source import (
    MASTER_KEY_VARIABLE,
    EnvironmentVariablesSource,
)
from nexora.configuration.json_file.json_file_source import JsonFileSource
from nexora.cryptography import (
    Aes256GcmCipher,
    Aes256GcmCipherOptions,
    BaseCipher,
)
from nexora.errors import ConfigurationError

logger = logging.getLogger(__name__)


class ConfigurationBuilder:
    """Build a configuration provider from several sources.

    When a key is defined by more than one source, the database overrides the JSON
    files and these override the environment variables, whatever the order of the
    calls. Among sources of the same kind the one added last prevails. Values, file
    contents and the master key are never logged nor included in errors.

    Args:
        environ: The environment variables; the process environment by default.
        cipher: The cipher that decrypts secrets. When it is not given and the
            environment holds a non-empty ``CONFIG_SECRET_KEY``, an AES-256-GCM
            cipher is created with that key.
    """

    def __init__(
        self,
        environ: Mapping[str, str] | None = None,
        cipher: BaseCipher | None = None,
    ) -> None:
        self._environ: Mapping[str, str] = os.environ if environ is None else environ
        self._cipher = cipher
        self._environment_sources: list[BaseSource] = []
        self._json_sources: list[BaseSource] = []
        self._database_sources: list[BaseSource] = []

    def add_database(self, session: AsyncSession) -> Self:
        """Add the table ``settings`` of a database.

        The session belongs to the caller: building only reads through it, and does
        not commit nor close it.

        Args:
            session: The database session.

        Returns:
            The builder.
        """
        logger.debug("Adding the database source")
        self._database_sources.append(DatabaseSource(session))
        return self

    def add_environment_variables(self, prefix: str) -> Self:
        """Add the environment variables that start with a prefix.

        Args:
            prefix: Only variables starting with it are loaded; it is removed from
                the key. ``__`` separates sections and ``_`` separates words.

        Returns:
            The builder.

        Raises:
            ConfigurationError: If the prefix is empty.
        """
        logger.debug("Adding the environment variables source")
        self._environment_sources.append(
            EnvironmentVariablesSource(prefix, self._environ)
        )
        return self

    def add_json_file(
        self, file_name: str, is_optional: bool = False, is_secret: bool = False
    ) -> Self:
        """Add a JSON file.

        Args:
            file_name: The full name of the file.
            is_optional: Whether a missing file is ignored instead of failing.
            is_secret: Whether the values of the file are encrypted.

        Returns:
            The builder.
        """
        logger.debug(
            "Adding a JSON file source: optional=%s secret=%s", is_optional, is_secret
        )
        self._json_sources.append(JsonFileSource(file_name, is_optional, is_secret))
        return self

    async def build(self) -> BaseConfigurationProvider:
        """Load the sources and merge them.

        Returns:
            The configuration provider.

        Raises:
            ConfigurationError: If a source cannot be loaded, defines the same
                normalised key twice, the master key of the environment is not
                valid, or there are encrypted entries and no cipher.
        """
        cipher = self._resolve_cipher()
        merged: dict[str, Entry] = {}
        for source in (
            *self._environment_sources,
            *self._json_sources,
            *self._database_sources,
        ):
            for entry in await self._load(source):
                merged[entry.key] = entry
        if cipher is None:
            self._require_no_encrypted(merged)
        logger.debug("Built a configuration with %d keys", len(merged))
        return ConfigurationProvider(merged, cipher)

    async def _load(self, source: BaseSource) -> list[Entry]:
        try:
            entries = await source.load()
        except ConfigurationError:
            raise
        except Exception:
            message = f"The configuration cannot be loaded from the {source.name}"
            logger.warning(message)
            raise ConfigurationError(message) from None
        seen: set[str] = set()
        for entry in entries:
            if entry.key in seen:
                message = (
                    f"The {source.name} defines the key {entry.key!r} more than once"
                )
                logger.warning(message)
                raise ConfigurationError(message)
            seen.add(entry.key)
        return entries

    @staticmethod
    def _require_no_encrypted(merged: Mapping[str, Entry]) -> None:
        keys = sorted(key for key, entry in merged.items() if entry.is_encrypted)
        if keys:
            message = (
                "The configuration has encrypted entries but there is no cipher "
                f"(set CONFIG_SECRET_KEY or give a cipher): {', '.join(keys)}"
            )
            logger.warning(message)
            raise ConfigurationError(message)

    def _resolve_cipher(self) -> BaseCipher | None:
        if self._cipher is not None:
            return self._cipher
        master_key = self._environ.get(MASTER_KEY_VARIABLE)
        if not master_key:
            logger.debug("There is no cipher for the secrets")
            return None
        return Aes256GcmCipher(Aes256GcmCipherOptions(master_key=master_key))
