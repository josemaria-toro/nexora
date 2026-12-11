from dataclasses import dataclass, field
from datetime import timedelta


@dataclass(frozen=True)
class IdentityTokens:
    """The tokens an identity provider issues.

    The tokens are left out of the representation.

    Args:
        access_token: The access token.
        refresh_token: The refresh token, or ``None`` when none was issued.
        lifetime: How long the access token is valid from now.
    """

    access_token: str = field(repr=False)
    refresh_token: str | None = field(repr=False)
    lifetime: timedelta
