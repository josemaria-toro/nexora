from nexora.errors.base_error import BaseError


class TypeCastError(BaseError):
    """Error raised when a value does not have the expected type.

    The value is not of, or cannot be converted to, the expected type.

    Its code is ``type_cast``. The message must not contain secrets or sensitive
    values.

    Args:
        message: The technical description of the error.
    """

    def __init__(self, message: str) -> None:
        super().__init__("type_cast", message)
