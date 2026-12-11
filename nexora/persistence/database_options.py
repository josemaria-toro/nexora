import math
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
        pool_size: The number of connections kept in the pool, at least 1; the
            SQLAlchemy default when ``None``.
        max_overflow: The connections allowed above ``pool_size``, zero or more;
            the SQLAlchemy default when ``None``.
        pool_timeout: The seconds a request waits for a free connection, above
            zero; the SQLAlchemy default when ``None``.
        pool_recycle: The seconds after which a connection is replaced, at least
            1; connections are never recycled by age when ``None``.
        connect_timeout: The seconds the driver waits to establish a connection,
            above zero; the driver default when ``None``.

    Raises:
        ConfigurationError: If the connection string is empty, is not a database
            URL, names a driver that cannot be loaded, or the driver is not
            asynchronous, or if a pool or timeout value is not valid.
    """

    connection_string: str = field(repr=False)
    pool_size: int | None = None
    max_overflow: int | None = None
    pool_timeout: float | None = None
    pool_recycle: int | None = None
    connect_timeout: float | None = None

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
        self._require_integer("pool_size", self.pool_size, 1)
        self._require_integer("max_overflow", self.max_overflow, 0)
        self._require_integer("pool_recycle", self.pool_recycle, 1)
        self._require_seconds("pool_timeout", self.pool_timeout)
        self._require_seconds("connect_timeout", self.connect_timeout)

    @staticmethod
    def _require_integer(name: str, value: int | None, minimum: int) -> None:
        if value is None:
            return
        if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
            raise ConfigurationError(f"{name} must be an integer of at least {minimum}")

    @staticmethod
    def _require_seconds(name: str, value: float | None) -> None:
        if value is None:
            return
        if (
            isinstance(value, bool)
            or not isinstance(value, int | float)
            or not math.isfinite(value)
            or value <= 0
        ):
            raise ConfigurationError(f"{name} must be a number of seconds above zero")
