import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Self
from uuid import UUID

from starlette.requests import HTTPConnection

from nexora.errors import AuthenticationError

logger = logging.getLogger(__name__)

STATE_KEY = "oauth_session"


@dataclass(frozen=True)
class UserSession:
    """The authenticated session of a request, given by the session middleware.

    Args:
        session_id: The identifier of the session.
        application_id: The identifier of the application.
        subject: The identifier of the user in the identity provider.
        name: The name of the user, if known.
        email: The email of the user, if known. It is informational: the identity
            provider does not verify it, so it must not be used to link accounts or
            to authorize; the subject is the stable identifier.
        access_token: The access token, to call other services on behalf of the
            user. It is left out of the representation.
        access_token_expires_at: When the access token expires. A session without a
            refresh token, or whose refresh failed, can carry an expired token:
            callers should compare it with the current time.
    """

    session_id: UUID
    application_id: UUID
    subject: str
    name: str | None
    email: str | None
    access_token: str = field(repr=False)
    access_token_expires_at: datetime | None = None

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
            logger.warning("The request has no session")
            raise AuthenticationError("The request has no session")
        logger.debug("Session of the request: id=%s", value.session_id)
        return value
