import logging
from datetime import timedelta

import pytest

from nexora.cryptography import Aes256GcmCipher
from nexora.errors import RateLimitError
from nexora.oauth import (
    ApplicationModel,
    ApplicationsRepository,
    LoginStart,
    SessionModel,
    SessionOptions,
    SessionService,
    SessionsRepository,
    SessionStatus,
)
from tests.fakes.fake_utc_clock import FakeUtcClock
from tests.oauth.conftest import application

ACCESS = "recognisable-access-token"
REFRESH = "recognisable-refresh-token"
LIFETIME = timedelta(hours=1)


@pytest.fixture
async def owner(applications: ApplicationsRepository) -> ApplicationModel:
    return await applications.insert(application())


async def start(service: SessionService, owner: ApplicationModel) -> LoginStart:
    return await service.start_login(
        owner.id, "https://app.example.com/home", "203.0.113.7"
    )


async def activate(
    service: SessionService, owner: ApplicationModel, subject: str = "user-1"
) -> tuple[SessionModel, str]:
    login = await start(service, owner)
    cookie = await service.activate(
        login.session,
        subject=subject,
        user_name="Ada",
        user_email="ada@example.com",
        access_token=ACCESS,
        refresh_token=REFRESH,
        access_token_lifetime=LIFETIME,
    )
    return login.session, cookie


async def test_a_login_creates_a_pending_session_that_keeps_no_plain_credentials(
    service: SessionService, owner: ApplicationModel
) -> None:
    login = await start(service, owner)

    stored = login.session
    assert stored.status == SessionStatus.PENDING
    assert stored.redirect_url == "https://app.example.com/home"
    assert stored.ip_address == "203.0.113.7"
    for plain in (login.state, login.nonce, login.code_verifier):
        assert plain not in vars(stored).values()
    assert stored.state_hash != login.state
    assert service.code_verifier(stored) == login.code_verifier
    assert service.nonce_matches(stored, login.nonce) is True
    assert service.nonce_matches(stored, "another") is False


async def test_the_browser_binding_is_kept_only_as_a_hash(
    service: SessionService, owner: ApplicationModel
) -> None:
    login = await start(service, owner)

    stored = login.session
    assert login.browser_binding not in vars(stored).values()
    assert stored.browser_binding_hash != login.browser_binding
    assert login.browser_binding not in repr(login)
    assert service.binding_matches(stored, login.browser_binding) is True


@pytest.mark.parametrize("binding", [None, "", "another-binding"])
async def test_a_missing_or_different_browser_binding_does_not_match(
    service: SessionService,
    owner: ApplicationModel,
    caplog: pytest.LogCaptureFixture,
    binding: str | None,
) -> None:
    login = await start(service, owner)

    with caplog.at_level(logging.WARNING):
        assert service.binding_matches(login.session, binding) is False

    assert "Login binding" in caplog.text
    assert login.browser_binding not in caplog.text


async def test_activating_clears_the_browser_binding(
    service: SessionService, owner: ApplicationModel
) -> None:
    session, _ = await activate(service, owner)

    assert session.browser_binding_hash is None


async def test_the_credentials_of_each_login_are_different(
    service: SessionService, owner: ApplicationModel
) -> None:
    first = await start(service, owner)
    second = await start(service, owner)

    assert first.state != second.state
    assert first.nonce != second.nonce
    assert first.browser_binding != second.browser_binding
    assert first.code_verifier != second.code_verifier
    assert len(first.code_verifier) >= 43


async def test_the_pending_session_is_found_by_state_within_the_login_duration(
    service: SessionService, owner: ApplicationModel, clock: FakeUtcClock
) -> None:
    login = await start(service, owner)

    assert await service.find_pending(login.state) is login.session
    assert await service.find_pending("unknown") is None
    clock.advance(SessionOptions().login_timeout + timedelta(seconds=1))
    assert await service.find_pending(login.state) is None


async def test_an_activated_session_cannot_be_found_as_pending(
    service: SessionService, owner: ApplicationModel
) -> None:
    login = await start(service, owner)
    await service.activate(
        login.session,
        subject="user-1",
        user_name=None,
        user_email=None,
        access_token=ACCESS,
        refresh_token=None,
        access_token_lifetime=LIFETIME,
    )

    assert await service.find_pending(login.state) is None


async def test_activating_encrypts_the_tokens_and_the_cookie_authenticates(
    service: SessionService, owner: ApplicationModel, cipher: Aes256GcmCipher
) -> None:
    session, cookie = await activate(service, owner)

    assert session.status == SessionStatus.ACTIVE
    assert session.access_token_encrypted != ACCESS
    assert session.refresh_token_encrypted != REFRESH
    assert service.access_token(session) == ACCESS
    assert service.refresh_token(session) == REFRESH
    assert session.token_hash != cookie
    assert await service.authenticate(cookie) is session


async def test_a_session_without_refresh_token_has_none(
    service: SessionService, owner: ApplicationModel
) -> None:
    login = await start(service, owner)
    await service.activate(
        login.session,
        subject="u",
        user_name=None,
        user_email=None,
        access_token=ACCESS,
        refresh_token=None,
        access_token_lifetime=LIFETIME,
    )

    assert service.refresh_token(login.session) is None
    assert service.code_verifier(login.session) is None


async def test_an_unknown_cookie_does_not_authenticate(
    service: SessionService, owner: ApplicationModel
) -> None:
    await activate(service, owner)

    assert await service.authenticate("unknown") is None


async def test_an_invalidated_session_does_not_authenticate(
    service: SessionService, owner: ApplicationModel
) -> None:
    session, cookie = await activate(service, owner)

    await service.invalidate(session)

    assert await service.authenticate(cookie) is None


async def test_a_session_expires_by_inactivity(
    service: SessionService, owner: ApplicationModel, clock: FakeUtcClock
) -> None:
    _, cookie = await activate(service, owner)

    clock.advance(SessionOptions().idle_timeout - timedelta(seconds=1))
    assert await service.authenticate(cookie) is not None
    clock.advance(timedelta(seconds=2))
    assert await service.authenticate(cookie) is None


async def test_a_session_expires_at_the_absolute_time_even_with_activity(
    service: SessionService, owner: ApplicationModel, clock: FakeUtcClock
) -> None:
    options = SessionOptions()
    session, cookie = await activate(service, owner)
    step = options.idle_timeout - timedelta(minutes=1)
    elapsed = timedelta(0)
    while elapsed + step < options.absolute_timeout:
        clock.advance(step)
        elapsed += step
        assert await service.authenticate(cookie) is session
        await service.touch(session)

    clock.advance(options.absolute_timeout - elapsed)

    assert await service.authenticate(cookie) is None


async def test_touching_extends_the_idle_expiration_once_per_interval(
    service: SessionService, owner: ApplicationModel, clock: FakeUtcClock
) -> None:
    options = SessionOptions()
    session, _ = await activate(service, owner)
    first_idle = session.idle_expires_at

    clock.advance(options.activity_interval - timedelta(seconds=1))
    await service.touch(session)
    assert session.idle_expires_at == first_idle

    clock.advance(timedelta(seconds=1))
    await service.touch(session)
    assert session.idle_expires_at == clock() + options.idle_timeout
    assert session.idle_expires_at > first_idle


async def test_touching_never_goes_beyond_the_absolute_expiration(
    sessions: SessionsRepository,
    cipher: Aes256GcmCipher,
    clock: FakeUtcClock,
    owner: ApplicationModel,
) -> None:
    options = SessionOptions(
        idle_timeout=timedelta(minutes=30), absolute_timeout=timedelta(minutes=40)
    )
    service = SessionService(sessions, cipher, options, clock)
    session, _ = await activate(service, owner)

    clock.advance(timedelta(minutes=20))
    await service.touch(session)

    assert session.idle_expires_at == session.absolute_expires_at


async def test_the_refresh_window_tells_when_the_access_token_needs_a_refresh(
    service: SessionService, owner: ApplicationModel, clock: FakeUtcClock
) -> None:
    window = SessionOptions().refresh_window
    session, _ = await activate(service, owner)

    clock.advance(LIFETIME - window - timedelta(seconds=1))
    assert service.needs_refresh(session) is False
    clock.advance(timedelta(seconds=1))
    assert service.needs_refresh(session) is True


async def test_a_session_without_access_token_expiration_does_not_need_a_refresh(
    service: SessionService, owner: ApplicationModel
) -> None:
    login = await start(service, owner)

    assert service.needs_refresh(login.session) is False


async def test_storing_the_tokens_of_a_refresh_replaces_them(
    service: SessionService, owner: ApplicationModel, clock: FakeUtcClock
) -> None:
    session, _ = await activate(service, owner)
    clock.advance(timedelta(minutes=50))

    await service.store_tokens(
        session,
        access_token="new-access",
        refresh_token=None,
        access_token_lifetime=LIFETIME,
    )

    assert service.access_token(session) == "new-access"
    assert service.refresh_token(session) == REFRESH
    assert service.needs_refresh(session) is False
    assert session.last_refreshed_at == clock()


async def test_lock_for_refresh_gives_the_active_session(
    service: SessionService, owner: ApplicationModel
) -> None:
    session, _ = await activate(service, owner)
    login = await start(service, owner)

    assert await service.lock_for_refresh(session) is session
    assert await service.lock_for_refresh(login.session) is None


async def test_closing_the_sessions_of_a_user_keeps_the_others(
    service: SessionService, owner: ApplicationModel
) -> None:
    _, first = await activate(service, owner, "user-1")
    _, second = await activate(service, owner, "user-1")
    _, other = await activate(service, owner, "user-2")

    closed = await service.close_user_sessions(owner.id, "user-1")

    assert closed == 2
    assert await service.authenticate(first) is None
    assert await service.authenticate(second) is None
    assert await service.authenticate(other) is not None


async def test_deleting_the_expired_reports_how_many(
    service: SessionService, owner: ApplicationModel, clock: FakeUtcClock
) -> None:
    _, kept = await activate(service, owner)
    await start(service, owner)
    clock.advance(SessionOptions().login_timeout + timedelta(seconds=1))

    deleted = await service.delete_expired()

    assert deleted == 1
    assert await service.authenticate(kept) is not None


async def test_no_credential_reaches_the_logs_or_the_representations(
    service: SessionService,
    owner: ApplicationModel,
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG, logger="nexora")
    login = await start(service, owner)
    cookie = await service.activate(
        login.session,
        subject="user-1",
        user_name="Ada",
        user_email="ada@example.com",
        access_token=ACCESS,
        refresh_token=REFRESH,
        access_token_lifetime=LIFETIME,
    )
    await service.authenticate(cookie)
    await service.close_user_sessions(owner.id, "user-1")

    own = "\n".join(
        record.getMessage()
        for record in caplog.records
        if record.name.startswith("nexora")
    )
    secrets = (
        login.state,
        login.nonce,
        login.code_verifier,
        cookie,
        ACCESS,
        REFRESH,
        "ada@example.com",
    )
    for secret in secrets:
        assert secret not in own
        assert secret not in repr(login)


async def test_without_a_clock_it_uses_the_system_time(
    sessions: SessionsRepository, cipher: Aes256GcmCipher, owner: ApplicationModel
) -> None:
    service = SessionService(sessions, cipher, SessionOptions())
    login = await start(service, owner)

    assert await service.find_pending(login.state) is login.session


async def test_a_login_above_the_limit_of_its_address_is_refused_and_logged(
    sessions: SessionsRepository,
    cipher: Aes256GcmCipher,
    clock: FakeUtcClock,
    owner: ApplicationModel,
    caplog: pytest.LogCaptureFixture,
) -> None:
    service = SessionService(
        sessions, cipher, SessionOptions(max_pending_logins_per_address=2), clock
    )
    first = await start(service, owner)
    await start(service, owner)

    with caplog.at_level(logging.WARNING):
        with pytest.raises(RateLimitError):
            await start(service, owner)
        with pytest.raises(RateLimitError):
            await start(service, owner)

    record = next(r for r in caplog.records if "limit reached" in r.getMessage())
    assert record.levelno == logging.WARNING
    assert "203.0.113.7" in record.getMessage()
    assert first.state not in caplog.text
    assert first.browser_binding not in caplog.text
    other = await service.start_login(owner.id, "https://app.example.com/", "192.0.2.1")
    assert other.session.ip_address == "192.0.2.1"


async def test_the_limit_frees_up_when_a_login_ends_or_expires(
    sessions: SessionsRepository,
    cipher: Aes256GcmCipher,
    clock: FakeUtcClock,
    owner: ApplicationModel,
) -> None:
    options = SessionOptions(max_pending_logins_per_address=1)
    service = SessionService(sessions, cipher, options, clock)
    login = await start(service, owner)
    with pytest.raises(RateLimitError):
        await start(service, owner)

    await service.activate(
        login.session,
        subject="u",
        user_name=None,
        user_email=None,
        access_token=ACCESS,
        refresh_token=None,
        access_token_lifetime=LIFETIME,
    )
    await start(service, owner)
    with pytest.raises(RateLimitError):
        await start(service, owner)
    clock.advance(options.login_timeout + timedelta(seconds=1))

    await start(service, owner)


async def test_the_branches_of_the_lookups_are_traced_without_credentials(
    service: SessionService,
    owner: ApplicationModel,
    clock: FakeUtcClock,
    caplog: pytest.LogCaptureFixture,
) -> None:
    session, cookie = await activate(service, owner)
    clock.advance(SessionOptions().activity_interval + timedelta(seconds=1))
    caplog.set_level(logging.DEBUG, logger="nexora.oauth")

    assert await service.authenticate("unknown-cookie-value") is None
    assert await service.authenticate(cookie) is session
    assert await service.find_pending("unknown-state-value") is None
    service.needs_refresh(session)
    await service.touch(session)
    await service.touch(session)

    messages = [record.getMessage() for record in caplog.records]
    text = "\n".join(messages)
    assert "Session cookie unknown" in text
    assert f"Session authenticated: id={session.id}" in text
    assert "Pending session not found" in text
    assert "Refresh checked" in text
    assert "Session activity recorded" in text
    assert "Session activity not recorded yet" in text
    for secret in (cookie, "unknown-cookie-value", "unknown-state-value", ACCESS):
        assert secret not in text


async def test_a_lock_that_is_not_taken_logs_a_warning(
    service: SessionService,
    owner: ApplicationModel,
    caplog: pytest.LogCaptureFixture,
) -> None:
    login = await start(service, owner)

    with caplog.at_level(logging.DEBUG, logger="nexora.oauth"):
        assert await service.lock_for_refresh(login.session) is None

    warnings = [r.getMessage() for r in caplog.records if r.levelno == logging.WARNING]
    assert len(warnings) == 1
    assert f"id={login.session.id}" in warnings[0]
