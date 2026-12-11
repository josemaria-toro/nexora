import asyncio
import logging
from datetime import timedelta
from uuid import UUID

import pytest
from sqlalchemy import func, select

from nexora.cryptography import Aes256GcmCipher
from nexora.errors import ConflictError
from nexora.oauth import (
    ApplicationsRepository,
    SessionCleanup,
    SessionCleanupOptions,
    SessionModel,
    SessionOptions,
    SessionService,
    SessionsRepository,
)
from nexora.persistence import Database, UnitOfWork
from tests.fakes.fake_utc_clock import FakeUtcClock
from tests.oauth.conftest import application

LOGGER = "nexora.oauth.processes.session_cleanup"
FAST = SessionCleanupOptions(interval=timedelta(milliseconds=20))


@pytest.fixture
async def owner(database: Database, clock: FakeUtcClock) -> UUID:
    async with UnitOfWork(database) as unit:
        created = await ApplicationsRepository(unit.session, clock).insert(
            application()
        )
    return created.id


@pytest.fixture
def cleanup(
    database: Database,
    cipher: Aes256GcmCipher,
    options: SessionOptions,
    clock: FakeUtcClock,
) -> SessionCleanup:
    return SessionCleanup(database, cipher, options, FAST, clock)


async def add_session(
    database: Database,
    cipher: Aes256GcmCipher,
    options: SessionOptions,
    clock: FakeUtcClock,
    owner: UUID,
    *,
    active: bool = True,
    invalidate: bool = False,
) -> None:
    async with UnitOfWork(database) as unit:
        service = SessionService(
            SessionsRepository(unit.session, clock), cipher, options, clock
        )
        start = await service.start_login(owner, "https://app.example.com/", "::1")
        if active:
            await service.activate(
                start.session,
                subject="user-1",
                user_name=None,
                user_email=None,
                access_token="token",
                refresh_token=None,
                access_token_lifetime=timedelta(hours=1),
            )
        if invalidate:
            await service.invalidate(start.session)


async def count(database: Database) -> int:
    async with UnitOfWork(database) as unit:
        return (
            await unit.session.scalar(select(func.count()).select_from(SessionModel))
            or 0
        )


async def populate(
    database: Database,
    cipher: Aes256GcmCipher,
    options: SessionOptions,
    clock: FakeUtcClock,
    owner: UUID,
) -> None:
    """Three sessions that will be deleted and two that will stay."""
    await add_session(database, cipher, options, clock, owner)  # idle expires
    await add_session(database, cipher, options, clock, owner, active=False)  # login
    await add_session(database, cipher, options, clock, owner, invalidate=True)
    clock.advance(options.idle_timeout + timedelta(minutes=1))
    await add_session(database, cipher, options, clock, owner)
    await add_session(database, cipher, options, clock, owner, active=False)


async def test_a_pass_deletes_the_expired_and_the_invalid_sessions(
    cleanup: SessionCleanup,
    database: Database,
    cipher: Aes256GcmCipher,
    options: SessionOptions,
    clock: FakeUtcClock,
    owner: UUID,
) -> None:
    await populate(database, cipher, options, clock, owner)

    deleted = await cleanup.run_once()

    assert deleted == 3
    assert await count(database) == 2


async def test_a_pass_with_nothing_to_delete_logs_nothing(
    cleanup: SessionCleanup,
    database: Database,
    cipher: Aes256GcmCipher,
    options: SessionOptions,
    clock: FakeUtcClock,
    owner: UUID,
    caplog: pytest.LogCaptureFixture,
) -> None:
    await add_session(database, cipher, options, clock, owner)
    caplog.set_level(logging.INFO, logger=LOGGER)

    assert await cleanup.run_once() == 0

    assert caplog.records == []
    assert await count(database) == 1


async def test_the_number_deleted_is_logged(
    cleanup: SessionCleanup,
    database: Database,
    cipher: Aes256GcmCipher,
    options: SessionOptions,
    clock: FakeUtcClock,
    owner: UUID,
    caplog: pytest.LogCaptureFixture,
) -> None:
    await populate(database, cipher, options, clock, owner)
    caplog.set_level(logging.INFO, logger=LOGGER)

    await cleanup.run_once()

    assert "count=3" in caplog.text


async def test_a_pass_runs_when_the_process_starts(
    cleanup: SessionCleanup,
    database: Database,
    cipher: Aes256GcmCipher,
    options: SessionOptions,
    clock: FakeUtcClock,
    owner: UUID,
) -> None:
    await populate(database, cipher, options, clock, owner)

    async with cleanup:
        assert await count(database) == 2


class Passes:
    """Counts the passes of the process and tells when enough of them finished."""

    def __init__(self, enough: int) -> None:
        self.enough = enough
        self.finished = 0
        self.done = asyncio.Event()

    def watch(self, monkeypatch: pytest.MonkeyPatch, failing: int = 0) -> None:
        original = SessionCleanup.run_once
        passes = self

        async def watched(self: SessionCleanup) -> int:
            try:
                if passes.finished < failing:
                    raise RuntimeError("recognisable-secret")
                return await original(self)
            finally:
                passes.finished += 1
                if passes.finished >= passes.enough:
                    passes.done.set()

        monkeypatch.setattr(SessionCleanup, "run_once", watched)


async def test_the_passes_go_on_every_interval(
    cleanup: SessionCleanup,
    database: Database,
    cipher: Aes256GcmCipher,
    options: SessionOptions,
    clock: FakeUtcClock,
    owner: UUID,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await add_session(database, cipher, options, clock, owner)
    passes = Passes(enough=3)
    passes.watch(monkeypatch)

    async with cleanup:
        assert await count(database) == 1
        clock.advance(options.absolute_timeout + timedelta(seconds=1))
        async with asyncio.timeout(2):
            await passes.done.wait()

    assert await count(database) == 0


async def test_stopping_leaves_no_task_and_no_more_passes(
    cleanup: SessionCleanup,
    database: Database,
    cipher: Aes256GcmCipher,
    options: SessionOptions,
    clock: FakeUtcClock,
    owner: UUID,
) -> None:
    before = asyncio.all_tasks()
    async with cleanup:
        pass
    await add_session(database, cipher, options, clock, owner, invalidate=True)

    await asyncio.sleep(0.05)

    assert asyncio.all_tasks() == before
    assert await count(database) == 1


async def test_exiting_without_starting_does_nothing(
    cleanup: SessionCleanup,
) -> None:
    await cleanup.__aexit__(None, None, None)


async def test_starting_twice_is_refused_and_the_first_keeps_running(
    database: Database,
    cipher: Aes256GcmCipher,
    options: SessionOptions,
    clock: FakeUtcClock,
    owner: UUID,
) -> None:
    cleanup = SessionCleanup(database, cipher, options, clock=clock)

    async with cleanup:
        task = cleanup._task
        with pytest.raises(ConflictError):
            await cleanup.__aenter__()
        assert cleanup._task is task
        assert task is not None
        assert not task.done()


async def test_a_failing_pass_is_logged_by_type_and_the_next_one_retries(
    cleanup: SessionCleanup,
    database: Database,
    cipher: Aes256GcmCipher,
    options: SessionOptions,
    clock: FakeUtcClock,
    owner: UUID,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    await add_session(database, cipher, options, clock, owner, invalidate=True)
    passes = Passes(enough=2)
    passes.watch(monkeypatch, failing=1)
    caplog.set_level(logging.DEBUG)

    async with cleanup:
        async with asyncio.timeout(2):
            await passes.done.wait()

    assert await count(database) == 0
    assert "RuntimeError" in caplog.text
    assert "recognisable-secret" not in caplog.text


async def test_run_once_lets_the_errors_propagate(
    cleanup: SessionCleanup, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def broken(self: SessionService) -> int:
        raise RuntimeError("boom")

    monkeypatch.setattr(SessionService, "delete_expired", broken)

    with pytest.raises(RuntimeError):
        await cleanup.run_once()
