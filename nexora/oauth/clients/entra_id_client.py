import base64
import contextlib
import hashlib
import logging
import re
import time
from collections.abc import Callable
from datetime import timedelta
from typing import Any, ClassVar, override
from urllib.parse import urlencode

import httpx
import jwt

from nexora.cache import BaseCache
from nexora.configuration import BaseConfigurationProvider
from nexora.errors import (
    ArgumentError,
    AuthenticationError,
    ConflictError,
    IdentityProviderError,
    NotFoundError,
    TypeCastError,
)
from nexora.oauth.clients.base_identity_provider_client import (
    BaseIdentityProviderClient,
)
from nexora.oauth.models.application_model import ApplicationModel
from nexora.oauth.options.entra_id_options import EntraIdOptions
from nexora.oauth.values.identity_tokens import IdentityTokens
from nexora.oauth.values.login_result import LoginResult
from nexora.oauth.values.user_identity import UserIdentity

logger = logging.getLogger(__name__)


class EntraIdClient(BaseIdentityProviderClient):
    """EntraID as identity provider: Authorization Code with PKCE.

    The tenant of an application must be a GUID, and the URLs are built only from the
    configured authority and that tenant. The client secret is read from the
    configuration through the key of the application. The identity token is accepted
    only with the algorithm RS256, a key of the tenant, and the issuer, audience and
    tenant of the application. The signing keys are cached and fetched again, at most
    once per ``MIN_REFETCH_INTERVAL``, when a token names an unknown key. The cache is
    only an optimization: its failures never fail the validation.

    The email of the user is the ``email`` claim, which the provider does not verify:
    it is informational and the subject is the only stable identifier. A token
    lifetime above ``MAX_TOKEN_LIFETIME`` is rejected as an unexpected response.

    The errors have fixed messages: tokens, codes, secrets and the responses of the
    provider never appear in an error, a log record or a representation.

    Args:
        options: The options.
        http: The HTTP client; its life cycle belongs to the caller.
        configuration: The configuration provider the client secrets are read from.
        cache: The cache of the signing keys.
        monotonic: Function that returns a monotonic time in seconds;
            ``time.monotonic`` by default.
    """

    MIN_REFETCH_INTERVAL: ClassVar[float] = 30.0
    MAX_TOKEN_LIFETIME: ClassVar[timedelta] = timedelta(hours=24)
    _TENANT: ClassVar[re.Pattern[str]] = re.compile(
        r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
    )

    def __init__(
        self,
        options: EntraIdOptions,
        http: httpx.AsyncClient,
        configuration: BaseConfigurationProvider,
        cache: BaseCache,
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        self._options = options
        self._http = http
        self._configuration = configuration
        self._cache = cache
        self._monotonic = monotonic
        self._last_fetch: dict[str, float] = {}

    @override
    def authorization_url(
        self, application: ApplicationModel, state: str, nonce: str, code_verifier: str
    ) -> str:
        tenant = self._tenant(application)
        challenge = (
            base64.urlsafe_b64encode(hashlib.sha256(code_verifier.encode()).digest())
            .rstrip(b"=")
            .decode()
        )
        query = urlencode(
            {
                "client_id": application.client_id,
                "response_type": "code",
                "redirect_uri": self._options.redirect_uri,
                "response_mode": "query",
                "scope": self._scope(application),
                "state": state,
                "nonce": nonce,
                "code_challenge": challenge,
                "code_challenge_method": "S256",
            }
        )
        return f"{self._base(tenant)}/oauth2/v2.0/authorize?{query}"

    @override
    async def exchange_code(
        self, application: ApplicationModel, code: str, code_verifier: str
    ) -> LoginResult:
        tenant = self._tenant(application)
        body = await self._token_request(
            application,
            {
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": self._options.redirect_uri,
                "code_verifier": code_verifier,
                "scope": self._scope(application),
            },
        )
        id_token = body.get("id_token")
        if not isinstance(id_token, str) or not id_token:
            raise IdentityProviderError("The identity provider gave no identity token")
        tokens = self._tokens(body, None)
        claims = await self._validate(application, tenant, id_token)
        subject = claims.get("oid") or claims.get("sub")
        if not isinstance(subject, str) or not subject:
            raise AuthenticationError("The identity token is not valid")
        name = claims.get("name")
        email = claims.get("email")
        nonce = claims.get("nonce")
        return LoginResult(
            tokens=tokens,
            user=UserIdentity(
                subject=subject,
                name=name if isinstance(name, str) else None,
                email=email if isinstance(email, str) else None,
            ),
            nonce=nonce if isinstance(nonce, str) else None,
        )

    @override
    async def refresh(
        self, application: ApplicationModel, refresh_token: str
    ) -> IdentityTokens:
        self._tenant(application)
        body = await self._token_request(
            application,
            {
                "grant_type": "refresh_token",
                "refresh_token": refresh_token,
                "scope": self._scope(application),
            },
        )
        return self._tokens(body, refresh_token)

    def _base(self, tenant: str) -> str:
        return f"{self._options.authority.rstrip('/')}/{tenant}"

    async def _fetch_keys(self, tenant: str) -> list[dict[str, Any]]:
        self._last_fetch[tenant] = self._monotonic()
        try:
            response = await self._http.get(
                f"{self._base(tenant)}/discovery/v2.0/keys",
                timeout=self._options.request_timeout.total_seconds(),
                follow_redirects=False,
            )
        except httpx.HTTPError:
            raise IdentityProviderError(
                "The identity provider is not available"
            ) from None
        keys = self._json(response).get("keys")
        if not isinstance(keys, list) or not all(isinstance(k, dict) for k in keys):
            raise IdentityProviderError(
                "The identity provider gave an unexpected response"
            )
        try:
            with contextlib.suppress(NotFoundError):
                await self._cache.remove(f"entra:keys:{tenant}")
            await self._cache.add(
                f"entra:keys:{tenant}", keys, self._options.keys_cache_ttl
            )
        except (ConflictError, OverflowError):
            logger.warning("The signing keys could not be cached")
        return keys

    @staticmethod
    def _json(response: httpx.Response) -> dict[str, Any]:
        if not 200 <= response.status_code < 300:
            raise IdentityProviderError("The identity provider is not available")
        try:
            body = response.json()
        except ValueError:
            raise IdentityProviderError(
                "The identity provider gave an unexpected response"
            ) from None
        if not isinstance(body, dict):
            raise IdentityProviderError(
                "The identity provider gave an unexpected response"
            )
        return body

    @staticmethod
    def _scope(application: ApplicationModel) -> str:
        scopes = application.scopes.split()
        if "openid" not in scopes:
            scopes.insert(0, "openid")
        return " ".join(scopes)

    async def _signing_key(self, tenant: str, kid: str) -> object:
        cached = True
        try:
            keys = await self._cache.get(f"entra:keys:{tenant}", list)
        except (NotFoundError, TypeCastError):
            keys = await self._fetch_keys(tenant)
            cached = False
        jwk = next((key for key in keys if key.get("kid") == kid), None)
        if jwk is None and cached:
            last = self._last_fetch.get(tenant)
            if last is None or self._monotonic() - last >= self.MIN_REFETCH_INTERVAL:
                keys = await self._fetch_keys(tenant)
                jwk = next((key for key in keys if key.get("kid") == kid), None)
        if jwk is None:
            raise AuthenticationError("The identity token is not valid")
        try:
            return jwt.PyJWK.from_dict(jwk).key
        except (jwt.PyJWTError, ValueError):
            raise AuthenticationError("The identity token is not valid") from None

    def _tenant(self, application: ApplicationModel) -> str:
        if not self._TENANT.match(application.tenant_id):
            raise ArgumentError("The tenant of the application is not a valid GUID")
        return application.tenant_id

    async def _token_request(
        self, application: ApplicationModel, data: dict[str, str]
    ) -> dict[str, Any]:
        tenant = self._tenant(application)
        secret = self._configuration.get_secret(application.client_secret_key)
        form = {
            "client_id": application.client_id,
            "client_secret": secret,
            **data,
        }
        try:
            response = await self._http.post(
                f"{self._base(tenant)}/oauth2/v2.0/token",
                data=form,
                timeout=self._options.request_timeout.total_seconds(),
                follow_redirects=False,
            )
        except httpx.HTTPError:
            logger.warning("The identity provider is not reachable")
            raise IdentityProviderError(
                "The identity provider is not available"
            ) from None
        status = response.status_code
        logger.debug(
            "Identity provider answered: grant=%s status=%s", data["grant_type"], status
        )
        if status in (400, 401):
            raise AuthenticationError("The identity provider rejected the request")
        return self._json(response)

    @staticmethod
    def _tokens(body: dict[str, Any], previous_refresh: str | None) -> IdentityTokens:
        access = body.get("access_token")
        expires_in = body.get("expires_in")
        try:
            seconds = int(expires_in)  # type: ignore[arg-type]
        except (TypeError, ValueError, OverflowError):
            raise IdentityProviderError(
                "The identity provider gave an unexpected response"
            ) from None
        if (
            not isinstance(access, str)
            or not access
            or not 0 < seconds <= EntraIdClient.MAX_TOKEN_LIFETIME.total_seconds()
        ):
            raise IdentityProviderError(
                "The identity provider gave an unexpected response"
            )
        lifetime = timedelta(seconds=seconds)
        refresh = body.get("refresh_token")
        return IdentityTokens(
            access_token=access,
            refresh_token=(
                refresh if isinstance(refresh, str) and refresh else previous_refresh
            ),
            lifetime=lifetime,
        )

    async def _validate(
        self, application: ApplicationModel, tenant: str, id_token: str
    ) -> dict[str, Any]:
        invalid = AuthenticationError("The identity token is not valid")
        try:
            header = jwt.get_unverified_header(id_token)
        except jwt.PyJWTError:
            raise invalid from None
        kid = header.get("kid")
        if header.get("alg") != "RS256" or not isinstance(kid, str):
            raise invalid
        key = await self._signing_key(tenant, kid)
        try:
            claims: dict[str, Any] = jwt.decode(
                id_token,
                key,  # type: ignore[arg-type]
                algorithms=["RS256"],
                audience=application.client_id,
                issuer=f"{self._options.authority.rstrip('/')}/{tenant}/v2.0",
                leeway=self._options.clock_skew.total_seconds(),
                options={"require": ["exp", "iat", "iss", "aud"]},
            )
        except jwt.PyJWTError:
            raise invalid from None
        tid = claims.get("tid")
        if not isinstance(tid, str) or tid.lower() != tenant.lower():
            raise invalid
        return claims
