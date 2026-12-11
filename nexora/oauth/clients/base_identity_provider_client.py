from abc import ABC, abstractmethod

from nexora.oauth.models.application_model import ApplicationModel
from nexora.oauth.values.identity_tokens import IdentityTokens
from nexora.oauth.values.login_result import LoginResult


class BaseIdentityProviderClient(ABC):
    """Contract of an identity provider that authenticates with Authorization Code.

    The implementation never exposes tokens, codes, secrets or the responses of the
    provider in a message, a log record or a representation.
    """

    @abstractmethod
    def authorization_url(
        self, application: ApplicationModel, state: str, nonce: str, code_verifier: str
    ) -> str:
        """Build the URL the user is sent to in order to authenticate.

        Args:
            application: The application that authenticates.
            state: The random state of the request.
            nonce: The random nonce of the request.
            code_verifier: The PKCE code verifier, of which the challenge is sent.

        Returns:
            The authorization URL.

        Raises:
            ArgumentError: If the application cannot be used to build the URL.
        """

    @abstractmethod
    async def exchange_code(
        self, application: ApplicationModel, code: str, code_verifier: str
    ) -> LoginResult:
        """Exchange an authorization code for the tokens and the identity of the user.

        Args:
            application: The application that authenticates.
            code: The authorization code.
            code_verifier: The PKCE code verifier of the request.

        Returns:
            The tokens, the user and the nonce of the identity token.

        Raises:
            AuthenticationError: If the provider rejects the code or the identity
                token is not valid.
            IdentityProviderError: If the provider cannot be reached or fails.
        """

    @abstractmethod
    async def refresh(
        self, application: ApplicationModel, refresh_token: str
    ) -> IdentityTokens:
        """Refresh the tokens with a refresh token.

        Args:
            application: The application that authenticates.
            refresh_token: The refresh token.

        Returns:
            The new tokens; the refresh token is the given one when the provider
            issues none.

        Raises:
            AuthenticationError: If the provider rejects the refresh token.
            IdentityProviderError: If the provider cannot be reached or fails.
        """
