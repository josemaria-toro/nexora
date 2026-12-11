from nexora.errors.base_error import BaseError


class ArgumentError(BaseError):
    """Error raised when the value of an argument is not valid.

    Its code is ``argument``. The message names the argument and must not contain
    secrets or sensitive values.

    Args:
        message: The technical description of the error.
    """

    def __init__(self, message: str) -> None:
        super().__init__("argument", message)
