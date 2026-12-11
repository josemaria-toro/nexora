from dataclasses import dataclass, field
from typing import Self
from uuid import UUID

from starlette.requests import HTTPConnection

from nexora.errors import AuthenticationError

STATE_KEY = "oauth_session"


@dataclass(frozen=True)
class UserSession:
    """The authenticated session of a request, given by the session middleware.

    Args:
        session_id: The identifier of the session.
        application_id: The identifier of the application.
        subject: The identifier of the user in the identity provider.
        name: The name of the user, if known.
        email: The email of the user, if known.
        access_token: The access token, to call other services on behalf of the
            user. It is left out of the representation.
    """

    session_id: UUID
    application_id: UUID
    subject: str
    name: str | None
    email: str | None
    access_token: str = field(repr=False)

    @classmethod
    def of(cls, request: HTTPConnection) -> Self:
        """Return the session of a request; it can be used as a FastAPI dependency.

        Args:
            request: The request.

        Returns:
            The session.

        Raises:
            AuthenticationError: If the request has no session, as in an exempt route.
        """
        value = request.scope.get("state", {}).get(STATE_KEY)
        if not isinstance(value, cls):
            raise AuthenticationError("The request has no session")
        return value
