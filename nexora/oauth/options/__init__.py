"""Settings of the OAuth component, validated and readable from the configuration."""

from nexora.oauth.options.entra_id_options import EntraIdOptions
from nexora.oauth.options.oauth_router_options import OAuthRouterOptions
from nexora.oauth.options.oauth_session_middleware_options import (
    OAuthSessionMiddlewareOptions,
)
from nexora.oauth.options.session_cleanup_options import SessionCleanupOptions
from nexora.oauth.options.session_options import SessionOptions

__all__ = [
    "EntraIdOptions",
    "OAuthRouterOptions",
    "OAuthSessionMiddlewareOptions",
    "SessionCleanupOptions",
    "SessionOptions",
]
