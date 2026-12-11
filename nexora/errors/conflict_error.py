from nexora.errors.base_error import BaseError


class ConflictError(BaseError):
    """Error raised when an operation conflicts with the current state.

    For example, creating something that already exists.

    Its code is ``conflict``. The message must not contain secrets or sensitive
    values.

    Args:
        message: The technical description of the error.
    """

    def __init__(self, message: str) -> None:
        super().__init__("conflict", message)
