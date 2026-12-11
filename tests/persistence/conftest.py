from collections.abc import AsyncIterator
from datetime import UTC, datetime

import pytest
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from nexora.persistence import Database
from tests.database import BACKENDS, open_database, open_engine
from tests.fakes.fake_utc_clock import FakeUtcClock
from tests.persistence.models import (
    ORDER_LINES_TABLE,
    ORDERS_TABLE,
    TICKETS_TABLE,
    OrderLinesRepository,
    OrdersRepository,
    TicketsRepository,
)


@pytest.fixture(params=BACKENDS)
async def engine(request: pytest.FixtureRequest) -> AsyncIterator[AsyncEngine]:
    """The engine of each backend, with the table of the tests created."""
    tables = [ORDERS_TABLE, ORDER_LINES_TABLE, TICKETS_TABLE]
    async with open_engine(request.param, "app", tables) as created:
        yield created


@pytest.fixture(params=BACKENDS)
async def database(request: pytest.FixtureRequest) -> AsyncIterator[Database]:
    """The database of each backend, with the table of the tests created."""
    tables = [ORDERS_TABLE, ORDER_LINES_TABLE, TICKETS_TABLE]
    async with open_database(request.param, "app", tables) as created:
        yield created


@pytest.fixture
async def session(engine: AsyncEngine) -> AsyncIterator[AsyncSession]:
    """A session that is rolled back at the end of the test."""
    async with AsyncSession(engine, expire_on_commit=False) as opened:
        yield opened
        await opened.rollback()


@pytest.fixture
def clock() -> FakeUtcClock:
    return FakeUtcClock(datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC))


@pytest.fixture
def repository(session: AsyncSession, clock: FakeUtcClock) -> OrdersRepository:
    return OrdersRepository(session, clock)


@pytest.fixture
def lines(session: AsyncSession, clock: FakeUtcClock) -> OrderLinesRepository:
    return OrderLinesRepository(session, clock)


@pytest.fixture
def tickets(session: AsyncSession, clock: FakeUtcClock) -> TicketsRepository:
    return TicketsRepository(session, clock)
