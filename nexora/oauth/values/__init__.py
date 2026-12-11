"""Immutable authentication values: tokens, identities, results and codes."""

from nexora.oauth.values.identity_tokens import IdentityTokens
from nexora.oauth.values.login_result import LoginResult
from nexora.oauth.values.oauth_error_code import OAuthErrorCode
from nexora.oauth.values.session_status import SessionStatus
from nexora.oauth.values.user_identity import UserIdentity
from nexora.oauth.values.user_session import UserSession

__all__ = [
    "IdentityTokens",
    "LoginResult",
    "OAuthErrorCode",
    "SessionStatus",
    "UserIdentity",
    "UserSession",
]
