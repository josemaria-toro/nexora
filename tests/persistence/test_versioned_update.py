import pytest
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from nexora.errors import ConflictError
from nexora.persistence import VersionedModel
from tests.persistence.models import TICKETS_TABLE, Ticket, TicketsRepository


def test_the_version_column_is_an_integer_that_is_never_null() -> None:
    column = TICKETS_TABLE.c.version

    assert column.nullable is False
    assert column.type.python_type is int
    assert issubclass(Ticket, VersionedModel)


async def test_insert_sets_the_first_version(tickets: TicketsRepository) -> None:
    inserted = await tickets.insert(Ticket(title="a"))

    assert inserted.version == 1


async def test_update_with_the_stored_version_increments_it(
    tickets: TicketsRepository,
) -> None:
    created = await tickets.insert(Ticket(title="a"))

    updated = await tickets.update(Ticket(id=created.id, version=1, status="OPEN"))

    assert updated.status == "OPEN"
    assert updated.version == 2


async def test_update_with_a_stale_version_raises_conflict(
    tickets: TicketsRepository,
) -> None:
    created = await tickets.insert(Ticket(title="a"))
    await tickets.update(Ticket(id=created.id, version=1, status="OPEN"))

    with pytest.raises(ConflictError) as error:
        await tickets.update(Ticket(id=created.id, version=1, status="CLOSED"))

    assert "changed by someone else" in str(error.value)
    assert (await tickets.select(created.id)).status == "OPEN"


async def test_update_without_a_version_is_not_compared(
    tickets: TicketsRepository,
) -> None:
    created = await tickets.insert(Ticket(title="a"))

    updated = await tickets.update(Ticket(id=created.id, status="OPEN"))

    assert updated.status == "OPEN"
    assert updated.version == 2


async def test_update_of_the_stored_instance_increments_the_version(
    tickets: TicketsRepository,
) -> None:
    created = await tickets.insert(Ticket(title="a"))
    created.status = "OPEN"

    updated = await tickets.update(created)

    assert updated is created
    assert updated.version == 2


async def test_the_session_is_usable_after_a_stale_update(
    tickets: TicketsRepository,
) -> None:
    created = await tickets.insert(Ticket(title="a"))
    await tickets.update(Ticket(id=created.id, version=1, status="OPEN"))
    with pytest.raises(ConflictError):
        await tickets.update(Ticket(id=created.id, version=1, status="X"))

    assert (await tickets.select(created.id)).version == 2


async def test_a_change_between_load_and_flush_raises_conflict(
    tickets: TicketsRepository, session: AsyncSession
) -> None:
    created = await tickets.insert(Ticket(title="a"))
    await session.flush()
    await session.execute(
        update(TICKETS_TABLE).where(TICKETS_TABLE.c.id == created.id).values(version=5)
    )

    created.status = "A"
    with pytest.raises(ConflictError):
        await tickets.update(created)


def test_the_version_column_has_a_comment() -> None:
    assert TICKETS_TABLE.c.version.comment
