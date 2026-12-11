from nexora.errors.base_error import BaseError


class NotFoundError(BaseError):
    """Error raised when a requested resource or value does not exist.

    Its code is ``not_found``. The message must not contain secrets or sensitive
    values.

    Args:
        message: The technical description of the error.
    """

    def __init__(self, message: str) -> None:
        super().__init__("not_found", message)
