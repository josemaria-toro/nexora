from abc import ABC, abstractmethod

from nexora.configuration.entry import Entry


class BaseSource(ABC):
    """Contract of a place configuration is loaded from.

    It has no implementation: the builder depends on this type and a concrete
    source implements it. Neither the name nor the errors of a source include
    configuration values.
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """Human-readable name used in error messages and logs."""

    @abstractmethod
    async def load(self) -> list[Entry]:
        """Load the entries of the source with normalised keys.

        Returns:
            The entries, in the order they were found.

        Raises:
            ConfigurationError: If the source cannot be read.
        """
