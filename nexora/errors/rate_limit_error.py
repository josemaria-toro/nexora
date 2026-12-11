from nexora.errors.base_error import BaseError


class RateLimitError(BaseError):
    """Error raised when a client exceeds the limit of something it may create.

    For example, starting more logins than allowed while they are still pending.

    Its code is ``rate_limit``. The message must not contain secrets or sensitive
    values.

    Args:
        message: The technical description of the error.
    """

    def __init__(self, message: str) -> None:
        super().__init__("rate_limit", message)
