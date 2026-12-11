import logging
from collections.abc import Mapping
from typing import override

from nexora.configuration.base_source import BaseSource
from nexora.configuration.entry import Entry
from nexora.configuration.key_normalizer import KeyNormalizer
from nexora.errors import ConfigurationError

logger = logging.getLogger(__name__)

MASTER_KEY_VARIABLE = "CONFIG_SECRET_KEY"
_SECTION_SEPARATOR = "__"


class EnvironmentVariablesSource(BaseSource):
    """Load the environment variables that start with a prefix.

    The prefix is removed, ``__`` separates sections and a single ``_`` separates
    words, so ``APP__SESSION__IDLE_TIME`` becomes ``session:idleTime`` for the
    prefix ``APP__``. Values are never secret and ``CONFIG_SECRET_KEY`` is never
    loaded.

    Args:
        prefix: Only variables whose name starts with it (case sensitive) and
            continues with ``_`` (or whose prefix ends with ``_``) are loaded.
        environ: The environment variables.

    Raises:
        ConfigurationError: If the prefix is empty.
    """

    def __init__(self, prefix: str, environ: Mapping[str, str]) -> None:
        if not prefix:
            raise ConfigurationError("The environment variables prefix cannot be empty")
        self._prefix = prefix
        self._environ = environ

    @property
    @override
    def name(self) -> str:
        """Human-readable name of the source."""
        return f"environment variables with prefix {self._prefix!r}"

    @override
    async def load(self) -> list[Entry]:
        """Load the variables with the prefix.

        Returns:
            One non-encrypted entry per variable.

        Raises:
            ConfigurationError: If a variable name cannot be normalised.
        """
        entries: list[Entry] = []
        for variable, value in self._environ.items():
            if variable == MASTER_KEY_VARIABLE or not self._belongs(variable):
                continue
            remainder = variable[len(self._prefix) :].lstrip("_")
            if not remainder:
                continue
            try:
                key = KeyNormalizer.normalize_segments(
                    remainder.split(_SECTION_SEPARATOR)
                )
            except ConfigurationError:
                message = f"Invalid configuration key in the variable {variable!r}"
                logger.warning(message)
                raise ConfigurationError(message) from None
            entries.append(Entry(key, value, False, self.name))
        logger.debug("Loaded %d entries from the %s", len(entries), self.name)
        return entries

    def _belongs(self, variable: str) -> bool:
        if not variable.startswith(self._prefix):
            return False
        return self._prefix.endswith("_") or variable[len(self._prefix) :].startswith(
            "_"
        )
