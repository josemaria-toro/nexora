import base64
import hashlib
import logging
import time
from collections.abc import Awaitable, Callable
from datetime import timedelta
from urllib.parse import parse_qs, urlparse

import httpx
import jwt
import pytest

from nexora.errors import (
    ArgumentError,
    AuthenticationError,
    ConflictError,
    IdentityProviderError,
    TypeCastError,
)
from nexora.oauth import BaseIdentityProviderClient, EntraIdClient
from tests.oauth.conftest import CLIENT_SECRET, entra_application
from tests.oauth.fake_entra_id import AUTHORITY, CLIENT_ID, TENANT, FakeEntraId, new_key

Setup = tuple[EntraIdClient, FakeEntraId, list[float]]
VERIFIER = "v" * 64


def challenge(verifier: str) -> str:
    digest = hashlib.sha256(verifier.encode()).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode()


# --- authorization URL -----------------------------------------------------------


def test_it_is_an_identity_provider_client(entra_client: Setup) -> None:
    assert isinstance(entra_client[0], BaseIdentityProviderClient)


def test_the_authorization_url_has_every_parameter(entra_client: Setup) -> None:
    client, _, _ = entra_client

    url = urlparse(
        client.authorization_url(
            entra_application(), "the-state", "the-nonce", VERIFIER
        )
    )
    query = {k: v[0] for k, v in parse_qs(url.query).items()}

    assert (
        f"{url.scheme}://{url.netloc}{url.path}"
        == f"{AUTHORITY}/{TENANT}/oauth2/v2.0/authorize"
    )
    assert query == {
        "client_id": CLIENT_ID,
        "response_type": "code",
        "redirect_uri": "https://api.example.test/api/v1/oauth/callback",
        "response_mode": "query",
        "scope": "openid profile offline_access",
        "state": "the-state",
        "nonce": "the-nonce",
        "code_challenge": challenge(VERIFIER),
        "code_challenge_method": "S256",
    }
    assert "=" not in query["code_challenge"]


def test_openid_is_always_requested(entra_client: Setup) -> None:
    client, _, _ = entra_client

    url = client.authorization_url(
        entra_application(scopes="profile"), "s", "n", VERIFIER
    )

    assert parse_qs(urlparse(url).query)["scope"] == ["openid profile"]


@pytest.mark.parametrize(
    "tenant",
    [
        "common",
        "organizations",
        "contoso.onmicrosoft.com",
        "../evil",
        f"{TENANT}/x",
        "",
    ],
)
async def test_a_tenant_that_is_not_a_guid_is_rejected(
    entra_client: Setup, tenant: str
) -> None:
    client, entra, _ = entra_client
    application = entra_application(tenant_id=tenant)

    with pytest.raises(ArgumentError):
        client.authorization_url(application, "s", "n", VERIFIER)
    with pytest.raises(ArgumentError):
        await client.exchange_code(application, "code", VERIFIER)
    with pytest.raises(ArgumentError):
        await client.refresh(application, "refresh")
    assert entra.requests == []


# --- exchange the code -----------------------------------------------------------


async def test_a_successful_exchange_gives_tokens_user_and_nonce(
    entra_client: Setup,
) -> None:
    client, entra, _ = entra_client

    result = await client.exchange_code(entra_application(), "the-code", VERIFIER)

    assert result.tokens.access_token == "access-token-value"
    assert result.tokens.refresh_token == entra.refresh_token
    assert result.tokens.lifetime == timedelta(seconds=3599)
    assert result.user.subject == "user-oid"
    assert result.user.name == "Ada Lovelace"
    assert result.user.email == "ada@example.com"
    assert result.nonce == "the-nonce"
    form = entra.forms()[0]
    assert form["grant_type"] == "authorization_code"
    assert form["code"] == "the-code"
    assert form["code_verifier"] == VERIFIER
    assert form["client_id"] == CLIENT_ID
    assert form["client_secret"] == CLIENT_SECRET
    request = entra.requests[0]
    assert str(request.url) == f"{AUTHORITY}/{TENANT}/oauth2/v2.0/token"


async def test_the_subject_falls_back_to_sub_and_the_user_name_is_not_an_email(
    entra_client: Setup,
) -> None:
    client, entra, _ = entra_client
    claims = entra.claims(
        oid=None, email=None, name=None, preferred_username="ada@corp.test"
    )
    entra.token_body = {
        "access_token": "a",
        "expires_in": 60,
        "id_token": entra.sign(claims),
    }

    result = await client.exchange_code(entra_application(), "code", VERIFIER)

    assert result.user.subject == "user-sub"
    assert result.user.email is None
    assert result.user.name is None
    assert result.tokens.refresh_token is None


async def test_a_token_without_subject_is_rejected(entra_client: Setup) -> None:
    client, entra, _ = entra_client
    entra.token_body = {
        "access_token": "a",
        "expires_in": 60,
        "id_token": entra.sign(entra.claims(oid=None, sub=None)),
    }

    with pytest.raises(AuthenticationError):
        await client.exchange_code(entra_application(), "code", VERIFIER)


@pytest.mark.parametrize("status", [400, 401])
async def test_a_rejected_code_is_an_authentication_error(
    entra_client: Setup, status: int
) -> None:
    client, entra, _ = entra_client
    entra.token_status = status
    entra.token_body = {"error": "invalid_grant", "error_description": "details"}

    with pytest.raises(AuthenticationError) as raised:
        await client.exchange_code(entra_application(), "code", VERIFIER)

    assert "details" not in raised.value.message


@pytest.mark.parametrize("status", [302, 403, 429, 500, 503])
async def test_a_provider_failure_is_an_identity_provider_error(
    entra_client: Setup, status: int
) -> None:
    client, entra, _ = entra_client
    entra.token_status = status

    with pytest.raises(IdentityProviderError):
        await client.exchange_code(entra_application(), "code", VERIFIER)


@pytest.mark.parametrize(
    "error", [httpx.ConnectError("boom"), httpx.ReadTimeout("slow")]
)
async def test_a_network_failure_is_an_identity_provider_error(
    entra_client: Setup, error: Exception
) -> None:
    client, entra, _ = entra_client
    entra.error = error

    with pytest.raises(IdentityProviderError):
        await client.exchange_code(entra_application(), "code", VERIFIER)


@pytest.mark.parametrize(
    "body",
    [
        "not json",
        "[1, 2]",
        {"expires_in": 60, "id_token": "x"},
        {"access_token": "a", "expires_in": "soon", "id_token": "x"},
        {"access_token": "a", "expires_in": 0, "id_token": "x"},
        {"access_token": "a", "expires_in": 86401, "id_token": "x"},
        {"access_token": "a", "expires_in": 10**300, "id_token": "x"},
        {"access_token": "a", "expires_in": 1e300, "id_token": "x"},
        {"access_token": "a", "expires_in": 60},
    ],
)
async def test_an_unexpected_response_is_an_identity_provider_error(
    entra_client: Setup, body: object
) -> None:
    client, entra, _ = entra_client
    entra.token_body = body  # type: ignore[assignment]

    with pytest.raises(IdentityProviderError):
        await client.exchange_code(entra_application(), "code", VERIFIER)


# --- identity token ---------------------------------------------------------------


async def exchange_with(setup: Setup, id_token: str) -> None:
    client, entra, _ = setup
    entra.token_body = {"access_token": "a", "expires_in": 60, "id_token": id_token}
    await client.exchange_code(entra_application(), "code", VERIFIER)


async def test_another_algorithm_is_rejected(entra_client: Setup) -> None:
    _, entra, _ = entra_client
    forged = jwt.encode(
        entra.claims(), "x" * 64, algorithm="HS256", headers={"kid": "key-1"}
    )
    unsigned = jwt.encode(
        entra.claims(), "", algorithm="none", headers={"kid": "key-1"}
    )

    for token in (forged, unsigned):
        with pytest.raises(AuthenticationError):
            await exchange_with(entra_client, token)


@pytest.mark.parametrize(
    "overrides",
    [
        {"iss": "https://evil.example.test/x/v2.0"},
        {"aud": "another-client"},
        {"tid": "99999999-2222-3333-4444-555555555555"},
        {"tid": None},
        {"exp": 1},
        {"iat": None},
    ],
)
async def test_a_token_with_wrong_claims_is_rejected(
    entra_client: Setup, overrides: dict[str, object]
) -> None:
    _, entra, _ = entra_client

    with pytest.raises(AuthenticationError):
        await exchange_with(entra_client, entra.sign(entra.claims(**overrides)))


async def test_the_clock_skew_is_tolerated(entra_client: Setup) -> None:
    _, entra, _ = entra_client

    await exchange_with(
        entra_client, entra.sign(entra.claims(exp=int(time.time()) - 30))
    )


async def test_a_bad_signature_is_rejected(entra_client: Setup) -> None:
    _, entra, _ = entra_client

    with pytest.raises(AuthenticationError):
        await exchange_with(entra_client, entra.sign(key=new_key()))


@pytest.mark.parametrize("token", ["garbage", "a.b.c"])
async def test_a_malformed_token_is_rejected(entra_client: Setup, token: str) -> None:
    with pytest.raises(AuthenticationError):
        await exchange_with(entra_client, token)


async def test_a_token_without_key_identifier_is_rejected(entra_client: Setup) -> None:
    _, entra, _ = entra_client

    with pytest.raises(AuthenticationError):
        await exchange_with(entra_client, entra.sign(kid=None))


# --- signing keys -------------------------------------------------------------------


def failing(error: Exception) -> Callable[..., Awaitable[None]]:
    """An asynchronous function that always raises the given error."""

    async def raiser(*_: object, **__: object) -> None:
        raise error

    return raiser


@pytest.mark.parametrize("error", [ConflictError("x"), OverflowError("x")])
async def test_a_failing_cache_write_does_not_fail_the_login(
    entra_client: Setup,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    error: Exception,
) -> None:
    client, entra, _ = entra_client
    monkeypatch.setattr(client._cache, "add", failing(error))

    with caplog.at_level(logging.WARNING):
        await client.exchange_code(entra_application(), "one", VERIFIER)

    assert entra.key_requests() == 1
    assert "The signing keys could not be cached" in caplog.text


async def test_a_cached_element_of_another_type_is_a_miss(
    entra_client: Setup, monkeypatch: pytest.MonkeyPatch
) -> None:
    client, entra, _ = entra_client
    monkeypatch.setattr(client._cache, "get", failing(TypeCastError("x")))

    await client.exchange_code(entra_application(), "one", VERIFIER)

    assert entra.key_requests() == 1


async def test_the_keys_are_cached(entra_client: Setup) -> None:
    client, entra, _ = entra_client

    await client.exchange_code(entra_application(), "one", VERIFIER)
    await client.exchange_code(entra_application(), "two", VERIFIER)

    assert entra.key_requests() == 1
    keys_request = next(r for r in entra.requests if r.method == "GET")
    assert str(keys_request.url) == f"{AUTHORITY}/{TENANT}/discovery/v2.0/keys"


async def test_a_rotated_key_is_fetched_again(entra_client: Setup) -> None:
    client, entra, now = entra_client
    await client.exchange_code(entra_application(), "one", VERIFIER)
    entra.keys["key-2"] = new_key()
    now[0] += 31

    await exchange_with(entra_client, entra.sign(kid="key-2"))

    assert entra.key_requests() == 2


async def test_the_keys_are_not_fetched_again_too_soon(entra_client: Setup) -> None:
    client, entra, now = entra_client
    await client.exchange_code(entra_application(), "one", VERIFIER)
    entra.keys["key-2"] = new_key()
    now[0] += 5

    with pytest.raises(AuthenticationError):
        await exchange_with(entra_client, entra.sign(kid="key-2"))

    assert entra.key_requests() == 1


async def test_an_unknown_key_is_rejected_after_one_more_fetch(
    entra_client: Setup,
) -> None:
    client, entra, now = entra_client
    await client.exchange_code(entra_application(), "one", VERIFIER)
    now[0] += 31

    with pytest.raises(AuthenticationError):
        await exchange_with(entra_client, entra.sign(kid="missing", key=new_key()))

    assert entra.key_requests() == 2


@pytest.mark.parametrize("keys_body", [{"keys": "no"}, {"keys": [1]}, {}, [1], "no"])
async def test_an_unexpected_keys_response_is_an_identity_provider_error(
    entra_client: Setup, keys_body: object
) -> None:
    client, entra, _ = entra_client
    entra.keys_body = keys_body

    with pytest.raises(IdentityProviderError):
        await client.exchange_code(entra_application(), "code", VERIFIER)


async def test_a_keys_failure_is_an_identity_provider_error(
    entra_client: Setup,
) -> None:
    client, entra, _ = entra_client
    entra.keys_status = 500

    with pytest.raises(IdentityProviderError):
        await client.exchange_code(entra_application(), "code", VERIFIER)


async def test_an_unreachable_keys_endpoint_is_an_identity_provider_error(
    entra_client: Setup,
) -> None:
    client, entra, _ = entra_client
    handle = entra.handle

    def keys_unreachable(request: httpx.Request) -> httpx.Response:
        if request.method == "GET":
            raise httpx.ConnectError("boom")
        return handle(request)

    client._http = httpx.AsyncClient(transport=httpx.MockTransport(keys_unreachable))

    with pytest.raises(IdentityProviderError):
        await client.exchange_code(entra_application(), "code", VERIFIER)
    await client._http.aclose()


async def test_an_invalid_key_is_an_authentication_error(entra_client: Setup) -> None:
    client, entra, _ = entra_client
    entra.keys_body = {"keys": [{"kid": "key-1", "kty": "unknown"}]}

    with pytest.raises(AuthenticationError):
        await client.exchange_code(entra_application(), "code", VERIFIER)


# --- refresh ------------------------------------------------------------------------


async def test_a_refresh_gives_the_new_tokens(entra_client: Setup) -> None:
    client, entra, _ = entra_client
    entra.token_body = {
        "access_token": "new-access",
        "refresh_token": "new-refresh",
        "expires_in": 1800,
    }

    tokens = await client.refresh(entra_application(), "old-refresh")

    assert tokens.access_token == "new-access"
    assert tokens.refresh_token == "new-refresh"
    assert tokens.lifetime == timedelta(seconds=1800)
    form = entra.forms()[0]
    assert form["grant_type"] == "refresh_token"
    assert form["refresh_token"] == "old-refresh"
    assert form["client_secret"] == CLIENT_SECRET


async def test_a_refresh_keeps_the_refresh_token_when_none_is_issued(
    entra_client: Setup,
) -> None:
    client, entra, _ = entra_client
    entra.token_body = {"access_token": "new-access", "expires_in": 1800}

    tokens = await client.refresh(entra_application(), "old-refresh")

    assert tokens.refresh_token == "old-refresh"


async def test_a_rejected_refresh_token_is_an_authentication_error(
    entra_client: Setup,
) -> None:
    client, entra, _ = entra_client
    entra.token_status = 400
    entra.token_body = {"error": "invalid_grant"}

    with pytest.raises(AuthenticationError):
        await client.refresh(entra_application(), "old-refresh")


async def test_a_refresh_failure_is_an_identity_provider_error(
    entra_client: Setup,
) -> None:
    client, entra, _ = entra_client
    entra.token_status = 503

    with pytest.raises(IdentityProviderError):
        await client.refresh(entra_application(), "old-refresh")


# --- credentials never leak ------------------------------------------------


async def test_no_credential_reaches_the_errors_the_logs_or_the_representations(
    entra_client: Setup, caplog: pytest.LogCaptureFixture
) -> None:
    client, entra, _ = entra_client
    caplog.set_level(logging.DEBUG)
    result = await client.exchange_code(
        entra_application(), "recognisable-code", VERIFIER
    )
    await client.refresh(entra_application(), "recognisable-refresh")
    messages: list[str] = []
    entra.token_status = 400
    entra.token_body = {"error": "recognisable-provider-text"}
    for call in (
        client.exchange_code(entra_application(), "recognisable-code", VERIFIER),
        client.refresh(entra_application(), "recognisable-refresh"),
    ):
        with pytest.raises(AuthenticationError) as raised:
            await call
        messages.append(raised.value.message)
    entra.token_status = 503
    with pytest.raises(IdentityProviderError) as raised_provider:
        await client.refresh(entra_application(), "recognisable-refresh")
    messages.append(raised_provider.value.message)

    secrets = (
        CLIENT_SECRET,
        "recognisable-code",
        "recognisable-refresh",
        "recognisable-provider-text",
        VERIFIER,
        "access-token-value",
        entra.refresh_token,
        "ada@example.com",
        "Ada Lovelace",
        "the-nonce",
    )
    texts = [caplog.text, repr(result), *messages]
    for secret in secrets:
        for text in texts:
            assert secret not in text


def test_an_infinite_lifetime_is_an_identity_provider_error() -> None:
    with pytest.raises(IdentityProviderError):
        EntraIdClient._tokens({"access_token": "a", "expires_in": float("inf")}, None)
