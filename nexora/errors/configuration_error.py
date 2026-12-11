from nexora.errors.base_error import BaseError


class ConfigurationError(BaseError):
    """Error raised when a configuration or an option is not valid.

    Its code is ``configuration``. The message must not contain secrets or sensitive
    values.

    Args:
        message: The technical description of the error.
    """

    def __init__(self, message: str) -> None:
        super().__init__("configuration", message)
