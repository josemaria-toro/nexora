from dataclasses import dataclass, field

from nexora.oauth.values.identity_tokens import IdentityTokens
from nexora.oauth.values.user_identity import UserIdentity


@dataclass(frozen=True)
class LoginResult:
    """The result of exchanging an authorization code.

    Args:
        tokens: The tokens.
        user: The user the identity token identifies.
        nonce: The ``nonce`` claim of the identity token, to compare with the one of
            the login. It is left out of the representation.
    """

    tokens: IdentityTokens
    user: UserIdentity
    nonce: str | None = field(repr=False, default=None)
