"""OAuth component: the applications, the sessions and the identity provider client."""

from nexora.oauth.clients import (
    BaseIdentityProviderClient,
    EntraIdClient,
)
from nexora.oauth.middlewares import (
    OAuthSessionMiddleware,
)
from nexora.oauth.models import (
    ApplicationDomainModel,
    ApplicationModel,
    SessionModel,
)
from nexora.oauth.options import (
    EntraIdOptions,
    OAuthRouterOptions,
    OAuthSessionMiddlewareOptions,
    SessionCleanupOptions,
    SessionOptions,
)
from nexora.oauth.processes import (
    SessionCleanup,
)
from nexora.oauth.repositories import (
    ApplicationDomainsRepository,
    ApplicationsRepository,
    SessionsRepository,
)
from nexora.oauth.routers import (
    OAuthEntraIDRouter,
)
from nexora.oauth.services import (
    LoginStart,
    SessionService,
)
from nexora.oauth.values import (
    IdentityTokens,
    LoginResult,
    OAuthErrorCode,
    SessionStatus,
    UserIdentity,
    UserSession,
)

__all__ = [
    "ApplicationDomainModel",
    "ApplicationDomainsRepository",
    "ApplicationModel",
    "ApplicationsRepository",
    "BaseIdentityProviderClient",
    "EntraIdClient",
    "EntraIdOptions",
    "IdentityTokens",
    "LoginResult",
    "LoginStart",
    "OAuthEntraIDRouter",
    "OAuthErrorCode",
    "OAuthRouterOptions",
    "OAuthSessionMiddleware",
    "OAuthSessionMiddlewareOptions",
    "SessionCleanup",
    "SessionCleanupOptions",
    "SessionModel",
    "SessionOptions",
    "SessionService",
    "SessionStatus",
    "SessionsRepository",
    "UserIdentity",
    "UserSession",
]
