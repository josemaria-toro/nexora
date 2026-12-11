import logging
from collections.abc import AsyncIterator, MutableMapping
from datetime import timedelta
from typing import Any
from uuid import UUID

import httpx
import pytest
from fastapi import FastAPI, Request
from sqlalchemy import select
from starlette.types import ASGIApp, Receive, Scope, Send

from nexora.cryptography import Aes256GcmCipher
from nexora.errors import AuthenticationError, IdentityProviderError
from nexora.oauth import (
    ApplicationsRepository,
    OAuthSessionMiddleware,
    OAuthSessionMiddlewareOptions,
    SessionModel,
    SessionOptions,
    SessionService,
    SessionsRepository,
    SessionStatus,
    UserSession,
)
from nexora.persistence import Database, UnitOfWork
from tests.fakes.fake_utc_clock import FakeUtcClock
from tests.oauth.conftest import application
from tests.oauth.fake_identity_provider_client import (
    NEW_ACCESS_TOKEN,
    REFRESH_TOKEN,
    FakeIdentityProviderClient,
)

COOKIE = "__Host-session"
CURRENT_TOKEN = "recognisable-current-token"
MIDDLEWARE = "nexora.oauth.middlewares.oauth_session_middleware"


@pytest.fixture
async def applications(database: Database, clock: FakeUtcClock) -> dict[str, UUID]:
    async with UnitOfWork(database) as unit:
        repository = ApplicationsRepository(unit.session, clock)
        enabled = await repository.insert(application("client-1", "App 1"))
        disabled = application("client-off", "Disabled")
        disabled.is_enabled = False
        off = await repository.insert(disabled)
    return {"enabled": enabled.id, "disabled": off.id}


@pytest.fixture
def idp() -> FakeIdentityProviderClient:
    return FakeIdentityProviderClient()


class Probe:
    """The application behind the middleware: it records that it was reached."""

    def __init__(self) -> None:
        self.reached = 0


def build_app(
    database: Database,
    cipher: Aes256GcmCipher,
    idp: FakeIdentityProviderClient,
    options: SessionOptions,
    clock: FakeUtcClock,
    probe: Probe,
) -> FastAPI:
    app = FastAPI()

    @app.get("/private")
    async def private(request: Request) -> dict[str, str | None]:
        probe.reached += 1
        session = UserSession.of(request)
        return {
            "subject": session.subject,
            "name": session.name,
            "email": session.email,
            "token": session.access_token,
        }

    @app.get("/api/v1/oauth/ping")
    async def ping() -> dict[str, bool]:
        probe.reached += 1
        return {"ok": True}

    @app.get("/health/live")
    async def live() -> dict[str, bool]:
        probe.reached += 1
        return {"ok": True}

    @app.get("/healthy")
    async def healthy() -> dict[str, bool]:
        probe.reached += 1
        return {"ok": True}

    @app.get("/api/v1/oauth/session")
    async def exempt_session(request: Request) -> dict[str, str]:
        UserSession.of(request)
        return {}

    app.add_middleware(
        OAuthSessionMiddleware,
        database=database,
        cipher=cipher,
        client=idp,
        session_options=options,
        options=OAuthSessionMiddlewareOptions(("/api/v1/oauth", "/health")),
        clock=clock,
    )
    return app


@pytest.fixture
def probe() -> Probe:
    return Probe()


@pytest.fixture
async def http(
    database: Database,
    cipher: Aes256GcmCipher,
    idp: FakeIdentityProviderClient,
    options: SessionOptions,
    clock: FakeUtcClock,
    probe: Probe,
    applications: dict[str, UUID],
) -> AsyncIterator[httpx.AsyncClient]:
    app = build_app(database, cipher, idp, options, clock, probe)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app), base_url="https://api.test"
    ) as client:
        yield client


async def make_session(
    database: Database,
    cipher: Aes256GcmCipher,
    options: SessionOptions,
    clock: FakeUtcClock,
    application_id: UUID,
    *,
    lifetime: timedelta = timedelta(hours=1),
    refresh_token: str | None = REFRESH_TOKEN,
    subject: str = "user-1",
) -> str:
    """Create an active session and return the value of its cookie."""
    async with UnitOfWork(database) as unit:
        service = SessionService(
            SessionsRepository(unit.session, clock), cipher, options, clock
        )
        start = await service.start_login(
            application_id, "https://app.example.com/home", "127.0.0.1"
        )
        return await service.activate(
            start.session,
            subject=subject,
            user_name="Ada",
            user_email="ada@example.com",
            access_token=CURRENT_TOKEN,
            refresh_token=refresh_token,
            access_token_lifetime=lifetime,
        )


async def stored(database: Database) -> SessionModel:
    async with UnitOfWork(database) as unit:
        return (await unit.session.scalars(select(SessionModel))).one()


def with_cookie(http: httpx.AsyncClient, value: str) -> None:
    http.cookies.clear()
    http.cookies.set(COOKIE, value)


# --- authentication ------------------------------------------------------


async def test_a_valid_session_reaches_the_application(
    http: httpx.AsyncClient,
    database: Database,
    cipher: Aes256GcmCipher,
    options: SessionOptions,
    clock: FakeUtcClock,
    applications: dict[str, UUID],
) -> None:
    with_cookie(
        http,
        await make_session(database, cipher, options, clock, applications["enabled"]),
    )

    response = await http.get("/private")

    assert response.status_code == 200
    assert response.json() == {
        "subject": "user-1",
        "name": "Ada",
        "email": "ada@example.com",
        "token": CURRENT_TOKEN,
    }


async def test_a_request_without_a_cookie_is_refused_and_sets_no_cookie(
    http: httpx.AsyncClient, probe: Probe
) -> None:
    response = await http.get("/private")

    assert response.status_code == 401
    assert response.json() == {"errorCode": "UNAUTHENTICATED"}
    assert response.headers["cache-control"] == "no-store"
    assert "set-cookie" not in response.headers
    assert probe.reached == 0


async def test_an_unknown_cookie_is_refused_and_expired(
    http: httpx.AsyncClient, probe: Probe
) -> None:
    with_cookie(http, "unknown-value")

    response = await http.get("/private")

    assert response.status_code == 401
    assert response.json() == {"errorCode": "UNAUTHENTICATED"}
    assert "max-age=0" in response.headers["set-cookie"].lower()
    assert probe.reached == 0


async def test_an_expired_session_is_refused(
    http: httpx.AsyncClient,
    database: Database,
    cipher: Aes256GcmCipher,
    options: SessionOptions,
    clock: FakeUtcClock,
    applications: dict[str, UUID],
) -> None:
    with_cookie(
        http,
        await make_session(database, cipher, options, clock, applications["enabled"]),
    )
    clock.advance(options.idle_timeout + timedelta(seconds=1))

    assert (await http.get("/private")).status_code == 401


async def test_an_invalidated_session_is_refused(
    http: httpx.AsyncClient,
    database: Database,
    cipher: Aes256GcmCipher,
    options: SessionOptions,
    clock: FakeUtcClock,
    applications: dict[str, UUID],
) -> None:
    with_cookie(
        http,
        await make_session(database, cipher, options, clock, applications["enabled"]),
    )
    async with UnitOfWork(database) as unit:
        service = SessionService(
            SessionsRepository(unit.session, clock), cipher, options, clock
        )
        model = (await unit.session.scalars(select(SessionModel))).one()
        await service.invalidate(model)

    assert (await http.get("/private")).status_code == 401


async def test_a_session_of_a_disabled_application_is_refused(
    http: httpx.AsyncClient,
    database: Database,
    cipher: Aes256GcmCipher,
    options: SessionOptions,
    clock: FakeUtcClock,
    applications: dict[str, UUID],
) -> None:
    with_cookie(
        http,
        await make_session(database, cipher, options, clock, applications["disabled"]),
    )

    response = await http.get("/private")

    assert response.status_code == 401
    assert response.json() == {"errorCode": "UNAUTHENTICATED"}


async def test_a_rejected_request_is_logged_as_a_warning_without_the_cookie(
    http: httpx.AsyncClient,
    database: Database,
    cipher: Aes256GcmCipher,
    options: SessionOptions,
    clock: FakeUtcClock,
    applications: dict[str, UUID],
    caplog: pytest.LogCaptureFixture,
) -> None:
    value = await make_session(
        database, cipher, options, clock, applications["enabled"]
    )
    with caplog.at_level(logging.WARNING):
        await http.get("/private")
        with_cookie(http, "unknown-cookie-value")
        await http.get("/private")
        with_cookie(
            http,
            await make_session(
                database, cipher, options, clock, applications["disabled"]
            ),
        )
        await http.get("/private")

    warnings = [r.getMessage() for r in caplog.records]
    assert len(warnings) == 3
    assert "application" in warnings[1] and "disabled" in warnings[1]
    assert "unknown-cookie-value" not in caplog.text
    assert value not in caplog.text


async def test_a_failure_of_the_database_is_an_internal_error(
    http: httpx.AsyncClient,
    database: Database,
    probe: Probe,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    def broken() -> None:
        raise RuntimeError("database down")

    monkeypatch.setattr(database, "session", broken)
    with_cookie(http, "some-value")

    response = await http.get("/private")

    assert response.status_code == 500
    assert response.json() == {"errorCode": "INTERNAL_ERROR"}
    assert "database down" not in response.text + caplog.text
    assert probe.reached == 0


# --- exempt requests -----------------------------------------------------


@pytest.mark.parametrize("path", ["/api/v1/oauth/ping", "/health/live"])
async def test_an_exempt_path_needs_no_session(
    http: httpx.AsyncClient, probe: Probe, path: str
) -> None:
    assert (await http.get(path)).status_code == 200
    assert probe.reached == 1


async def test_a_path_that_only_shares_the_prefix_is_not_exempt(
    http: httpx.AsyncClient,
) -> None:
    assert (await http.get("/healthy")).status_code == 401


async def test_a_preflight_request_is_not_stopped(http: httpx.AsyncClient) -> None:
    preflight = await http.options(
        "/private", headers={"Access-Control-Request-Method": "GET"}
    )
    plain = await http.options("/private")

    assert preflight.status_code != 401
    assert plain.status_code == 401


async def test_the_session_of_an_exempt_route_is_missing(
    http: httpx.AsyncClient,
) -> None:
    with pytest.raises(AuthenticationError):
        await http.get("/api/v1/oauth/session")


async def call_asgi(
    app: ASGIApp, scope: dict[str, Any]
) -> list[MutableMapping[str, Any]]:
    sent: list[MutableMapping[str, Any]] = []

    async def receive() -> dict[str, Any]:
        return {"type": f"{scope['type']}.connect"}

    async def send(message: MutableMapping[str, Any]) -> None:
        sent.append(message)

    await app(scope, receive, send)
    return sent


async def test_a_web_socket_outside_the_exempt_paths_is_closed(
    database: Database,
    cipher: Aes256GcmCipher,
    idp: FakeIdentityProviderClient,
    options: SessionOptions,
    clock: FakeUtcClock,
) -> None:
    calls: list[str] = []

    async def inner(scope: Scope, receive: Receive, send: Send) -> None:
        calls.append(scope["type"])

    middleware = OAuthSessionMiddleware(
        inner,
        database,
        cipher,
        idp,
        options,
        OAuthSessionMiddlewareOptions(("/health",)),
        clock,
    )

    closed = await call_asgi(middleware, {"type": "websocket", "path": "/ws"})
    exempt = await call_asgi(middleware, {"type": "websocket", "path": "/health/ws"})
    lifespan = await call_asgi(middleware, {"type": "lifespan"})

    assert closed == [{"type": "websocket.close", "code": 1008}]
    assert exempt == []
    assert calls == ["websocket", "lifespan"]
    assert lifespan == []


# --- activity ------------------------------------------------------------


async def test_the_activity_extends_the_session_once_per_interval(
    http: httpx.AsyncClient,
    database: Database,
    cipher: Aes256GcmCipher,
    options: SessionOptions,
    clock: FakeUtcClock,
    applications: dict[str, UUID],
) -> None:
    with_cookie(
        http,
        await make_session(database, cipher, options, clock, applications["enabled"]),
    )
    first = (await stored(database)).idle_expires_at

    clock.advance(options.activity_interval / 2)
    await http.get("/private")
    within = (await stored(database)).idle_expires_at
    clock.advance(options.activity_interval)
    await http.get("/private")
    after = (await stored(database)).idle_expires_at

    assert within == first
    assert after > first


# --- refresh -------------------------------------------------------------


async def test_a_token_inside_the_window_is_refreshed_once(
    http: httpx.AsyncClient,
    database: Database,
    cipher: Aes256GcmCipher,
    options: SessionOptions,
    clock: FakeUtcClock,
    idp: FakeIdentityProviderClient,
    applications: dict[str, UUID],
) -> None:
    with_cookie(
        http,
        await make_session(
            database,
            cipher,
            options,
            clock,
            applications["enabled"],
            lifetime=timedelta(minutes=1),
        ),
    )

    first = await http.get("/private")
    second = await http.get("/private")

    assert first.json()["token"] == NEW_ACCESS_TOKEN
    assert second.json()["token"] == NEW_ACCESS_TOKEN
    assert idp.refreshes == [REFRESH_TOKEN]
    session = await stored(database)
    assert session.status == SessionStatus.ACTIVE
    assert session.last_refreshed_at is not None


async def test_a_token_outside_the_window_is_not_refreshed(
    http: httpx.AsyncClient,
    database: Database,
    cipher: Aes256GcmCipher,
    options: SessionOptions,
    clock: FakeUtcClock,
    idp: FakeIdentityProviderClient,
    applications: dict[str, UUID],
) -> None:
    with_cookie(
        http,
        await make_session(database, cipher, options, clock, applications["enabled"]),
    )

    response = await http.get("/private")

    assert response.json()["token"] == CURRENT_TOKEN
    assert idp.refreshes == []


async def test_a_session_without_a_refresh_token_is_not_refreshed(
    http: httpx.AsyncClient,
    database: Database,
    cipher: Aes256GcmCipher,
    options: SessionOptions,
    clock: FakeUtcClock,
    idp: FakeIdentityProviderClient,
    applications: dict[str, UUID],
) -> None:
    with_cookie(
        http,
        await make_session(
            database,
            cipher,
            options,
            clock,
            applications["enabled"],
            lifetime=timedelta(minutes=1),
            refresh_token=None,
        ),
    )

    response = await http.get("/private")

    assert response.json()["token"] == CURRENT_TOKEN
    assert idp.refreshes == []


async def test_an_access_token_that_cannot_be_refreshed_shows_its_expiration(
    database: Database,
    cipher: Aes256GcmCipher,
    options: SessionOptions,
    clock: FakeUtcClock,
    idp: FakeIdentityProviderClient,
    probe: Probe,
    applications: dict[str, UUID],
) -> None:
    seen: list[UserSession] = []
    app = build_app(database, cipher, idp, options, clock, probe)

    @app.get("/who")
    async def who(request: Request) -> dict[str, bool]:
        seen.append(UserSession.of(request))
        return {}

    cookie = await make_session(
        database,
        cipher,
        options,
        clock,
        applications["enabled"],
        lifetime=timedelta(minutes=1),
        refresh_token=None,
    )
    clock.advance(timedelta(minutes=2))
    transport = httpx.ASGITransport(app)
    async with httpx.AsyncClient(transport=transport, base_url="https://api.test") as c:
        c.cookies.set(COOKIE, cookie)
        response = await c.get("/who")

    assert response.status_code == 200
    (user,) = seen
    assert user.access_token_expires_at is not None
    assert user.access_token_expires_at < clock()


async def test_a_refreshed_token_carries_its_new_expiration(
    database: Database,
    cipher: Aes256GcmCipher,
    options: SessionOptions,
    clock: FakeUtcClock,
    idp: FakeIdentityProviderClient,
    probe: Probe,
    applications: dict[str, UUID],
) -> None:
    seen: list[UserSession] = []
    app = build_app(database, cipher, idp, options, clock, probe)

    @app.get("/who")
    async def who(request: Request) -> dict[str, bool]:
        seen.append(UserSession.of(request))
        return {}

    cookie = await make_session(
        database,
        cipher,
        options,
        clock,
        applications["enabled"],
        lifetime=timedelta(minutes=1),
    )
    transport = httpx.ASGITransport(app)
    async with httpx.AsyncClient(transport=transport, base_url="https://api.test") as c:
        c.cookies.set(COOKIE, cookie)
        await c.get("/who")

    (user,) = seen
    assert user.access_token == NEW_ACCESS_TOKEN
    assert user.access_token_expires_at == clock() + idp.refresh_lifetime


async def test_a_token_refreshed_by_another_request_is_not_refreshed_again(
    http: httpx.AsyncClient,
    database: Database,
    cipher: Aes256GcmCipher,
    options: SessionOptions,
    clock: FakeUtcClock,
    idp: FakeIdentityProviderClient,
    applications: dict[str, UUID],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with_cookie(
        http,
        await make_session(
            database,
            cipher,
            options,
            clock,
            applications["enabled"],
            lifetime=timedelta(minutes=1),
        ),
    )
    original = SessionService.lock_for_refresh

    async def refreshed_meanwhile(
        self: SessionService, session: SessionModel
    ) -> SessionModel | None:
        async with UnitOfWork(database) as unit:
            other = SessionService(
                SessionsRepository(unit.session, clock), cipher, options, clock
            )
            model = (await unit.session.scalars(select(SessionModel))).one()
            await other.store_tokens(
                model,
                access_token="other-token",
                refresh_token=None,
                access_token_lifetime=timedelta(hours=1),
            )
        return await original(self, session)

    monkeypatch.setattr(SessionService, "lock_for_refresh", refreshed_meanwhile)

    await http.get("/private")

    assert idp.refreshes == []


async def test_a_request_that_finds_the_lock_taken_uses_the_current_token(
    http: httpx.AsyncClient,
    database: Database,
    cipher: Aes256GcmCipher,
    options: SessionOptions,
    clock: FakeUtcClock,
    idp: FakeIdentityProviderClient,
    applications: dict[str, UUID],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with_cookie(
        http,
        await make_session(
            database,
            cipher,
            options,
            clock,
            applications["enabled"],
            lifetime=timedelta(minutes=1),
        ),
    )

    async def taken(self: SessionService, session: SessionModel) -> None:
        return None

    monkeypatch.setattr(SessionService, "lock_for_refresh", taken)

    response = await http.get("/private")

    assert response.json()["token"] == CURRENT_TOKEN
    assert idp.refreshes == []


@pytest.mark.integration
async def test_a_lock_held_by_another_transaction_is_respected(
    http: httpx.AsyncClient,
    database: Database,
    cipher: Aes256GcmCipher,
    options: SessionOptions,
    clock: FakeUtcClock,
    idp: FakeIdentityProviderClient,
    applications: dict[str, UUID],
) -> None:
    if database.engine.dialect.name != "postgresql":
        pytest.skip("SQLite ignores row locks")
    with_cookie(
        http,
        await make_session(
            database,
            cipher,
            options,
            clock,
            applications["enabled"],
            lifetime=timedelta(minutes=1),
        ),
    )
    session = await stored(database)

    async with UnitOfWork(database) as holder:
        locked = await SessionsRepository(holder.session, clock).lock_for_refresh(
            session.id
        )
        response = await http.get("/private")

    assert locked is not None
    assert response.json()["token"] == CURRENT_TOKEN
    assert idp.refreshes == []


# --- refresh failures ----------------------------------------------------


@pytest.mark.parametrize("error", [IdentityProviderError("down"), RuntimeError("boom")])
async def test_a_refresh_that_cannot_be_done_lets_the_request_through(
    http: httpx.AsyncClient,
    database: Database,
    cipher: Aes256GcmCipher,
    options: SessionOptions,
    clock: FakeUtcClock,
    idp: FakeIdentityProviderClient,
    applications: dict[str, UUID],
    error: Exception,
) -> None:
    with_cookie(
        http,
        await make_session(
            database,
            cipher,
            options,
            clock,
            applications["enabled"],
            lifetime=timedelta(minutes=1),
        ),
    )
    idp.refresh_error = error

    response = await http.get("/private")

    assert response.status_code == 200
    assert response.json()["token"] == CURRENT_TOKEN
    assert (await stored(database)).status == SessionStatus.ACTIVE
    idp.refresh_error = None
    assert (await http.get("/private")).json()["token"] == NEW_ACCESS_TOKEN


async def test_a_refresh_token_that_is_rejected_invalidates_the_session(
    http: httpx.AsyncClient,
    database: Database,
    cipher: Aes256GcmCipher,
    options: SessionOptions,
    clock: FakeUtcClock,
    idp: FakeIdentityProviderClient,
    probe: Probe,
    applications: dict[str, UUID],
) -> None:
    with_cookie(
        http,
        await make_session(
            database,
            cipher,
            options,
            clock,
            applications["enabled"],
            lifetime=timedelta(minutes=1),
        ),
    )
    idp.refresh_error = AuthenticationError("revoked")

    response = await http.get("/private")

    assert response.status_code == 401
    assert response.json() == {"errorCode": "UNAUTHENTICATED"}
    assert "max-age=0" in response.headers["set-cookie"].lower()
    assert (await stored(database)).status == SessionStatus.INVALIDATED
    assert probe.reached == 0
    idp.refresh_error = None
    assert (await http.get("/private")).status_code == 401


# --- no leaks ------------------------------------------------------------


async def test_no_credential_reaches_a_response_body_or_a_log(
    http: httpx.AsyncClient,
    database: Database,
    cipher: Aes256GcmCipher,
    options: SessionOptions,
    clock: FakeUtcClock,
    idp: FakeIdentityProviderClient,
    applications: dict[str, UUID],
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG)
    cookie = await make_session(
        database,
        cipher,
        options,
        clock,
        applications["enabled"],
        lifetime=timedelta(minutes=1),
    )
    with_cookie(http, cookie)
    bodies: list[str] = []
    for error in (
        IdentityProviderError(f"leak {REFRESH_TOKEN}"),
        RuntimeError(f"leak {CURRENT_TOKEN}"),
        AuthenticationError(f"leak {cookie}"),
    ):
        idp.refresh_error = error
        bodies.append((await http.get("/private")).text)
        with_cookie(http, cookie)

    ours = [r.getMessage() for r in caplog.records if r.name.startswith("nexora")]
    haystack = "\n".join([*bodies, *ours])
    for secret in (REFRESH_TOKEN, NEW_ACCESS_TOKEN, cookie, "leak"):
        assert secret not in haystack
