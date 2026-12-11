import logging
from collections.abc import Callable
from datetime import datetime

from fastapi.responses import JSONResponse
from starlette.requests import HTTPConnection
from starlette.types import ASGIApp, Receive, Scope, Send

from nexora.cryptography import BaseCipher
from nexora.errors import AuthenticationError
from nexora.oauth.clients.base_identity_provider_client import (
    BaseIdentityProviderClient,
)
from nexora.oauth.models.application_model import ApplicationModel
from nexora.oauth.models.session_model import SessionModel
from nexora.oauth.options.oauth_session_middleware_options import (
    OAuthSessionMiddlewareOptions,
)
from nexora.oauth.options.session_options import SessionOptions
from nexora.oauth.repositories.applications_repository import ApplicationsRepository
from nexora.oauth.repositories.sessions_repository import SessionsRepository
from nexora.oauth.services.session_service import SessionService
from nexora.oauth.values.oauth_error_code import OAuthErrorCode
from nexora.oauth.values.user_session import STATE_KEY, UserSession
from nexora.persistence import Database, UnitOfWork

logger = logging.getLogger(__name__)

_WEBSOCKET_POLICY_VIOLATION = 1008


class OAuthSessionMiddleware:
    """ASGI middleware that protects the routes of an application with the session.

    Every HTTP request outside the exempt paths must carry the cookie of a session
    that authenticates and whose application is enabled; otherwise the answer is a
    ``401``. An authenticated request extends the session, refreshes its tokens
    when they expire within the refresh window, and reaches the application with a
    :class:`UserSession` that ``UserSession.of(request)`` returns.

    A refresh that cannot reach the identity provider lets the request through with
    the current token; one that the provider rejects invalidates the session and
    answers ``401``. The refresh holds the row lock of the session during the call
    to the provider, so that only one request refreshes a session: it is the one
    place where a transaction stays open during that call. Tokens, cookie values and
    secrets never appear in an answer or a log record.

    Args:
        app: The ASGI application it protects.
        database: The database of the applications and the sessions.
        cipher: The cipher of the tokens.
        client: The client of the identity provider.
        session_options: The durations and the cookie of the sessions.
        options: The settings of the middleware.
        clock: A function that returns the current UTC time; only for tests.
    """

    def __init__(
        self,
        app: ASGIApp,
        database: Database,
        cipher: BaseCipher,
        client: BaseIdentityProviderClient,
        session_options: SessionOptions,
        options: OAuthSessionMiddlewareOptions | None = None,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._app = app
        self._database = database
        self._cipher = cipher
        self._client = client
        self._session_options = session_options
        self._options = options or OAuthSessionMiddlewareOptions()
        self._clock = clock

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Authenticate a request and pass it on, or answer ``401``."""
        kind = scope["type"]
        if kind not in ("http", "websocket") or self._exempt(scope):
            await self._app(scope, receive, send)
            return
        logger.debug("Authenticating a %s request", kind)
        if kind == "websocket":
            logger.warning("WebSocket rejected: it has no session")
            await receive()
            await send({"type": "websocket.close", "code": _WEBSOCKET_POLICY_VIOLATION})
            return
        value = HTTPConnection(scope).cookies.get(self._session_options.cookie_name)
        try:
            user, rejected = await self._authenticate(value)
        except Exception as failure:
            logger.error("Session authentication failed: %s", type(failure).__name__)
            answer = self._answer(500, OAuthErrorCode.INTERNAL_ERROR, expire=False)
            await answer(scope, receive, send)
            return
        if user is None or rejected:
            if value is not None:
                logger.warning(
                    "Request rejected: the session cookie is not valid or the "
                    "session was invalidated"
                )
            answer = self._answer(
                401, OAuthErrorCode.UNAUTHENTICATED, expire=value is not None
            )
            await answer(scope, receive, send)
            return
        scope["state"] = {**scope.get("state", {}), STATE_KEY: user}
        await self._app(scope, receive, send)

    def _answer(
        self, status: int, code: OAuthErrorCode, *, expire: bool
    ) -> JSONResponse:
        response = JSONResponse({"errorCode": code.value}, status_code=status)
        response.headers["Cache-Control"] = "no-store"
        if expire:
            response.delete_cookie(
                self._session_options.cookie_name,
                path="/",
                secure=self._session_options.cookie_secure,
                httponly=True,
                samesite=self._session_options.cookie_same_site,
            )
        return response

    async def _authenticate(self, value: str | None) -> tuple[UserSession | None, bool]:
        """Return the session of a cookie and whether a refresh rejected it."""
        if not value:
            return None, False
        async with UnitOfWork(self._database) as unit:
            applications, service = self._parts(unit)
            session = await service.authenticate(value)
            if session is None:
                return None, False
            application = await applications.select(session.application_id)
            if not application.is_enabled:
                logger.warning(
                    "Session rejected: application %s is disabled: id=%s",
                    application.id,
                    session.id,
                )
                return None, False
            await service.touch(session)
            refresh = service.needs_refresh(session) and (
                service.refresh_token(session) is not None
            )
            token = service.access_token(session)
            expires_at = service.access_token_expires_at(session)
        refreshed: str | None = None
        if refresh:
            refreshed, renewed_at, rejected = await self._refresh(session, application)
            if rejected:
                return None, True
            if refreshed is not None:
                expires_at = renewed_at
        if token is None or session.subject is None:  # pragma: no cover
            # The constraint ``active_has_user_data`` rules this out; it is for typing.
            return None, False
        return (
            UserSession(
                session.id,
                session.application_id,
                session.subject,
                session.user_name,
                session.user_email,
                refreshed or token,
                expires_at,
            ),
            False,
        )

    def _exempt(self, scope: Scope) -> bool:
        if scope["type"] == "http" and scope["method"] == "OPTIONS":
            headers = HTTPConnection(scope).headers
            if "access-control-request-method" in headers:
                return True
        path = scope["path"]
        return any(
            path == exempt or path.startswith(f"{exempt}/")
            for exempt in self._options.exempt_paths
        )

    def _parts(self, unit: UnitOfWork) -> tuple[ApplicationsRepository, SessionService]:
        session = unit.session
        return (
            ApplicationsRepository(session, self._clock),
            SessionService(
                SessionsRepository(session, self._clock),
                self._cipher,
                self._session_options,
                self._clock,
            ),
        )

    async def _refresh(
        self, session: SessionModel, application: ApplicationModel
    ) -> tuple[str | None, datetime | None, bool]:
        """Refresh a session.

        Returns:
            The new access token, when it was refreshed, its expiration, and whether
            the provider rejected the refresh.
        """
        try:
            async with UnitOfWork(self._database) as unit:
                _, service = self._parts(unit)
                locked = await service.lock_for_refresh(session)
                if locked is None or not service.needs_refresh(locked):
                    return None, None, False
                token = service.refresh_token(locked)
                if token is None:  # pragma: no cover
                    # Checked before the lock and a refresh never clears the token.
                    return None, None, False
                try:
                    tokens = await self._client.refresh(application, token)
                except AuthenticationError:
                    logger.warning(
                        "Session invalidated: the refresh token was rejected: id=%s",
                        locked.id,
                    )
                    await service.invalidate(locked)
                    return None, None, True
                await service.store_tokens(
                    locked,
                    access_token=tokens.access_token,
                    refresh_token=tokens.refresh_token,
                    access_token_lifetime=tokens.lifetime,
                )
                return (
                    tokens.access_token,
                    service.access_token_expires_at(locked),
                    False,
                )
        except Exception as failure:
            logger.warning("Session refresh failed: %s", type(failure).__name__)
            return None, None, False
