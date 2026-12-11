import logging
from collections.abc import Callable
from datetime import datetime
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from uuid import UUID

from fastapi import APIRouter, Query, Request, Response
from fastapi.responses import JSONResponse, RedirectResponse

from nexora.cryptography import BaseCipher
from nexora.errors import AuthenticationError, IdentityProviderError, RateLimitError
from nexora.oauth.clients.base_identity_provider_client import (
    BaseIdentityProviderClient,
)
from nexora.oauth.models.application_model import ApplicationModel
from nexora.oauth.options.oauth_router_options import OAuthRouterOptions
from nexora.oauth.options.session_options import SessionOptions
from nexora.oauth.repositories.application_domains_repository import (
    ApplicationDomainsRepository,
)
from nexora.oauth.repositories.applications_repository import ApplicationsRepository
from nexora.oauth.repositories.sessions_repository import SessionsRepository
from nexora.oauth.services.session_service import SessionService
from nexora.oauth.values.oauth_error_code import OAuthErrorCode
from nexora.persistence import Database, UnitOfWork

logger = logging.getLogger(__name__)

_DEFAULT_PORTS = {"http": 80, "https": 443}
_BINDING_COOKIE = "login-binding"


class OAuthEntraIDRouter(APIRouter):
    """Router that logs a user in and out through an identity provider.

    It exposes ``GET {prefix}/login``, ``GET {prefix}/callback`` and
    ``POST {prefix}/logout``. Each step uses its own short unit of work, and none is
    open while the identity provider is called. The login is bound to the browser that
    started it: ``/login`` sets a short-lived cookie scoped to the callback path and
    ``/callback`` rejects the request when it does not carry the matching value. A
    client address cannot have more logins in progress than
    ``SessionOptions.max_pending_logins_per_address``; the next one is answered
    ``429``. The
    router never exposes tokens, codes, states, nonces, cookie values or secrets in
    an answer or a log record.

    Args:
        database: The database of the applications and the sessions.
        cipher: The cipher of the tokens and the code verifiers.
        client: The client of the identity provider.
        session_options: The durations and the cookie of the sessions.
        options: The settings of the router.
        clock: A function that returns the current UTC time; only for tests.
    """

    def __init__(
        self,
        database: Database,
        cipher: BaseCipher,
        client: BaseIdentityProviderClient,
        session_options: SessionOptions,
        options: OAuthRouterOptions | None = None,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._options = options or OAuthRouterOptions()
        super().__init__(prefix=self._options.prefix, tags=["oauth"])
        self._database = database
        self._cipher = cipher
        self._client = client
        self._session_options = session_options
        self._clock = clock
        self._callback_path = f"{self._options.prefix}/callback"
        self.add_api_route("/login", self._login, methods=["GET"], response_model=None)
        self.add_api_route(
            "/callback", self._callback, methods=["GET"], response_model=None
        )
        self.add_api_route(
            "/logout", self._logout, methods=["POST"], response_model=None
        )

    def _bad_request(self, code: OAuthErrorCode) -> Response:
        return self._finish(JSONResponse({"errorCode": code.value}, status_code=400))

    async def _callback(
        self,
        request: Request,
        code: str | None = Query(default=None),
        state: str | None = Query(default=None),
        error: str | None = Query(default=None),
    ) -> Response:
        logger.debug("Login callback received")
        response = await self._complete_login(request, code, state, error)
        response.delete_cookie(
            _BINDING_COOKIE,
            path=self._callback_path,
            secure=self._session_options.cookie_secure,
            httponly=True,
            samesite="lax",
        )
        return response

    def _client_address(self, request: Request) -> str:
        if self._options.behind_proxy:
            forwarded = request.headers.get("x-forwarded-for", "")
            last = forwarded.rsplit(",", 1)[-1].strip()
            if last:
                return last
        return request.client.host if request.client else "unknown"

    async def _complete_login(
        self,
        request: Request,
        code: str | None,
        state: str | None,
        error: str | None,
    ) -> Response:
        if not state:
            return self._reject(request, OAuthErrorCode.INVALID_STATE)
        try:
            async with UnitOfWork(self._database) as unit:
                applications, _, service = self._parts(unit)
                pending = await service.find_pending(state)
                if pending is None:
                    return self._reject(request, OAuthErrorCode.INVALID_STATE)
                if not service.binding_matches(
                    pending, request.cookies.get(_BINDING_COOKIE)
                ):
                    return self._reject(
                        request, OAuthErrorCode.INVALID_STATE, pending.application_id
                    )
                application = await applications.select(pending.application_id)
                if not application.is_enabled:
                    await service.invalidate(pending)
                    self._log_rejection(
                        request, OAuthErrorCode.INVALID_CLIENT, application.id
                    )
                    return self._redirect_error(
                        application, OAuthErrorCode.INVALID_CLIENT
                    )
                verifier = service.code_verifier(pending)
                redirect_url = pending.redirect_url
        except Exception as failure:
            return self._internal_error("callback", failure)
        if error is not None:
            return await self._fail(
                request, application, state, OAuthErrorCode.ACCESS_DENIED
            )
        if not code or verifier is None:
            return await self._fail(
                request, application, state, OAuthErrorCode.TOKEN_EXCHANGE_FAILED
            )
        try:
            result = await self._client.exchange_code(application, code, verifier)
            async with UnitOfWork(self._database) as unit:
                _, _, service = self._parts(unit)
                pending = await service.find_pending(state)
                if pending is None:
                    return await self._fail(
                        request,
                        application,
                        state,
                        OAuthErrorCode.TOKEN_EXCHANGE_FAILED,
                    )
                if result.nonce is None or not service.nonce_matches(
                    pending, result.nonce
                ):
                    await service.invalidate(pending)
                    self._log_rejection(
                        request, OAuthErrorCode.INVALID_TOKEN, application.id
                    )
                    cookie = None
                else:
                    cookie = await service.activate(
                        pending,
                        subject=result.user.subject,
                        user_name=result.user.name,
                        user_email=result.user.email,
                        access_token=result.tokens.access_token,
                        refresh_token=result.tokens.refresh_token,
                        access_token_lifetime=result.tokens.lifetime,
                    )
        except IdentityProviderError:
            return await self._fail(
                request, application, state, OAuthErrorCode.IDP_UNAVAILABLE
            )
        except AuthenticationError:
            return await self._fail(
                request, application, state, OAuthErrorCode.TOKEN_EXCHANGE_FAILED
            )
        except Exception as failure:
            logger.error("OAuth callback failed: %s", type(failure).__name__)
            return await self._fail(
                request, application, state, OAuthErrorCode.INTERNAL_ERROR
            )
        if cookie is None:
            return self._redirect_error(application, OAuthErrorCode.INVALID_TOKEN)
        response = RedirectResponse(
            self._with_params(redirect_url, {"success": "true"}), status_code=302
        )
        response.set_cookie(
            self._session_options.cookie_name,
            cookie,
            max_age=int(self._session_options.absolute_timeout.total_seconds()),
            path="/",
            secure=self._session_options.cookie_secure,
            httponly=True,
            samesite=self._session_options.cookie_same_site,
        )
        return self._finish(response)

    async def _fail(
        self,
        request: Request,
        application: ApplicationModel,
        state: str,
        code: OAuthErrorCode,
    ) -> Response:
        self._log_rejection(request, code, application.id)
        try:
            async with UnitOfWork(self._database) as unit:
                _, _, service = self._parts(unit)
                pending = await service.find_pending(state)
                if pending is not None:
                    await service.invalidate(pending)
        except Exception as failure:
            logger.error("OAuth login was not invalidated: %s", type(failure).__name__)
        return self._redirect_error(application, code)

    @staticmethod
    def _finish(response: Response) -> Response:
        response.headers["Cache-Control"] = "no-store"
        return response

    def _internal_error(self, endpoint: str, error: Exception) -> Response:
        logger.error("OAuth %s failed: %s", endpoint, type(error).__name__)
        return self._finish(
            JSONResponse(
                {"errorCode": OAuthErrorCode.INTERNAL_ERROR.value}, status_code=500
            )
        )

    def _log_rejection(
        self, request: Request, code: OAuthErrorCode, application_id: UUID | None
    ) -> None:
        """Warn about a rejected login without state, code, cookies or tokens."""
        logger.warning(
            "OAuth login rejected: code=%s application_id=%s client=%r",
            code.value,
            application_id,
            self._client_address(request),
        )

    async def _login(
        self,
        request: Request,
        client_id: str | None = Query(default=None, alias="clientId"),
        redirect_url: str | None = Query(default=None, alias="redirectUrl"),
    ) -> Response:
        logger.debug("Login requested")
        try:
            async with UnitOfWork(self._database) as unit:
                applications, domains, service = self._parts(unit)
                application = (
                    await applications.find_by_client_id(client_id)
                    if client_id
                    else None
                )
                if application is None or not application.is_enabled:
                    return self._reject(request, OAuthErrorCode.INVALID_CLIENT)
                normalized = self._normalize(redirect_url)
                if normalized is None or not await domains.exists(
                    application.id, self._origin(normalized)
                ):
                    return self._reject(
                        request, OAuthErrorCode.INVALID_REDIRECT_URL, application.id
                    )
                try:
                    start = await service.start_login(
                        application.id, normalized, self._client_address(request)
                    )
                except RateLimitError:
                    return self._too_many_logins()
                url = self._client.authorization_url(
                    application, start.state, start.nonce, start.code_verifier
                )
        except Exception as error:
            return self._internal_error("login", error)
        response = RedirectResponse(url, status_code=302)
        response.set_cookie(
            _BINDING_COOKIE,
            start.browser_binding,
            max_age=int(self._session_options.login_timeout.total_seconds()),
            path=self._callback_path,
            secure=self._session_options.cookie_secure,
            httponly=True,
            samesite="lax",
        )
        return self._finish(response)

    async def _logout(self, request: Request) -> Response:
        logger.debug("Logout requested")
        value = request.cookies.get(self._session_options.cookie_name)
        try:
            if value:
                async with UnitOfWork(self._database) as unit:
                    _, _, service = self._parts(unit)
                    session = await service.authenticate(value)
                    if session is not None and session.subject is not None:
                        logger.info(
                            "Logout: id=%s application_id=%s subject=%s",
                            session.id,
                            session.application_id,
                            session.subject,
                        )
                        await service.close_user_sessions(
                            session.application_id, session.subject
                        )
        except Exception as failure:
            return self._internal_error("logout", failure)
        response = Response(status_code=204)
        response.delete_cookie(
            self._session_options.cookie_name,
            path="/",
            secure=self._session_options.cookie_secure,
            httponly=True,
            samesite=self._session_options.cookie_same_site,
        )
        return self._finish(response)

    @staticmethod
    def _normalize(url: str | None) -> str | None:
        """Return the URL without fragment, or ``None`` if it cannot be returned to."""
        if not url:
            return None
        try:
            parts = urlsplit(url)
            host = parts.hostname
            parts.port  # noqa: B018 - raises ValueError for an invalid port
        except ValueError:
            return None
        if not host or parts.username is not None or parts.password is not None:
            return None
        if parts.scheme != "https" and not (
            parts.scheme == "http" and host == "localhost"
        ):
            return None
        return urlunsplit(parts._replace(fragment=""))

    @staticmethod
    def _origin(url: str) -> str:
        """Return the origin (scheme, host and port) of a normalized URL."""
        parts = urlsplit(url)
        host = parts.hostname or ""
        if ":" in host:
            host = f"[{host}]"
        port = parts.port
        suffix = (
            "" if port is None or port == _DEFAULT_PORTS[parts.scheme] else f":{port}"
        )
        return f"{parts.scheme}://{host}{suffix}"

    def _parts(
        self, unit: UnitOfWork
    ) -> tuple[ApplicationsRepository, ApplicationDomainsRepository, SessionService]:
        session = unit.session
        return (
            ApplicationsRepository(session, self._clock),
            ApplicationDomainsRepository(session, self._clock),
            SessionService(
                SessionsRepository(session, self._clock),
                self._cipher,
                self._session_options,
                self._clock,
            ),
        )

    def _redirect_error(
        self, application: ApplicationModel, code: OAuthErrorCode
    ) -> Response:
        url = self._with_params(
            application.error_url, {"success": "false", "errorCode": code.value}
        )
        return self._finish(RedirectResponse(url, status_code=302))

    def _reject(
        self, request: Request, code: OAuthErrorCode, application_id: UUID | None = None
    ) -> Response:
        """Log a rejected request and answer ``400`` with its error code."""
        self._log_rejection(request, code, application_id)
        return self._bad_request(code)

    def _too_many_logins(self) -> Response:
        """Answer ``429`` with the time after which the pending logins expire."""
        retry_after = int(self._session_options.login_timeout.total_seconds())
        response = JSONResponse(
            {"errorCode": OAuthErrorCode.TOO_MANY_LOGINS.value}, status_code=429
        )
        response.headers["Retry-After"] = str(retry_after)
        return self._finish(response)

    @staticmethod
    def _with_params(url: str, params: dict[str, str]) -> str:
        parts = urlsplit(url)
        query = parse_qsl(parts.query, keep_blank_values=True) + list(params.items())
        return urlunsplit(parts._replace(query=urlencode(query)))
