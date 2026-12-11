from datetime import UTC, datetime, timedelta

import pytest

from nexora.oauth import (
    ApplicationModel,
    ApplicationsRepository,
    SessionModel,
    SessionsRepository,
    SessionStatus,
)
from tests.fakes.fake_utc_clock import FakeUtcClock
from tests.oauth.conftest import application
from tests.oauth.test_models import active, insert_session, pending

NOW = datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)
LATER = NOW + timedelta(hours=1)


@pytest.fixture
async def owner(applications: ApplicationsRepository) -> ApplicationModel:
    return await applications.insert(application())


async def test_the_queries_find_by_hash_or_return_none(
    owner: ApplicationModel, sessions: SessionsRepository
) -> None:
    waiting = await insert_session(sessions, owner.id, **pending(state_hash="state-1"))
    running = await insert_session(sessions, owner.id, **active(token_hash="token-1"))

    assert (await sessions.find_by_state_hash("state-1")) is waiting
    assert (await sessions.find_by_token_hash("token-1")) is running
    assert await sessions.find_by_state_hash("other") is None
    assert await sessions.find_by_token_hash("other") is None


async def test_activate_writes_the_user_and_clears_the_login_data(
    owner: ApplicationModel, sessions: SessionsRepository, clock: FakeUtcClock
) -> None:
    waiting = await insert_session(sessions, owner.id, **pending())
    clock.advance(timedelta(seconds=5))

    await sessions.activate(
        waiting,
        token_hash="token",
        subject="user-1",
        user_name=None,
        user_email="user@example.com",
        access_token_encrypted="access",
        refresh_token_encrypted=None,
        access_token_expires_at=LATER,
        idle_expires_at=LATER,
        absolute_expires_at=LATER,
        now=clock(),
    )

    assert waiting.status == SessionStatus.ACTIVE
    assert waiting.subject == "user-1"
    assert waiting.user_name is None
    assert waiting.state_hash is None
    assert waiting.nonce_hash is None
    assert waiting.browser_binding_hash is None
    assert waiting.code_verifier_encrypted is None
    assert waiting.updated_at == clock()
    assert waiting.created_at < waiting.updated_at


async def test_touch_and_store_tokens_update_the_session(
    owner: ApplicationModel, sessions: SessionsRepository
) -> None:
    running = await insert_session(
        sessions, owner.id, **active(refresh_token_encrypted="old-refresh")
    )

    await sessions.touch(running, idle_expires_at=LATER, now=NOW)
    await sessions.store_tokens(
        running,
        access_token_encrypted="new-access",
        refresh_token_encrypted=None,
        access_token_expires_at=LATER,
        now=NOW,
    )

    assert running.idle_expires_at == LATER
    assert running.last_activity_at == NOW
    assert running.access_token_encrypted == "new-access"
    assert running.refresh_token_encrypted == "old-refresh"
    assert running.last_refreshed_at == NOW

    await sessions.store_tokens(
        running,
        access_token_encrypted="newer-access",
        refresh_token_encrypted="new-refresh",
        access_token_expires_at=LATER,
        now=NOW,
    )

    assert running.refresh_token_encrypted == "new-refresh"


async def test_invalidate_marks_the_session(
    owner: ApplicationModel, sessions: SessionsRepository
) -> None:
    running = await insert_session(sessions, owner.id, **active())

    await sessions.invalidate(running)

    assert running.status == SessionStatus.INVALIDATED


async def test_lock_for_refresh_returns_only_an_active_session(
    owner: ApplicationModel, sessions: SessionsRepository
) -> None:
    running = await insert_session(sessions, owner.id, **active())
    waiting = await insert_session(sessions, owner.id, **pending())

    assert await sessions.lock_for_refresh(running.id) is running
    assert await sessions.lock_for_refresh(waiting.id) is None


async def test_delete_by_subject_removes_only_that_user_in_that_application(
    applications: ApplicationsRepository, sessions: SessionsRepository
) -> None:
    first = await applications.insert(application("client-1", "One"))
    second = await applications.insert(application("client-2", "Two"))
    await insert_session(sessions, first.id, **active(token_hash="a", subject="u1"))
    await insert_session(sessions, first.id, **active(token_hash="b", subject="u1"))
    await insert_session(sessions, first.id, **active(token_hash="c", subject="u2"))
    await insert_session(sessions, second.id, **active(token_hash="d", subject="u1"))

    deleted = await sessions.delete_by_subject(first.id, "u1")

    assert deleted == 2
    assert (await sessions.select_many([], 1, 10)).total == 2
    assert await sessions.find_by_token_hash("c") is not None
    assert await sessions.find_by_token_hash("d") is not None


async def test_delete_expired_removes_the_expired_and_the_invalidated(
    owner: ApplicationModel, sessions: SessionsRepository
) -> None:
    future = NOW + timedelta(hours=2)
    await insert_session(
        sessions,
        owner.id,
        **active(token_hash="ok", idle_expires_at=future, absolute_expires_at=future),
    )
    await insert_session(
        sessions,
        owner.id,
        **active(token_hash="idle", idle_expires_at=NOW, absolute_expires_at=future),
    )
    await insert_session(
        sessions,
        owner.id,
        **active(
            token_hash="absolute", idle_expires_at=future, absolute_expires_at=NOW
        ),
    )
    await insert_session(
        sessions,
        owner.id,
        **active(
            token_hash="invalid",
            status=SessionStatus.INVALIDATED,
            idle_expires_at=future,
            absolute_expires_at=future,
        ),
    )
    await insert_session(
        sessions,
        owner.id,
        **pending(state_hash="abandoned", idle_expires_at=NOW, absolute_expires_at=NOW),
    )
    await insert_session(
        sessions,
        owner.id,
        **pending(
            state_hash="waiting", idle_expires_at=future, absolute_expires_at=future
        ),
    )

    deleted = await sessions.delete_expired(NOW + timedelta(minutes=1))

    assert deleted == 4
    remaining = await sessions.select_many([], 1, 10)
    assert sorted((m.token_hash or m.state_hash or "") for m in remaining.items) == [
        "ok",
        "waiting",
    ]


def test_the_model_is_one_type() -> None:
    assert SessionModel.__tablename__ == "sessions"


async def test_count_pending_by_address_counts_only_live_pending_logins_of_it(
    owner: ApplicationModel, sessions: SessionsRepository
) -> None:
    mine = "203.0.113.7"
    live = {
        "idle_expires_at": NOW + timedelta(minutes=5),
        "absolute_expires_at": NOW + timedelta(minutes=5),
    }
    await insert_session(
        sessions, owner.id, **pending(state_hash="a", ip_address=mine, **live)
    )
    await insert_session(
        sessions, owner.id, **pending(state_hash="b", ip_address=mine, **live)
    )
    await insert_session(
        sessions, owner.id, **pending(state_hash="c", ip_address="198.51.100.1", **live)
    )
    await insert_session(
        sessions,
        owner.id,
        **pending(
            state_hash="d",
            ip_address=mine,
            idle_expires_at=NOW,
            absolute_expires_at=NOW,
        ),
    )
    await insert_session(
        sessions, owner.id, **active(token_hash="t", ip_address=mine, **live)
    )

    assert await sessions.count_pending_by_address(mine, NOW) == 2
    assert await sessions.count_pending_by_address("192.0.2.9", NOW) == 0
