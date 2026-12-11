from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import cast

import pytest
from sqlalchemy import Table
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from nexora.configuration import SettingModel, SettingsRepository
from tests.database import BACKENDS, open_engine
from tests.fakes.fake_utc_clock import FakeUtcClock

SETTINGS_TABLE = cast("Table", SettingModel.__table__)


@pytest.fixture(params=BACKENDS)
async def engine(request: pytest.FixtureRequest) -> AsyncIterator[AsyncEngine]:
    """The engine of each backend, with the table of the settings created."""
    async with open_engine(request.param, "public", [SETTINGS_TABLE]) as created:
        yield created


@pytest.fixture
async def session(engine: AsyncEngine) -> AsyncIterator[AsyncSession]:
    """A session that is rolled back at the end of the test."""
    async with AsyncSession(engine, expire_on_commit=False) as opened:
        yield opened
        await opened.rollback()


@pytest.fixture
def settings(session: AsyncSession) -> SettingsRepository:
    clock = FakeUtcClock(datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC))
    return SettingsRepository(session, clock)
