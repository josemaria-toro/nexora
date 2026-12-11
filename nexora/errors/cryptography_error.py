from nexora.errors.base_error import BaseError


class CryptographyError(BaseError):
    """Error raised when a cryptographic operation fails.

    It is the error of any failure related to cryptography, such as encrypting or
    decrypting a secret. Its code is ``cryptography``. The message must not contain
    keys, secrets or encrypted text.

    Args:
        message: The technical description of the error.
    """

    def __init__(self, message: str) -> None:
        super().__init__("cryptography", message)
