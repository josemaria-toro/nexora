"""OAuth component: applications, sessions and the identity provider contract."""

from nexora.oauth.clients import (
    BaseIdentityProviderClient,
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
    "IdentityTokens",
    "LoginResult",
    "LoginStart",
    "OAuthErrorCode",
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
