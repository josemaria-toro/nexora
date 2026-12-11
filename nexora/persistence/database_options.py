from dataclasses import dataclass, field

from sqlalchemy.engine import make_url

from nexora.errors import ConfigurationError


@dataclass(frozen=True)
class DatabaseOptions:
    """Options of the database.

    The options are validated when they are created, so an invalid set of options
    cannot exist. The connection string is a secret: it is excluded from the
    textual representation, and no error message repeats it.

    Attributes:
        connection_string: The URL of the database, which must use an asynchronous
            driver, for example ``postgresql+asyncpg://user:password@host/name``.

    Raises:
        ConfigurationError: If the connection string is empty, is not a database
            URL, names a driver that cannot be loaded, or the driver is not
            asynchronous.
    """

    connection_string: str = field(repr=False)

    def __post_init__(self) -> None:
        if not self.connection_string:
            raise ConfigurationError("The connection string cannot be empty")
        try:
            is_async = make_url(self.connection_string).get_dialect().is_async
        except Exception:  # the messages of SQLAlchemy can repeat the URL
            raise ConfigurationError("The connection string is not valid") from None
        if not is_async:
            raise ConfigurationError(
                "The connection string must use an asynchronous driver"
            )
