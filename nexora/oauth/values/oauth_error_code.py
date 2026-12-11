from enum import StrEnum


class OAuthErrorCode(StrEnum):
    """The codes the router answers with when a request fails.

    The first three go in the body of a ``400`` answer, ``TOO_MANY_LOGINS`` in a
    ``429`` one, ``UNAUTHENTICATED`` in the ``401`` of the session middleware,
    ``INTERNAL_ERROR`` also in a ``500`` one, and the rest in the redirect to the
    error URL of the application.
    """

    ACCESS_DENIED = "ACCESS_DENIED"
    IDP_UNAVAILABLE = "IDP_UNAVAILABLE"
    INTERNAL_ERROR = "INTERNAL_ERROR"
    INVALID_CLIENT = "INVALID_CLIENT"
    INVALID_REDIRECT_URL = "INVALID_REDIRECT_URL"
    INVALID_STATE = "INVALID_STATE"
    INVALID_TOKEN = "INVALID_TOKEN"  # noqa: S105
    TOKEN_EXCHANGE_FAILED = "TOKEN_EXCHANGE_FAILED"  # noqa: S105
    TOO_MANY_LOGINS = "TOO_MANY_LOGINS"
    UNAUTHENTICATED = "UNAUTHENTICATED"
