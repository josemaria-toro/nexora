import logging
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from nexora.core import IdentifierGenerator
from nexora.errors import (
    ArgumentError,
    ConfigurationError,
    ConflictError,
    NotFoundError,
)
from nexora.persistence import BaseRepository
from tests.fakes.fake_utc_clock import FakeUtcClock
from tests.persistence.models import (
    NoSchemaOrder,
    Order,
    OrderLine,
    OrderLinesRepository,
    OrdersRepository,
    order,
)

SECRET = "secret-value-123"


# --- construction ------------------------------------------------------------


def test_a_repository_for_a_model(session: AsyncSession) -> None:
    assert OrdersRepository(session) is not None


def test_the_clock_defaults_to_the_system_one(session: AsyncSession) -> None:
    assert OrdersRepository(session)._clock().tzinfo is UTC


def test_a_class_that_does_not_state_its_model_is_rejected(
    session: AsyncSession,
) -> None:
    with pytest.raises(ConfigurationError):
        BaseRepository(session)

    class Unstated[M: Order](BaseRepository[M]):
        pass

    with pytest.raises(ConfigurationError):
        Unstated(session)


def test_a_model_without_a_schema_is_rejected(session: AsyncSession) -> None:
    class NoSchemaRepository(BaseRepository[NoSchemaOrder]):
        pass

    with pytest.raises(ConfigurationError):
        NoSchemaRepository(session)


def test_a_subclass_of_a_repository_keeps_the_model(session: AsyncSession) -> None:
    class Specific(OrdersRepository):
        pass

    assert Specific(session)._model_type is Order


# --- insert and select ---------------------------------------------------------


async def test_insert_generates_a_uuid7_and_equal_dates(
    repository: OrdersRepository, clock: FakeUtcClock
) -> None:
    inserted = await repository.insert(order("A-1"))

    assert isinstance(inserted.id, UUID)
    assert inserted.id.version == 7
    assert inserted.created_at == inserted.updated_at == clock()
    assert (await repository.select(inserted.id)).reference == "A-1"


async def test_insert_keeps_the_identifier_it_is_given(
    repository: OrdersRepository,
) -> None:
    identifier = IdentifierGenerator.uuid7()
    model = order("A-1")
    model.id = identifier

    assert (await repository.insert(model)).id == identifier


async def test_insert_with_an_existing_identifier_is_a_conflict(
    repository: OrdersRepository,
) -> None:
    first = await repository.insert(order("A-1"))
    duplicate = order("A-2")
    duplicate.id = first.id

    with pytest.raises(ConflictError):
        await repository.insert(duplicate)

    # the session remains usable
    assert (await repository.select(first.id)).reference == "A-1"
    assert (await repository.insert(order("A-3"))).reference == "A-3"


async def test_insert_with_an_identifier_of_another_session_row_is_a_conflict(
    repository: OrdersRepository, session: AsyncSession
) -> None:
    first = await repository.insert(order("A-1"))
    session.expunge(first)
    duplicate = order("A-2")
    duplicate.id = first.id

    with pytest.raises(ConflictError):
        await repository.insert(duplicate)


async def test_insert_with_a_repeated_unique_value_is_a_conflict(
    repository: OrdersRepository,
) -> None:
    await repository.insert(order("A-1"))

    with pytest.raises(ConflictError):
        await repository.insert(order("A-1"))

    assert (await repository.insert(order("A-2"))).reference == "A-2"


async def test_a_conflict_does_not_expose_the_values(
    repository: OrdersRepository,
) -> None:
    await repository.insert(order(SECRET))

    with pytest.raises(ConflictError) as error:
        await repository.insert(order(SECRET))

    assert SECRET not in str(error.value)
    assert SECRET not in error.value.message
    assert error.value.__cause__ is None


async def test_select_a_missing_identifier_is_not_found(
    repository: OrdersRepository,
) -> None:
    with pytest.raises(NotFoundError):
        await repository.select(uuid4())


async def test_the_caller_can_roll_back_an_insert(
    repository: OrdersRepository, session: AsyncSession
) -> None:
    inserted = await repository.insert(order("A-1"))

    await session.rollback()

    with pytest.raises(NotFoundError):
        await repository.select(inserted.id)


async def test_the_operations_log_without_values(
    repository: OrdersRepository, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG, logger="nexora.persistence")
    inserted = await repository.insert(order(SECRET, status=SECRET))
    await repository.select(inserted.id)
    await repository.select_many([], 1, 10)
    await repository.update(order("other", id=inserted.id, status=SECRET))
    await repository.delete(inserted)

    assert len(caplog.records) == 5
    assert SECRET not in caplog.text


# --- select_many ---------------------------------------------------------------


async def fill(repository: OrdersRepository, count: int) -> list[Order]:
    return [
        await repository.insert(
            order(f"R-{number:03}", status="PAID" if number % 2 else "PENDING")
        )
        for number in range(count)
    ]


async def test_select_many_pages_in_order_of_identifier(
    repository: OrdersRepository,
) -> None:
    created = await fill(repository, 25)

    first = await repository.select_many([], 1, 10)
    second = await repository.select_many([], 2, 10)
    third = await repository.select_many([], 3, 10)

    items = first.items + second.items + third.items
    assert [m.id for m in items] == [m.id for m in created]
    assert [len(first.items), len(second.items), len(third.items)] == [10, 10, 5]
    assert [first.page, first.page_size, first.total] == [1, 10, 25]
    assert [first.has_next, second.has_next, third.has_next] == [True, True, False]
    assert third.total_pages == 3


async def test_select_many_applies_every_criterion(
    repository: OrdersRepository,
) -> None:
    await fill(repository, 25)

    found = await repository.select_many(
        [Order.status == "PAID", Order.reference > "R-010"], 1, 100
    )

    expected = [f"R-{n:03}" for n in range(11, 25) if n % 2]
    assert [m.reference for m in found.items] == expected
    assert found.total == len(expected)


async def test_select_many_without_matches_is_empty(
    repository: OrdersRepository,
) -> None:
    await fill(repository, 3)

    found = await repository.select_many([Order.status == "NONE"], 1, 10)

    assert found.items == []
    assert (found.total, found.total_pages, found.has_next) == (0, 0, False)


async def test_select_many_beyond_the_last_page_is_empty(
    repository: OrdersRepository,
) -> None:
    await fill(repository, 3)

    found = await repository.select_many([], 2, 10)

    assert found.items == []
    assert (found.total, found.has_next) == (3, False)


async def test_select_many_orders_by_the_given_expressions(
    repository: OrdersRepository,
) -> None:
    await fill(repository, 5)

    found = await repository.select_many([], 1, 10, [Order.reference.desc()])

    assert [m.reference for m in found.items] == [f"R-{n:03}" for n in range(4, -1, -1)]


async def test_select_many_pages_are_stable_when_the_order_has_ties(
    repository: OrdersRepository,
) -> None:
    created = await fill(repository, 25)

    pages = [
        await repository.select_many([], number, 10, [Order.status.asc()])
        for number in (1, 2, 3)
    ]

    items = [m for page in pages for m in page.items]
    assert sorted(m.id for m in items) == sorted(m.id for m in created)
    assert len({m.id for m in items}) == 25
    keys = [(m.status, m.id) for m in items]
    assert keys == sorted(keys, key=lambda key: (str(key[0]), key[1]))


@pytest.mark.parametrize("page", [0, -1, 1.5, "1", None, True, 10_001, 10**30])
async def test_an_invalid_page_number_is_rejected(
    repository: OrdersRepository, page: object
) -> None:
    with pytest.raises(ArgumentError):
        await repository.select_many([], page, 10)  # type: ignore[arg-type]


async def test_the_last_allowed_page_is_empty_not_an_error(
    repository: OrdersRepository,
) -> None:
    page = await repository.select_many([], OrdersRepository.MAX_PAGE, 10)

    assert page.items == []


async def test_the_maximum_page_can_be_overridden(session: AsyncSession) -> None:
    class Shallow(OrdersRepository):
        MAX_PAGE = 2

    with pytest.raises(ArgumentError):
        await Shallow(session).select_many([], 3, 10)


@pytest.mark.parametrize("size", [0, 5, 20, 101, -10, 10.0, "10", None, True])
async def test_an_invalid_page_size_is_rejected(
    repository: OrdersRepository, size: object
) -> None:
    with pytest.raises(ArgumentError):
        await repository.select_many([], 1, size)  # type: ignore[arg-type]


@pytest.mark.parametrize("size", [10, 25, 50, 100])
async def test_the_valid_page_sizes_are_accepted(
    repository: OrdersRepository, size: int
) -> None:
    assert (await repository.select_many([], 1, size)).items == []


# --- update --------------------------------------------------------------------


async def test_update_copies_only_the_values_that_are_not_null(
    repository: OrdersRepository, clock: FakeUtcClock
) -> None:
    created = await repository.insert(order("A-1", status="PENDING", total_cents=500))
    clock.advance(timedelta(minutes=5))

    updated = await repository.update(order("", id=created.id, status="PAID"))

    assert updated.status == "PAID"
    assert updated.total_cents == 500
    assert updated.reference == ""  # a value that is not null is copied, even empty
    assert updated.id == created.id
    assert updated.created_at == created.created_at
    assert updated.updated_at == created.created_at + timedelta(minutes=5)


async def test_update_does_not_change_the_audit_values_it_is_given(
    repository: OrdersRepository, clock: FakeUtcClock
) -> None:
    created = await repository.insert(order("A-1"))
    clock.advance(timedelta(minutes=1))
    other = order("A-1", id=created.id)
    other.created_at = datetime(2000, 1, 1, tzinfo=UTC)
    other.updated_at = datetime(2000, 1, 1, tzinfo=UTC)

    updated = await repository.update(other)

    assert updated.created_at == created.created_at
    assert updated.updated_at == clock()


async def test_update_of_the_stored_instance(repository: OrdersRepository) -> None:
    created = await repository.insert(order("A-1"))
    created.status = "PAID"

    assert (await repository.update(created)).status == "PAID"


async def test_update_of_a_missing_row_is_not_found(
    repository: OrdersRepository,
) -> None:
    with pytest.raises(NotFoundError):
        await repository.update(order("A-1", id=uuid4()))


async def test_update_without_identifier_is_not_found(
    repository: OrdersRepository,
) -> None:
    with pytest.raises(NotFoundError):
        await repository.update(order("A-1"))


async def test_update_with_a_repeated_unique_value_is_a_conflict(
    repository: OrdersRepository,
) -> None:
    await repository.insert(order("A-1"))
    second = await repository.insert(order("A-2"))

    with pytest.raises(ConflictError):
        await repository.update(order("A-1", id=second.id))


# --- delete --------------------------------------------------------------------


async def test_delete_by_identifier(repository: OrdersRepository) -> None:
    created = await repository.insert(order("A-1"))

    await repository.delete(created.id)

    with pytest.raises(NotFoundError):
        await repository.select(created.id)


async def test_delete_by_model(repository: OrdersRepository) -> None:
    created = await repository.insert(order("A-1"))

    await repository.delete(order("other", id=created.id))

    assert (await repository.select_many([], 1, 10)).items == []


async def test_delete_of_a_missing_row_is_not_found(
    repository: OrdersRepository,
) -> None:
    with pytest.raises(NotFoundError):
        await repository.delete(uuid4())


async def test_delete_of_a_referenced_row_is_a_conflict_and_session_is_usable(
    repository: OrdersRepository, lines: OrderLinesRepository
) -> None:
    parent = await repository.insert(order(SECRET))
    await lines.insert(OrderLine(order_id=parent.id, sku="sku-1"))

    with pytest.raises(ConflictError) as error:
        await repository.delete(parent.id)

    assert "in use" in error.value.message
    assert SECRET not in str(error.value)
    assert error.value.__cause__ is None
    assert (await repository.select(parent.id)).reference == SECRET


# --- integrity violations that are not duplicates ---------------------------------


async def test_insert_with_a_missing_foreign_key_is_not_a_conflict(
    repository: OrdersRepository, lines: OrderLinesRepository
) -> None:
    with pytest.raises(ArgumentError) as error:
        await lines.insert(OrderLine(order_id=uuid4(), sku=SECRET))

    assert not isinstance(error.value, ConflictError)
    assert SECRET not in str(error.value)
    assert error.value.__cause__ is None
    assert (await repository.insert(order("A-1"))).reference == "A-1"


async def test_insert_with_a_null_in_a_required_column_is_not_a_conflict(
    repository: OrdersRepository, lines: OrderLinesRepository
) -> None:
    parent = await repository.insert(order("A-1"))

    with pytest.raises(ArgumentError):
        await lines.insert(OrderLine(order_id=parent.id, sku=None))

    assert (await repository.insert(order("A-2"))).reference == "A-2"


async def test_update_with_a_missing_foreign_key_is_not_a_conflict(
    repository: OrdersRepository, lines: OrderLinesRepository
) -> None:
    parent = await repository.insert(order("A-1"))
    line = await lines.insert(OrderLine(order_id=parent.id, sku="sku-1"))

    with pytest.raises(ArgumentError):
        await lines.update(OrderLine(id=line.id, order_id=uuid4()))

    assert (await repository.insert(order("A-2"))).reference == "A-2"
