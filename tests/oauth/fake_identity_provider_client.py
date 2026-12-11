from collections.abc import Callable
from datetime import timedelta
from typing import override

from nexora.oauth import (
    ApplicationModel,
    BaseIdentityProviderClient,
    IdentityTokens,
    LoginResult,
    UserIdentity,
)

ACCESS_TOKEN = "recognisable-access-token"
REFRESH_TOKEN = "recognisable-refresh-token"
NEW_ACCESS_TOKEN = "recognisable-new-access-token"


class FakeIdentityProviderClient(BaseIdentityProviderClient):
    """Identity provider of the router tests: it records what the router asks for."""

    def __init__(self) -> None:
        self.error: Exception | None = None
        self.authorization_error: Exception | None = None
        self.subject = "user-1"
        self.nonce_override: str | None = None
        self.omit_nonce = False
        self.refresh_error: Exception | None = None
        self.refresh_lifetime = timedelta(hours=1)
        self.refreshes: list[str] = []
        self.on_refresh: Callable[[], None] | None = None
        self.on_exchange: Callable[[], None] | None = None
        self.requests: list[tuple[str, str, str]] = []
        self.exchanges: list[tuple[str, str]] = []

    @override
    def authorization_url(
        self, application: ApplicationModel, state: str, nonce: str, code_verifier: str
    ) -> str:
        if self.authorization_error is not None:
            raise self.authorization_error
        self.requests.append((state, nonce, code_verifier))
        return f"https://idp.example.test/authorize?client={application.client_id}"

    @override
    async def exchange_code(
        self, application: ApplicationModel, code: str, code_verifier: str
    ) -> LoginResult:
        self.exchanges.append((code, code_verifier))
        if self.on_exchange is not None:
            self.on_exchange()
        if self.error is not None:
            raise self.error
        nonce = None if self.omit_nonce else self.nonce_override
        nonce = nonce or (None if self.omit_nonce else self.requests[-1][1])
        return LoginResult(
            tokens=IdentityTokens(
                access_token=ACCESS_TOKEN,
                refresh_token=REFRESH_TOKEN,
                lifetime=timedelta(hours=1),
            ),
            user=UserIdentity(
                subject=self.subject, name="Ada", email="ada@example.com"
            ),
            nonce=nonce,
        )

    @override
    async def refresh(
        self, application: ApplicationModel, refresh_token: str
    ) -> IdentityTokens:
        self.refreshes.append(refresh_token)
        if self.on_refresh is not None:
            self.on_refresh()
        if self.refresh_error is not None:
            raise self.refresh_error
        return IdentityTokens(
            access_token=NEW_ACCESS_TOKEN,
            refresh_token=None,
            lifetime=self.refresh_lifetime,
        )
