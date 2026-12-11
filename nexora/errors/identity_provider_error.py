from nexora.errors.base_error import BaseError


class IdentityProviderError(BaseError):
    """Error raised when an identity provider cannot be reached or fails.

    Its code is ``identity_provider``. The message must not contain tokens, codes,
    secrets or the response of the provider.

    Args:
        message: The technical description of the error.
    """

    def __init__(self, message: str) -> None:
        super().__init__("identity_provider", message)
