import base64
import secrets
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import cast

import pytest
from sqlalchemy import Table
from sqlalchemy.ext.asyncio import AsyncSession

from nexora.cryptography import Aes256GcmCipher, Aes256GcmCipherOptions
from nexora.oauth import (
    ApplicationDomainModel,
    ApplicationDomainsRepository,
    ApplicationModel,
    ApplicationsRepository,
    SessionModel,
    SessionOptions,
    SessionService,
    SessionsRepository,
)
from nexora.persistence import Database
from tests.database import BACKENDS, open_database
from tests.fakes.fake_utc_clock import FakeUtcClock

CLIENT_SECRET = "recognisable-client-secret"

TABLES = [
    cast("Table", ApplicationModel.__table__),
    cast("Table", ApplicationDomainModel.__table__),
    cast("Table", SessionModel.__table__),
]


@pytest.fixture(params=BACKENDS)
async def database(request: pytest.FixtureRequest) -> AsyncIterator[Database]:
    """The database of each backend, with the tables of the component created."""
    async with open_database(request.param, "public", TABLES) as created:
        yield created


@pytest.fixture
async def session(database: Database) -> AsyncIterator[AsyncSession]:
    """A session that is rolled back at the end of the test."""
    async with database.session() as opened:
        yield opened
        await opened.rollback()


@pytest.fixture
def clock() -> FakeUtcClock:
    return FakeUtcClock(datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC))


@pytest.fixture
def applications(session: AsyncSession, clock: FakeUtcClock) -> ApplicationsRepository:
    return ApplicationsRepository(session, clock)


@pytest.fixture
def domains(session: AsyncSession, clock: FakeUtcClock) -> ApplicationDomainsRepository:
    return ApplicationDomainsRepository(session, clock)


@pytest.fixture
def sessions(session: AsyncSession, clock: FakeUtcClock) -> SessionsRepository:
    return SessionsRepository(session, clock)


@pytest.fixture
def cipher() -> Aes256GcmCipher:
    key = base64.b64encode(secrets.token_bytes(32)).decode()
    return Aes256GcmCipher(Aes256GcmCipherOptions(master_key=key))


@pytest.fixture
def options() -> SessionOptions:
    return SessionOptions()


@pytest.fixture
def service(
    sessions: SessionsRepository,
    cipher: Aes256GcmCipher,
    options: SessionOptions,
    clock: FakeUtcClock,
) -> SessionService:
    return SessionService(sessions, cipher, options, clock)


def application(
    client_id: str = "client-1", name: str = "Application 1"
) -> ApplicationModel:
    """Create an application model that is not in a session."""
    return ApplicationModel(
        client_id=client_id,
        name=name,
        tenant_id="tenant",
        client_secret_key="oauth:app1:clientSecret",
        scopes="openid profile",
        error_url="https://app.example.com/error",
    )
