import logging
from dataclasses import dataclass
from datetime import timedelta
from typing import Literal, Self

from nexora.configuration import BaseConfigurationProvider
from nexora.errors import ConfigurationError, NotFoundError

logger = logging.getLogger(__name__)

_SECURE_COOKIE_PREFIXES = ("__Host-", "__Secure-")


@dataclass(frozen=True)
class SessionOptions:
    """Durations and cookie settings of the sessions.

    Args:
        idle_timeout: The time without activity after which a session expires.
        absolute_timeout: The time after which a session expires whatever its
            activity; the idle timeout cannot be longer.
        login_timeout: The time a login in progress can last.
        refresh_window: How long before the expiration of the access token it is
            refreshed.
        activity_interval: The minimum time between two extensions of a session; at
            most half of the idle timeout, so that the idle expiration slides.
        max_pending_logins_per_address: The most logins in progress (pending
            sessions that have not expired) a client address can have; a login
            above it is refused. It is at least 1.
        cookie_name: The name of the session cookie.
        cookie_secure: Whether the cookie is only sent over HTTPS.
        cookie_same_site: The ``SameSite`` attribute of the cookie.

    Raises:
        ConfigurationError: If a duration is not positive or the idle timeout is
            longer than the absolute one, or the activity interval is longer than
            half of the idle one, or the limit of pending logins is below 1, or the
            cookie name has the ``__Host-`` or ``__Secure-`` prefix while
            ``cookie_secure`` is false (browsers discard such a cookie).
    """

    idle_timeout: timedelta = timedelta(minutes=30)
    absolute_timeout: timedelta = timedelta(hours=8)
    login_timeout: timedelta = timedelta(minutes=10)
    refresh_window: timedelta = timedelta(minutes=5)
    activity_interval: timedelta = timedelta(seconds=60)
    max_pending_logins_per_address: int = 30
    cookie_name: str = "__Host-session"
    cookie_secure: bool = True
    cookie_same_site: Literal["lax", "strict"] = "lax"

    def __post_init__(self) -> None:
        durations = (
            self.idle_timeout,
            self.absolute_timeout,
            self.login_timeout,
            self.refresh_window,
            self.activity_interval,
        )
        if any(duration <= timedelta(0) for duration in durations):
            raise ConfigurationError("The session durations must be positive")
        if self.idle_timeout > self.absolute_timeout:
            raise ConfigurationError(
                "The idle timeout cannot be longer than the absolute timeout"
            )
        if self.activity_interval * 2 > self.idle_timeout:
            raise ConfigurationError(
                "The activity interval cannot be longer than half the idle timeout"
            )
        if self.max_pending_logins_per_address < 1:
            raise ConfigurationError(
                "The limit of pending logins per address must be at least 1"
            )
        if not self.cookie_name:
            raise ConfigurationError("The cookie name cannot be empty")
        if not self.cookie_secure and self.cookie_name.startswith(
            _SECURE_COOKIE_PREFIXES
        ):
            logger.error("Invalid session options: cookie_secure=False with a prefix")
            raise ConfigurationError(
                "The option cookie_secure must be true when the cookie name has the "
                "__Host- or __Secure- prefix"
            )
        if self.cookie_same_site not in ("lax", "strict"):
            raise ConfigurationError("The cookie SameSite must be lax or strict")

    @classmethod
    def from_configuration(cls, provider: BaseConfigurationProvider) -> Self:
        """Read the options from the keys ``oauth:session:*`` of a provider.

        The durations are in seconds (``idleTimeoutSeconds``,
        ``absoluteTimeoutSeconds``, ``loginTimeoutSeconds``,
        ``refreshWindowSeconds`` and ``activityIntervalSeconds``), the limit of
        pending logins per client address in ``maxPendingLoginsPerAddress`` and the
        cookie in ``cookieName``, ``cookieSecure`` and ``cookieSameSite``. A key that
        is missing keeps its default.

        Args:
            provider: The configuration provider.

        Returns:
            The options.

        Raises:
            ConfigurationError: If the resulting options are not valid.
        """
        logger.debug("Reading the session options")
        defaults = cls()

        def seconds(name: str, default: timedelta) -> timedelta:
            try:
                return timedelta(
                    seconds=provider.get_value(f"oauth:session:{name}Seconds", int)
                )
            except NotFoundError:
                logger.warning("Using the default: key=oauth:session:%sSeconds", name)
                return default

        try:
            max_pending = provider.get_value(
                "oauth:session:maxPendingLoginsPerAddress", int
            )
        except NotFoundError:
            logger.warning(
                "Using the default: key=oauth:session:maxPendingLoginsPerAddress"
            )
            max_pending = defaults.max_pending_logins_per_address

        def text(name: str, default: str) -> str:
            try:
                return provider.get_value(f"oauth:session:{name}")
            except NotFoundError:
                logger.warning("Using the default: key=oauth:session:%s", name)
                return default

        try:
            secure = provider.get_value("oauth:session:cookieSecure", bool)
        except NotFoundError:
            logger.warning("Using the default: key=oauth:session:cookieSecure")
            secure = defaults.cookie_secure
        same_site = text("cookieSameSite", defaults.cookie_same_site).lower()
        return cls(
            idle_timeout=seconds("idleTimeout", defaults.idle_timeout),
            absolute_timeout=seconds("absoluteTimeout", defaults.absolute_timeout),
            login_timeout=seconds("loginTimeout", defaults.login_timeout),
            refresh_window=seconds("refreshWindow", defaults.refresh_window),
            activity_interval=seconds("activityInterval", defaults.activity_interval),
            max_pending_logins_per_address=max_pending,
            cookie_name=text("cookieName", defaults.cookie_name),
            cookie_secure=secure,
            cookie_same_site=same_site,  # type: ignore[arg-type]
        )
