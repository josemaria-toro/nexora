import logging

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from nexora.errors import NotFoundError
from nexora.persistence import Database, UnitOfWork
from tests.persistence.models import OrdersRepository, order


async def test_a_block_that_ends_well_commits(database: Database) -> None:
    async with UnitOfWork(database) as unit:
        created = await OrdersRepository(unit.session).insert(order("A-1"))

    async with database.session() as reader:
        assert (await OrdersRepository(reader).select(created.id)).reference == "A-1"


async def test_a_block_that_fails_rolls_back_and_the_error_goes_on(
    database: Database,
) -> None:
    created_id = None
    with pytest.raises(ValueError, match="boom"):
        async with UnitOfWork(database) as unit:
            created = await OrdersRepository(unit.session).insert(order("A-1"))
            created_id = created.id
            raise ValueError("boom")

    assert created_id is not None
    async with database.session() as reader:
        with pytest.raises(NotFoundError):
            await OrdersRepository(reader).select(created_id)


async def test_the_repositories_share_the_session(database: Database) -> None:
    async with UnitOfWork(database) as unit:
        first = OrdersRepository(unit.session)
        second = OrdersRepository(unit.session)

        created = await first.insert(order("A-1"))

        assert (await second.select(created.id)).reference == "A-1"


async def test_the_session_is_closed_after_the_block(database: Database) -> None:
    async with UnitOfWork(database) as unit:
        session = unit.session
        assert isinstance(session, AsyncSession)

    assert not session.in_transaction()
    with pytest.raises(RuntimeError):
        _ = unit.session


async def test_the_session_is_not_available_before_the_block(
    database: Database,
) -> None:
    unit = UnitOfWork(database)

    with pytest.raises(RuntimeError):
        _ = unit.session


async def test_it_cannot_be_entered_while_in_use(database: Database) -> None:
    async with UnitOfWork(database) as unit:
        with pytest.raises(RuntimeError):
            await unit.__aenter__()


async def test_it_can_be_used_again_after_the_block(database: Database) -> None:
    unit = UnitOfWork(database)
    async with unit:
        await OrdersRepository(unit.session).insert(order("A-1"))
    async with unit:
        await OrdersRepository(unit.session).insert(order("A-2"))

    async with database.session() as reader:
        assert (await OrdersRepository(reader).select_many([], 1, 10)).total == 2


async def test_a_failing_commit_rolls_back_and_the_error_goes_on(
    database: Database, monkeypatch: pytest.MonkeyPatch
) -> None:
    unit = UnitOfWork(database)

    with pytest.raises(RuntimeError, match="commit failed"):
        async with unit:
            session = unit.session
            await OrdersRepository(session).insert(order("A-1"))
            rolled_back: list[bool] = []
            original = session.rollback

            async def failing_commit() -> None:
                raise RuntimeError("commit failed")

            async def spying_rollback() -> None:
                rolled_back.append(True)
                await original()

            monkeypatch.setattr(session, "commit", failing_commit)
            monkeypatch.setattr(session, "rollback", spying_rollback)

    assert rolled_back == [True]
    async with database.session() as reader:
        assert (await OrdersRepository(reader).select_many([], 1, 10)).items == []


async def test_the_end_of_each_block_is_logged_without_data(
    database: Database, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG, logger="nexora")
    async with UnitOfWork(database) as unit:
        await OrdersRepository(unit.session).insert(order("recognisable-reference"))
    with pytest.raises(ValueError, match="boom"):
        async with UnitOfWork(database):
            raise ValueError("boom")

    own = "\n".join(
        record.getMessage()
        for record in caplog.records
        if record.name.startswith("nexora")
    )
    assert "Unit of work committed" in own
    assert "Unit of work rolled back" in own
    assert "recognisable-reference" not in own
