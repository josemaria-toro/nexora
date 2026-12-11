from nexora.errors.base_error import BaseError


class AuthenticationError(BaseError):
    """Error raised when a credential is rejected.

    It is the error of a code or a refresh token that the identity provider refuses,
    or of a token that is not valid. Its code is ``authentication``. The message
    must not contain the credential.

    Args:
        message: The technical description of the error.
    """

    def __init__(self, message: str) -> None:
        super().__init__("authentication", message)
