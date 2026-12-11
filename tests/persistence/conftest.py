from collections.abc import AsyncIterator
from datetime import UTC, datetime

import pytest
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from nexora.persistence import Database
from tests.database import BACKENDS, open_database, open_engine
from tests.fakes.fake_utc_clock import FakeUtcClock
from tests.persistence.models import ORDERS_TABLE, OrdersRepository


@pytest.fixture(params=BACKENDS)
async def engine(request: pytest.FixtureRequest) -> AsyncIterator[AsyncEngine]:
    """The engine of each backend, with the table of the tests created."""
    async with open_engine(request.param, "app", [ORDERS_TABLE]) as created:
        yield created


@pytest.fixture(params=BACKENDS)
async def database(request: pytest.FixtureRequest) -> AsyncIterator[Database]:
    """The database of each backend, with the table of the tests created."""
    async with open_database(request.param, "app", [ORDERS_TABLE]) as created:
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
