import logging
from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import timedelta
from types import TracebackType
from typing import Any, Self
from urllib.parse import parse_qs, urlsplit
from uuid import UUID

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import select

from nexora.cryptography import Aes256GcmCipher
from nexora.errors import AuthenticationError, IdentityProviderError
from nexora.oauth import (
    ApplicationDomainModel,
    ApplicationDomainsRepository,
    ApplicationsRepository,
    OAuthEntraIDRouter,
    OAuthRouterOptions,
    SessionModel,
    SessionOptions,
    SessionStatus,
)
from nexora.persistence import Database, UnitOfWork
from tests.fakes.fake_utc_clock import FakeUtcClock
from tests.oauth.conftest import application
from tests.oauth.fake_identity_provider_client import (
    ACCESS_TOKEN,
    REFRESH_TOKEN,
    FakeIdentityProviderClient,
)

HOME = "https://app.example.com/home"
COOKIE = "__Host-session"
BINDING = "login-binding"
ROUTER_UNIT_OF_WORK = "nexora.oauth.routers.oauth_entra_id_router.UnitOfWork"


@dataclass
class Seed:
    application_id: UUID
    other_id: UUID


@pytest.fixture
async def seed(database: Database, clock: FakeUtcClock) -> Seed:
    async with UnitOfWork(database) as unit:
        applications = ApplicationsRepository(unit.session, clock)
        domains = ApplicationDomainsRepository(unit.session, clock)
        first = await applications.insert(application("client-1", "App 1"))
        other = await applications.insert(application("client-2", "App 2"))
        disabled = application("client-off", "Disabled")
        disabled.is_enabled = False
        off = await applications.insert(disabled)
        for owner, origin in (
            (first.id, "https://app.example.com"),
            (first.id, "http://localhost:3000"),
            (first.id, "https://[::1]:8443"),
            (other.id, "https://other.example.com"),
            (off.id, "https://app.example.com"),
        ):
            await domains.insert(
                ApplicationDomainModel(application_id=owner, origin=origin)
            )
    return Seed(first.id, other.id)


@pytest.fixture
def idp() -> FakeIdentityProviderClient:
    return FakeIdentityProviderClient()


def build_app(
    database: Database,
    cipher: Aes256GcmCipher,
    idp: FakeIdentityProviderClient,
    options: SessionOptions,
    clock: FakeUtcClock,
    router_options: OAuthRouterOptions | None = None,
) -> FastAPI:
    app = FastAPI()
    app.include_router(
        OAuthEntraIDRouter(database, cipher, idp, options, router_options, clock)
    )
    return app


@pytest.fixture
async def http(
    database: Database,
    cipher: Aes256GcmCipher,
    idp: FakeIdentityProviderClient,
    options: SessionOptions,
    clock: FakeUtcClock,
    seed: Seed,
) -> AsyncIterator[httpx.AsyncClient]:
    app = build_app(database, cipher, idp, options, clock)
    transport = httpx.ASGITransport(app)
    async with httpx.AsyncClient(transport=transport, base_url="https://api.test") as c:
        yield c


async def sessions_of(database: Database) -> list[SessionModel]:
    async with UnitOfWork(database) as unit:
        return list((await unit.session.scalars(select(SessionModel))).all())


async def start(
    http: httpx.AsyncClient,
    idp: FakeIdentityProviderClient,
    client_id: str = "client-1",
    redirect_url: str = HOME,
) -> str:
    """Log in and return the state the router sent to the identity provider."""
    response = await http.get(
        "/api/v1/oauth/login",
        params={"clientId": client_id, "redirectUrl": redirect_url},
    )
    assert response.status_code == 302
    return idp.requests[-1][0]


async def finish(http: httpx.AsyncClient, state: str, **extra: str) -> httpx.Response:
    params = {"code": "the-code", "state": state, **extra}
    return await http.get("/api/v1/oauth/callback", params=params)


def error_code(response: httpx.Response) -> str:
    return parse_qs(urlsplit(response.headers["location"]).query)["errorCode"][0]


# --- login ---------------------------------------------------------------


async def test_a_login_starts_and_redirects_to_the_identity_provider(
    http: httpx.AsyncClient, idp: FakeIdentityProviderClient, database: Database
) -> None:
    response = await http.get(
        "/api/v1/oauth/login", params={"clientId": "client-1", "redirectUrl": HOME}
    )

    assert response.status_code == 302
    assert response.headers["location"].startswith("https://idp.example.test/")
    assert response.headers["cache-control"] == "no-store"
    (stored,) = await sessions_of(database)
    assert stored.status == SessionStatus.PENDING
    assert stored.redirect_url == HOME
    assert stored.ip_address == "127.0.0.1"
    assert len(idp.requests) == 1


@pytest.mark.parametrize(
    "params",
    [
        {},
        {"redirectUrl": HOME},
        {"clientId": "unknown", "redirectUrl": HOME},
        {"clientId": "client-off", "redirectUrl": HOME},
    ],
)
async def test_a_client_that_cannot_log_in_is_rejected(
    http: httpx.AsyncClient, database: Database, params: dict[str, str]
) -> None:
    response = await http.get("/api/v1/oauth/login", params=params)

    assert response.status_code == 400
    assert response.json() == {"errorCode": "INVALID_CLIENT"}
    assert response.headers["cache-control"] == "no-store"
    assert await sessions_of(database) == []


@pytest.mark.parametrize(
    "redirect_url",
    [
        None,
        "",
        "not a url",
        "http://app.example.com/home",
        "ftp://app.example.com/home",
        "https://user:pass@app.example.com/home",
        "https://evil.example.com/home",
        "https://app.example.com.evil.example.com/home",
        "https://app.example.com:8443/home",
        "https://app.example.com:99999/home",
        "https:///home",
    ],
)
async def test_a_redirect_url_that_cannot_be_returned_to_is_rejected(
    http: httpx.AsyncClient, database: Database, redirect_url: str | None
) -> None:
    params = {"clientId": "client-1"}
    if redirect_url is not None:
        params["redirectUrl"] = redirect_url

    response = await http.get("/api/v1/oauth/login", params=params)

    assert response.status_code == 400
    assert response.json() == {"errorCode": "INVALID_REDIRECT_URL"}
    assert await sessions_of(database) == []


async def test_the_origin_of_another_application_is_not_accepted(
    http: httpx.AsyncClient,
) -> None:
    response = await http.get(
        "/api/v1/oauth/login",
        params={"clientId": "client-1", "redirectUrl": "https://other.example.com/x"},
    )

    assert response.json() == {"errorCode": "INVALID_REDIRECT_URL"}


@pytest.mark.parametrize(
    ("url", "stored"),
    [
        (
            "https://APP.example.com:443/home#fragment",
            "https://APP.example.com:443/home",
        ),
        ("http://localhost:3000/home?a=1", "http://localhost:3000/home?a=1"),
        ("https://[::1]:8443/home", "https://[::1]:8443/home"),
    ],
)
async def test_a_registered_origin_is_normalised_and_accepted(
    http: httpx.AsyncClient,
    idp: FakeIdentityProviderClient,
    database: Database,
    url: str,
    stored: str,
) -> None:
    await start(http, idp, redirect_url=url)

    (session,) = await sessions_of(database)
    assert session.redirect_url == stored


async def test_the_login_is_rolled_back_when_it_fails(
    http: httpx.AsyncClient,
    idp: FakeIdentityProviderClient,
    database: Database,
    caplog: pytest.LogCaptureFixture,
) -> None:
    idp.authorization_error = ValueError("secret detail")

    response = await http.get(
        "/api/v1/oauth/login", params={"clientId": "client-1", "redirectUrl": HOME}
    )

    assert response.status_code == 500
    assert response.json() == {"errorCode": "INTERNAL_ERROR"}
    assert "secret detail" not in response.text
    assert "secret detail" not in caplog.text
    assert await sessions_of(database) == []


async def test_the_login_sets_a_short_lived_cookie_bound_to_the_callback_path(
    http: httpx.AsyncClient,
    idp: FakeIdentityProviderClient,
    database: Database,
    options: SessionOptions,
) -> None:
    response = await http.get(
        "/api/v1/oauth/login", params={"clientId": "client-1", "redirectUrl": HOME}
    )

    cookie = response.headers["set-cookie"].lower()
    assert cookie.startswith(f"{BINDING}=")
    for attribute in ("httponly", "secure", "samesite=lax"):
        assert attribute in cookie
    assert "path=/api/v1/oauth/callback" in cookie
    assert f"max-age={int(options.login_timeout.total_seconds())}" in cookie
    assert "domain" not in cookie
    (stored,) = await sessions_of(database)
    value = response.cookies[BINDING]
    assert stored.browser_binding_hash is not None
    assert value != stored.browser_binding_hash
    assert value not in response.headers["location"]


# --- client address ------------------------------------------------------


@pytest.mark.parametrize(
    ("behind_proxy", "header", "expected"),
    [
        (True, "203.0.113.7, 10.0.0.1", "10.0.0.1"),
        (True, " 10.0.0.9 ", "10.0.0.9"),
        (True, None, "127.0.0.1"),
        (True, "", "127.0.0.1"),
        (False, "203.0.113.7, 10.0.0.1", "127.0.0.1"),
    ],
)
async def test_the_client_address_follows_the_proxy_option(
    database: Database,
    cipher: Aes256GcmCipher,
    idp: FakeIdentityProviderClient,
    options: SessionOptions,
    clock: FakeUtcClock,
    seed: Seed,
    behind_proxy: bool,
    header: str | None,
    expected: str,
) -> None:
    app = build_app(
        database,
        cipher,
        idp,
        options,
        clock,
        OAuthRouterOptions(behind_proxy=behind_proxy),
    )
    headers = {} if header is None else {"X-Forwarded-For": header}
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app), base_url="https://api.test"
    ) as client:
        await client.get(
            "/api/v1/oauth/login",
            params={"clientId": "client-1", "redirectUrl": HOME},
            headers=headers,
        )

    (session,) = await sessions_of(database)
    assert session.ip_address == expected


async def test_the_address_is_unknown_when_the_connection_has_none(
    database: Database,
    cipher: Aes256GcmCipher,
    idp: FakeIdentityProviderClient,
    options: SessionOptions,
    clock: FakeUtcClock,
    seed: Seed,
) -> None:
    app = build_app(database, cipher, idp, options, clock)
    scope: dict[str, Any] = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "GET",
        "scheme": "https",
        "path": "/api/v1/oauth/login",
        "raw_path": b"/api/v1/oauth/login",
        "root_path": "",
        "query_string": f"clientId=client-1&redirectUrl={HOME}".encode(),
        "headers": [(b"host", b"api.test")],
        "server": ("api.test", 443),
    }
    sent: list[dict[str, Any]] = []

    async def receive() -> dict[str, Any]:
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message: dict[str, Any]) -> None:
        sent.append(message)

    await app(scope, receive, send)  # type: ignore[arg-type]

    assert sent[0]["status"] == 302
    (session,) = await sessions_of(database)
    assert session.ip_address == "unknown"


# --- callback ------------------------------------------------------------


async def test_a_successful_callback_activates_the_session_and_sets_the_cookie(
    http: httpx.AsyncClient, idp: FakeIdentityProviderClient, database: Database
) -> None:
    state = await start(http, idp, redirect_url=f"{HOME}?tab=1")

    response = await finish(http, state)

    assert response.status_code == 302
    assert response.headers["location"] == f"{HOME}?tab=1&success=true"
    assert response.headers["cache-control"] == "no-store"
    cookie = response.headers["set-cookie"].lower()
    for attribute in ("httponly", "secure", "samesite=lax", "path=/", "max-age=28800"):
        assert attribute in cookie
    assert "domain" not in cookie
    assert COOKIE.lower() in cookie
    (session,) = await sessions_of(database)
    assert session.status == SessionStatus.ACTIVE
    assert session.subject == "user-1"
    assert session.user_name == "Ada"
    assert session.user_email == "ada@example.com"
    assert idp.exchanges == [("the-code", idp.requests[0][2])]


async def test_no_transaction_is_open_while_the_code_is_exchanged(
    http: httpx.AsyncClient,
    idp: FakeIdentityProviderClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    open_units: list[int] = [0]
    seen: list[int] = []

    class CountingUnitOfWork(UnitOfWork):
        async def __aenter__(self) -> Self:
            open_units[0] += 1
            return await super().__aenter__()

        async def __aexit__(
            self,
            exc_type: type[BaseException] | None,
            exc: BaseException | None,
            traceback: TracebackType | None,
        ) -> None:
            open_units[0] -= 1
            await super().__aexit__(exc_type, exc, traceback)

    monkeypatch.setattr(ROUTER_UNIT_OF_WORK, CountingUnitOfWork)
    idp.on_exchange = lambda: seen.append(open_units[0])
    state = await start(http, idp)

    await finish(http, state)

    assert seen == [0]


async def test_a_state_can_be_used_only_once(
    http: httpx.AsyncClient, idp: FakeIdentityProviderClient
) -> None:
    state = await start(http, idp)
    await finish(http, state)

    second = await finish(http, state)

    assert second.status_code == 400
    assert second.json() == {"errorCode": "INVALID_STATE"}
    assert len(idp.exchanges) == 1


async def test_a_callback_from_another_browser_is_rejected(
    http: httpx.AsyncClient,
    idp: FakeIdentityProviderClient,
    database: Database,
    caplog: pytest.LogCaptureFixture,
) -> None:
    state = await start(http, idp)
    http.cookies.clear()

    with caplog.at_level(logging.WARNING):
        response = await finish(http, state)

    assert response.status_code == 400
    assert response.json() == {"errorCode": "INVALID_STATE"}
    assert "set-cookie" in response.headers
    assert "max-age=0" in response.headers["set-cookie"].lower()
    assert idp.exchanges == []
    assert "Login binding missing" in caplog.text
    (session,) = await sessions_of(database)
    assert session.status == SessionStatus.PENDING


async def test_a_callback_with_the_binding_of_another_login_is_rejected(
    http: httpx.AsyncClient,
    idp: FakeIdentityProviderClient,
    caplog: pytest.LogCaptureFixture,
) -> None:
    victim_state = await start(http, idp)
    http.cookies.clear()
    await start(http, idp)
    attacker_cookie = http.cookies.get(BINDING)
    http.cookies.clear()
    assert attacker_cookie is not None
    http.cookies.set(BINDING, attacker_cookie, path="/api/v1/oauth/callback")

    with caplog.at_level(logging.WARNING):
        response = await finish(http, victim_state)

    assert response.status_code == 400
    assert response.json() == {"errorCode": "INVALID_STATE"}
    assert idp.exchanges == []
    assert "Login binding mismatch" in caplog.text
    assert attacker_cookie not in caplog.text


async def test_the_binding_cookie_is_deleted_after_the_callback(
    http: httpx.AsyncClient, idp: FakeIdentityProviderClient
) -> None:
    state = await start(http, idp)

    response = await finish(http, state)

    cookies = response.headers.get_list("set-cookie")
    deleted = [c.lower() for c in cookies if c.lower().startswith(f"{BINDING}=")]
    assert len(deleted) == 1
    assert "max-age=0" in deleted[0]
    assert "path=/api/v1/oauth/callback" in deleted[0]
    assert BINDING not in http.cookies


@pytest.mark.parametrize("state", [None, "", "unknown"])
async def test_an_unknown_state_is_rejected_without_calling_the_provider(
    http: httpx.AsyncClient, idp: FakeIdentityProviderClient, state: str | None
) -> None:
    params = {"code": "the-code"}
    if state is not None:
        params["state"] = state

    response = await http.get("/api/v1/oauth/callback", params=params)

    assert response.status_code == 400
    assert response.json() == {"errorCode": "INVALID_STATE"}
    assert idp.exchanges == []


async def test_an_expired_login_is_an_unknown_state(
    http: httpx.AsyncClient,
    idp: FakeIdentityProviderClient,
    clock: FakeUtcClock,
    options: SessionOptions,
) -> None:
    state = await start(http, idp)
    clock.advance(options.login_timeout + timedelta(seconds=1))

    response = await finish(http, state)

    assert response.json() == {"errorCode": "INVALID_STATE"}
    assert idp.exchanges == []


@pytest.mark.parametrize(
    ("error", "extra", "expected"),
    [
        (None, {"error": "access_denied"}, "ACCESS_DENIED"),
        (IdentityProviderError("down"), {}, "IDP_UNAVAILABLE"),
        (AuthenticationError("refused"), {}, "TOKEN_EXCHANGE_FAILED"),
        (RuntimeError("boom"), {}, "INTERNAL_ERROR"),
    ],
)
async def test_a_failed_callback_redirects_to_the_error_url_and_invalidates_the_login(
    http: httpx.AsyncClient,
    idp: FakeIdentityProviderClient,
    database: Database,
    error: Exception | None,
    extra: dict[str, str],
    expected: str,
) -> None:
    state = await start(http, idp)
    idp.error = error

    response = await finish(http, state, **extra)

    assert response.status_code == 302
    location = urlsplit(response.headers["location"])
    assert f"{location.scheme}://{location.netloc}{location.path}" == (
        "https://app.example.com/error"
    )
    assert parse_qs(location.query) == {"success": ["false"], "errorCode": [expected]}
    assert COOKIE not in response.cookies
    (session,) = await sessions_of(database)
    assert session.status == SessionStatus.INVALIDATED
    assert (await finish(http, state)).json() == {"errorCode": "INVALID_STATE"}


async def test_a_missing_code_is_a_failed_exchange(
    http: httpx.AsyncClient, idp: FakeIdentityProviderClient
) -> None:
    state = await start(http, idp)

    response = await http.get("/api/v1/oauth/callback", params={"state": state})

    assert error_code(response) == "TOKEN_EXCHANGE_FAILED"
    assert idp.exchanges == []


@pytest.mark.parametrize("omit", [False, True])
async def test_a_nonce_that_does_not_match_invalidates_the_login(
    http: httpx.AsyncClient,
    idp: FakeIdentityProviderClient,
    database: Database,
    omit: bool,
) -> None:
    state = await start(http, idp)
    idp.nonce_override = "another-nonce"
    idp.omit_nonce = omit

    response = await finish(http, state)

    assert error_code(response) == "INVALID_TOKEN"
    assert COOKIE not in response.cookies
    (session,) = await sessions_of(database)
    assert session.status == SessionStatus.INVALIDATED


async def test_an_application_disabled_during_the_login_is_not_logged_in(
    http: httpx.AsyncClient,
    idp: FakeIdentityProviderClient,
    database: Database,
    seed: Seed,
    caplog: pytest.LogCaptureFixture,
) -> None:
    state = await start(http, idp)
    async with UnitOfWork(database) as unit:
        applications = ApplicationsRepository(unit.session)
        disabled = await applications.select(seed.application_id)
        disabled.is_enabled = False
        await applications.update(disabled)

    with caplog.at_level(logging.WARNING):
        response = await finish(http, state)

    assert response.status_code == 302
    assert error_code(response) == "INVALID_CLIENT"
    assert COOKIE not in response.cookies
    assert idp.exchanges == []
    (session,) = await sessions_of(database)
    assert session.status == SessionStatus.INVALIDATED
    assert "code=INVALID_CLIENT" in caplog.text


async def test_a_login_that_disappears_during_the_exchange_fails(
    http: httpx.AsyncClient,
    idp: FakeIdentityProviderClient,
    clock: FakeUtcClock,
    options: SessionOptions,
) -> None:
    state = await start(http, idp)
    idp.on_exchange = lambda: clock.advance(options.login_timeout + timedelta(hours=1))

    response = await finish(http, state)

    assert error_code(response) == "TOKEN_EXCHANGE_FAILED"
    assert COOKIE not in response.cookies


async def test_a_failure_before_the_login_is_found_is_an_internal_error(
    database: Database,
    cipher: Aes256GcmCipher,
    idp: FakeIdentityProviderClient,
    options: SessionOptions,
    clock: FakeUtcClock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app = build_app(database, cipher, idp, options, clock)

    def broken() -> None:
        raise RuntimeError("database down")

    monkeypatch.setattr(database, "session", broken)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app), base_url="https://api.test"
    ) as client:
        callback = await client.get(
            "/api/v1/oauth/callback", params={"state": "s", "code": "c"}
        )
        login = await client.get(
            "/api/v1/oauth/login", params={"clientId": "client-1", "redirectUrl": HOME}
        )
        client.cookies.set(COOKIE, "value")
        logout = await client.post("/api/v1/oauth/logout")

    for response in (callback, login, logout):
        assert response.status_code == 500
        assert response.json() == {"errorCode": "INTERNAL_ERROR"}
        assert "database down" not in response.text


async def test_a_failure_while_invalidating_does_not_hide_the_redirect(
    http: httpx.AsyncClient,
    idp: FakeIdentityProviderClient,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    state = await start(http, idp)
    idp.error = AuthenticationError("refused")
    calls = [0]

    class Failing(UnitOfWork):
        async def __aenter__(self) -> Self:
            calls[0] += 1
            if calls[0] >= 3:
                raise RuntimeError("cannot open")
            return await super().__aenter__()

    monkeypatch.setattr(ROUTER_UNIT_OF_WORK, Failing)
    with caplog.at_level(logging.ERROR):
        response = await finish(http, state)

    assert error_code(response) == "TOKEN_EXCHANGE_FAILED"
    assert "cannot open" not in caplog.text


# --- security events -----------------------------------------------------


async def test_the_rejections_are_logged_as_warnings_without_secrets(
    http: httpx.AsyncClient,
    idp: FakeIdentityProviderClient,
    seed: Seed,
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG)
    await http.get("/api/v1/oauth/login", params={"clientId": "nobody"})
    await http.get(
        "/api/v1/oauth/login",
        params={"clientId": "client-1", "redirectUrl": "https://evil.example.com/x"},
    )
    await http.get("/api/v1/oauth/callback", params={"state": "guessed-state"})
    state = await start(http, idp)
    idp.nonce_override = "another-nonce"
    await finish(http, state)

    warnings = [r.getMessage() for r in caplog.records if r.levelno == logging.WARNING]
    assert len(warnings) == 4
    assert "code=INVALID_CLIENT" in warnings[0]
    assert f"code=INVALID_REDIRECT_URL application_id={seed.application_id}" in (
        warnings[1]
    )
    assert "code=INVALID_STATE" in warnings[2]
    assert "code=INVALID_TOKEN" in warnings[3]
    assert all("client=" in warning for warning in warnings)
    text = "\n".join(warnings)
    for secret in ("guessed-state", "another-nonce", state, "evil.example.com"):
        assert secret not in text


async def test_a_login_and_a_logout_are_logged_at_info(
    http: httpx.AsyncClient,
    idp: FakeIdentityProviderClient,
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.INFO):
        cookie = await login_user(http, idp)
        http.cookies.set(COOKIE, cookie)
        await http.post("/api/v1/oauth/logout")

    infos = [r.getMessage() for r in caplog.records if r.levelno == logging.INFO]
    assert any(m.startswith("Session activated:") and "user-1" in m for m in infos)
    assert any(m.startswith("Logout:") and "user-1" in m for m in infos)
    assert any(m.startswith("User sessions closed:") for m in infos)
    assert cookie not in "\n".join(infos)


# --- logout --------------------------------------------------------------


async def login_user(
    http: httpx.AsyncClient,
    idp: FakeIdentityProviderClient,
    subject: str = "user-1",
    client_id: str = "client-1",
    redirect_url: str = HOME,
) -> str:
    idp.subject = subject
    state = await start(http, idp, client_id, redirect_url)
    response = await finish(http, state)
    return response.cookies[COOKIE]


async def test_logout_closes_every_session_of_the_user_in_the_application(
    http: httpx.AsyncClient, idp: FakeIdentityProviderClient, database: Database
) -> None:
    first = await login_user(http, idp)
    await login_user(http, idp)
    await login_user(http, idp, subject="user-2")
    await login_user(
        http, idp, client_id="client-2", redirect_url="https://other.example.com/x"
    )
    http.cookies.clear()

    http.cookies.set(COOKIE, first)
    response = await http.post("/api/v1/oauth/logout")

    assert response.status_code == 204
    assert response.headers["cache-control"] == "no-store"
    cookie = response.headers["set-cookie"].lower()
    assert "max-age=0" in cookie
    remaining = await sessions_of(database)
    assert sorted((s.subject or "") for s in remaining) == ["user-1", "user-2"]


@pytest.mark.parametrize("cookie", [None, "unknown-value"])
async def test_logout_without_a_valid_session_is_idempotent(
    http: httpx.AsyncClient,
    idp: FakeIdentityProviderClient,
    database: Database,
    cookie: str | None,
) -> None:
    await login_user(http, idp)
    http.cookies.clear()
    if cookie is not None:
        http.cookies.set(COOKIE, cookie)

    response = await http.post("/api/v1/oauth/logout")

    assert response.status_code == 204
    assert "max-age=0" in response.headers["set-cookie"].lower()
    assert len(await sessions_of(database)) == 1


async def test_logout_with_an_expired_session_closes_nothing(
    http: httpx.AsyncClient,
    idp: FakeIdentityProviderClient,
    database: Database,
    clock: FakeUtcClock,
    options: SessionOptions,
) -> None:
    value = await login_user(http, idp)
    http.cookies.clear()
    clock.advance(options.absolute_timeout + timedelta(seconds=1))

    http.cookies.set(COOKIE, value)
    response = await http.post("/api/v1/oauth/logout")

    assert response.status_code == 204
    assert len(await sessions_of(database)) == 1


async def test_logout_accepts_only_post(http: httpx.AsyncClient) -> None:
    response = await http.get("/api/v1/oauth/logout")

    assert response.status_code == 405


# --- configuration -------------------------------------------------------


async def test_the_prefix_and_the_cookie_come_from_the_options(
    database: Database,
    cipher: Aes256GcmCipher,
    idp: FakeIdentityProviderClient,
    clock: FakeUtcClock,
    seed: Seed,
) -> None:
    session_options = SessionOptions(
        cookie_name="custom", cookie_secure=False, cookie_same_site="strict"
    )
    app = build_app(
        database,
        cipher,
        idp,
        session_options,
        clock,
        OAuthRouterOptions(prefix="/auth"),
    )
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app), base_url="http://api.test"
    ) as client:
        await client.get(
            "/auth/login", params={"clientId": "client-1", "redirectUrl": HOME}
        )
        response = await client.get(
            "/auth/callback", params={"code": "c", "state": idp.requests[-1][0]}
        )

    cookie = response.headers["set-cookie"].lower()
    assert cookie.startswith("custom=")
    assert "samesite=strict" in cookie
    assert "secure" not in cookie


# --- no leaks ------------------------------------------------------------


async def test_no_credential_reaches_a_response_body_or_a_log(
    http: httpx.AsyncClient,
    idp: FakeIdentityProviderClient,
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG)
    bodies: list[str] = []
    state = await start(http, idp)
    success = await finish(http, state)
    bodies.append(success.text)
    cookie = success.cookies[COOKIE]
    bodies.append((await finish(http, state)).text)
    idp.error = IdentityProviderError("detail")
    state = await start(http, idp)
    bodies.append((await finish(http, state)).text)
    http.cookies.set(COOKIE, cookie)
    bodies.append((await http.post("/api/v1/oauth/logout")).text)

    nonce, verifier = idp.requests[0][1], idp.requests[0][2]
    secrets = [ACCESS_TOKEN, REFRESH_TOKEN, idp.requests[0][0], nonce, verifier, cookie]
    ours = [r.getMessage() for r in caplog.records if r.name.startswith("nexora")]
    haystack = "\n".join([*bodies, *ours])
    for secret in secrets:
        assert secret not in haystack


async def test_a_login_above_the_limit_of_pending_logins_is_answered_429(
    database: Database,
    cipher: Aes256GcmCipher,
    idp: FakeIdentityProviderClient,
    clock: FakeUtcClock,
    seed: Seed,
    caplog: pytest.LogCaptureFixture,
) -> None:
    options = SessionOptions(max_pending_logins_per_address=2)
    app = build_app(database, cipher, idp, options, clock)
    transport = httpx.ASGITransport(app)
    async with httpx.AsyncClient(transport=transport, base_url="https://api.test") as c:
        await start(c, idp)
        await start(c, idp)
        with caplog.at_level(logging.WARNING):
            response = await c.get(
                "/api/v1/oauth/login",
                params={"clientId": "client-1", "redirectUrl": HOME},
            )

    assert response.status_code == 429
    assert response.json() == {"errorCode": "TOO_MANY_LOGINS"}
    assert response.headers["retry-after"] == str(
        int(options.login_timeout.total_seconds())
    )
    assert response.headers["cache-control"] == "no-store"
    assert "set-cookie" not in response.headers
    assert len(await sessions_of(database)) == 2
    assert len(idp.requests) == 2
    warnings = [r.getMessage() for r in caplog.records if r.levelno == logging.WARNING]
    assert any("limit reached" in message for message in warnings)
    assert all(idp.requests[0][0] not in message for message in warnings)
