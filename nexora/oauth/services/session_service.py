import hashlib
import hmac
import logging
import secrets
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from uuid import UUID

from nexora.cryptography import BaseCipher
from nexora.errors import RateLimitError
from nexora.oauth.models.session_model import SessionModel
from nexora.oauth.options.session_options import SessionOptions
from nexora.oauth.repositories.sessions_repository import SessionsRepository
from nexora.oauth.services.login_start import LoginStart
from nexora.oauth.values.session_status import SessionStatus

logger = logging.getLogger(__name__)


class SessionService:
    """The lifecycle of the logins and the sessions.

    A login starts as a ``PENDING`` session, becomes ``ACTIVE`` when it ends and is
    identified by an opaque cookie value. The database keeps only the SHA-256 of the
    cookie, the state, the nonce and the browser binding, and the code verifier and
    the tokens encrypted.
    Nothing secret is written to a log or an error.

    Like the repository it uses, it flushes but never commits: the caller owns the
    transaction (see ``UnitOfWork``).

    Args:
        sessions: The repository of the sessions.
        cipher: The cipher of the code verifier and the tokens.
        options: The durations of the sessions.
        clock: Function that returns the current time as a timezone-aware UTC
            ``datetime``; the system clock when it is ``None``.
    """

    def __init__(
        self,
        sessions: SessionsRepository,
        cipher: BaseCipher,
        options: SessionOptions,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._sessions = sessions
        self._cipher = cipher
        self._options = options
        self._clock = clock or self._utc_now

    async def activate(
        self,
        session: SessionModel,
        *,
        subject: str,
        user_name: str | None,
        user_email: str | None,
        access_token: str,
        refresh_token: str | None,
        access_token_lifetime: timedelta,
    ) -> str:
        """Turn a pending session into an active one when the login ends.

        Args:
            session: The pending session.
            subject: The identifier of the user in the identity provider.
            user_name: The name of the user, if known.
            user_email: The email of the user, if known.
            access_token: The access token.
            refresh_token: The refresh token, if one was issued.
            access_token_lifetime: How long the access token is valid.

        Returns:
            The value of the session cookie. It is given only here: the database
            keeps its hash.
        """
        now = self._clock()
        cookie_value = secrets.token_urlsafe(32)
        absolute = now + self._options.absolute_timeout
        await self._sessions.activate(
            session,
            token_hash=self._hash(cookie_value),
            subject=subject,
            user_name=user_name,
            user_email=user_email,
            access_token_encrypted=self._cipher.encrypt(access_token),
            refresh_token_encrypted=(
                None if refresh_token is None else self._cipher.encrypt(refresh_token)
            ),
            access_token_expires_at=now + access_token_lifetime,
            idle_expires_at=min(now + self._options.idle_timeout, absolute),
            absolute_expires_at=absolute,
            now=now,
        )
        logger.info("Session activated: id=%s subject=%s", session.id, subject)
        return cookie_value

    def access_token_expires_at(self, session: SessionModel) -> datetime | None:
        """Return the expiration of the access token of a session, in UTC."""
        expires_at = session.access_token_expires_at
        return None if expires_at is None else self._aware(expires_at)

    def access_token(self, session: SessionModel) -> str | None:
        """Return the decrypted access token of an active session."""
        encrypted = session.access_token_encrypted
        return None if encrypted is None else self._cipher.decrypt(encrypted)

    async def authenticate(self, cookie_value: str) -> SessionModel | None:
        """Return the session of a cookie value if it is valid.

        Args:
            cookie_value: The value of the session cookie.

        Returns:
            The session, only when it is active and neither its idle nor its
            absolute expiration has passed; ``None`` when the cookie is unknown or
            the session is expired or invalidated.
        """
        logger.debug("Authenticating a session cookie")
        session = await self._sessions.find_by_token_hash(self._hash(cookie_value))
        if session is None:
            logger.debug("Session cookie unknown")
            return None
        if session.status != SessionStatus.ACTIVE:
            logger.debug(
                "Session not active: id=%s status=%s", session.id, session.status
            )
            return None
        if self._expired(session, self._clock()):
            logger.debug("Session expired: id=%s", session.id)
            return None
        logger.debug("Session authenticated: id=%s", session.id)
        return session

    async def close_user_sessions(self, application_id: UUID, subject: str) -> int:
        """Delete every session of a user in an application.

        Returns:
            The number of sessions deleted.
        """
        count = await self._sessions.delete_by_subject(application_id, subject)
        logger.info(
            "User sessions closed: application_id=%s subject=%s count=%s",
            application_id,
            subject,
            count,
        )
        return count

    def binding_matches(self, session: SessionModel, binding: str | None) -> bool:
        """Tell whether a value is the browser binding of a pending session.

        Args:
            session: The pending session.
            binding: The value of the binding cookie, or ``None`` when it is missing.

        Returns:
            ``True`` only when the value hashes to the stored binding.
        """
        stored = session.browser_binding_hash
        if stored is None or not binding:
            logger.warning("Login binding missing: id=%s", session.id)
            return False
        if not hmac.compare_digest(stored, self._hash(binding)):
            logger.warning("Login binding mismatch: id=%s", session.id)
            return False
        return True

    def code_verifier(self, session: SessionModel) -> str | None:
        """Return the decrypted code verifier of a pending session."""
        encrypted = session.code_verifier_encrypted
        return None if encrypted is None else self._cipher.decrypt(encrypted)

    async def delete_expired(self) -> int:
        """Delete the invalidated sessions and those whose expiration has passed.

        Returns:
            The number of sessions deleted.
        """
        count = await self._sessions.delete_expired(self._clock())
        logger.debug("Expired sessions deleted: count=%s", count)
        return count

    async def find_pending(self, state: str) -> SessionModel | None:
        """Return the pending session of a state.

        Returns:
            The session, only when it is still ``PENDING`` and the login duration
            has not passed; ``None`` otherwise.
        """
        logger.debug("Looking for the pending session of a state")
        session = await self._sessions.find_by_state_hash(self._hash(state))
        if session is None:
            logger.debug("Pending session not found")
            return None
        if session.status != SessionStatus.PENDING:
            logger.debug(
                "Session not pending: id=%s status=%s", session.id, session.status
            )
            return None
        if self._expired(session, self._clock()):
            logger.debug("Pending session expired: id=%s", session.id)
            return None
        logger.debug("Pending session found: id=%s", session.id)
        return session

    async def invalidate(self, session: SessionModel) -> None:
        """Invalidate a session: it stops authenticating and is deleted later."""
        await self._sessions.invalidate(session)
        logger.debug("Session invalidated: id=%s", session.id)

    async def lock_for_refresh(self, session: SessionModel) -> SessionModel | None:
        """Lock an active session so that only one request refreshes its tokens.

        Returns:
            The locked session, or ``None`` when another request holds the lock or
            the session is no longer active.
        """
        logger.debug("Locking session for refresh: id=%s", session.id)
        locked = await self._sessions.lock_for_refresh(session.id)
        logger.debug(
            "Session lock for refresh: id=%s locked=%s", session.id, locked is not None
        )
        return locked

    def needs_refresh(self, session: SessionModel) -> bool:
        """Tell whether the access token expires within the refresh window."""
        expires_at = session.access_token_expires_at
        if expires_at is None:
            logger.debug("Session has no access token expiration: id=%s", session.id)
            return False
        needed = self._aware(expires_at) - self._clock() <= self._options.refresh_window
        logger.debug("Refresh checked: id=%s needed=%s", session.id, needed)
        return needed

    def nonce_matches(self, session: SessionModel, nonce: str) -> bool:
        """Tell whether a nonce is the one of a pending session."""
        stored = session.nonce_hash
        return stored is not None and hmac.compare_digest(stored, self._hash(nonce))

    def refresh_token(self, session: SessionModel) -> str | None:
        """Return the decrypted refresh token, or ``None`` when there is none."""
        encrypted = session.refresh_token_encrypted
        return None if encrypted is None else self._cipher.decrypt(encrypted)

    async def start_login(
        self, application_id: UUID, redirect_url: str, ip_address: str
    ) -> LoginStart:
        """Start a login by creating a pending session.

        Args:
            application_id: The identifier of the application.
            redirect_url: The frontend URL to return to when the login ends.
            ip_address: The address of the client.

        Returns:
            The pending session and the state, nonce, code verifier and browser
            binding, which are given only here.

        Raises:
            RateLimitError: If the address already has as many logins in progress
                as ``max_pending_logins_per_address`` allows. The check and the
                insert are not atomic, so concurrent requests can exceed the limit
                by a few.
        """
        now = self._clock()
        pending = await self._sessions.count_pending_by_address(ip_address, now)
        limit = self._options.max_pending_logins_per_address
        if pending >= limit:
            logger.warning(
                "Pending logins limit reached: application_id=%s client=%r "
                "pending=%s limit=%s",
                application_id,
                ip_address,
                pending,
                limit,
            )
            raise RateLimitError("Too many logins in progress for the address")
        state = secrets.token_urlsafe(32)
        nonce = secrets.token_urlsafe(32)
        verifier = secrets.token_urlsafe(64)
        binding = secrets.token_urlsafe(32)
        expires_at = now + self._options.login_timeout
        session = await self._sessions.insert(
            SessionModel(
                application_id=application_id,
                status=SessionStatus.PENDING,
                redirect_url=redirect_url,
                ip_address=ip_address,
                state_hash=self._hash(state),
                nonce_hash=self._hash(nonce),
                browser_binding_hash=self._hash(binding),
                code_verifier_encrypted=self._cipher.encrypt(verifier),
                idle_expires_at=expires_at,
                absolute_expires_at=expires_at,
            )
        )
        logger.debug("Login started: id=%s", session.id)
        return LoginStart(session, state, nonce, verifier, binding)

    async def store_tokens(
        self,
        session: SessionModel,
        *,
        access_token: str,
        refresh_token: str | None,
        access_token_lifetime: timedelta,
    ) -> None:
        """Store the tokens of a refresh; the refresh token stays if none came."""
        now = self._clock()
        await self._sessions.store_tokens(
            session,
            access_token_encrypted=self._cipher.encrypt(access_token),
            refresh_token_encrypted=(
                None if refresh_token is None else self._cipher.encrypt(refresh_token)
            ),
            access_token_expires_at=now + access_token_lifetime,
            now=now,
        )
        logger.debug("Session tokens refreshed: id=%s", session.id)

    async def touch(self, session: SessionModel) -> None:
        """Record the activity of a session and extend its idle expiration.

        It does nothing until the activity interval has passed since the last
        activity, and the idle expiration never goes beyond the absolute one.
        """
        now = self._clock()
        last = session.last_activity_at
        if (
            last is not None
            and now - self._aware(last) < self._options.activity_interval
        ):
            logger.debug("Session activity not recorded yet: id=%s", session.id)
            return
        absolute = self._aware(session.absolute_expires_at)
        await self._sessions.touch(
            session,
            idle_expires_at=min(now + self._options.idle_timeout, absolute),
            now=now,
        )
        logger.debug("Session activity recorded: id=%s", session.id)

    def _expired(self, session: SessionModel, now: datetime) -> bool:
        return (
            self._aware(session.idle_expires_at) <= now
            or self._aware(session.absolute_expires_at) <= now
        )

    @staticmethod
    def _aware(value: datetime) -> datetime:
        return value if value.tzinfo else value.replace(tzinfo=UTC)

    @staticmethod
    def _hash(value: str) -> str:
        return hashlib.sha256(value.encode()).hexdigest()

    @staticmethod
    def _utc_now() -> datetime:
        return datetime.now(UTC)
