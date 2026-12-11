from datetime import UTC, datetime
from typing import cast
from uuid import UUID

import pytest
from sqlalchemy import Table

from nexora.errors import ArgumentError, ConflictError
from nexora.oauth import (
    ApplicationDomainModel,
    ApplicationDomainsRepository,
    ApplicationModel,
    ApplicationsRepository,
    SessionModel,
    SessionsRepository,
    SessionStatus,
)
from nexora.persistence import BaseModel
from tests.oauth.conftest import application

NOW = datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)


def session_model(application_id: UUID, **values: object) -> SessionModel:
    data: dict[str, object] = {
        "application_id": application_id,
        "redirect_url": "https://app.example.com/home",
        "ip_address": "203.0.113.7",
        "idle_expires_at": NOW,
        "absolute_expires_at": NOW,
    }
    data.update(values)
    return SessionModel(**data)


async def insert_session(
    sessions: SessionsRepository, application_id: UUID, **values: object
) -> SessionModel:
    return await sessions.insert(session_model(application_id, **values))


def pending(**values: object) -> dict[str, object]:
    return {
        "status": SessionStatus.PENDING,
        "state_hash": "s",
        "nonce_hash": "n",
        "code_verifier_encrypted": "v",
        "browser_binding_hash": "b",
        **values,
    }


def active(**values: object) -> dict[str, object]:
    return {
        "status": SessionStatus.ACTIVE,
        "token_hash": "t",
        "subject": "user",
        "access_token_encrypted": "a",
        "access_token_expires_at": NOW,
        "last_activity_at": NOW,
        **values,
    }


async def test_an_application_is_found_by_its_client_id(
    applications: ApplicationsRepository,
) -> None:
    created = await applications.insert(application("client-1"))

    found = await applications.find_by_client_id("client-1")

    assert found is not None
    assert found.id == created.id
    assert found.is_enabled is True


async def test_an_unknown_client_id_finds_nothing(
    applications: ApplicationsRepository,
) -> None:
    assert await applications.find_by_client_id("unknown") is None


async def test_a_repeated_client_id_is_a_conflict(
    applications: ApplicationsRepository,
) -> None:
    await applications.insert(application("client-1", "One"))

    with pytest.raises(ConflictError):
        await applications.insert(application("client-1", "Two"))


async def test_an_origin_is_allowed_only_for_its_application(
    applications: ApplicationsRepository, domains: ApplicationDomainsRepository
) -> None:
    first = await applications.insert(application("client-1", "One"))
    second = await applications.insert(application("client-2", "Two"))
    await domains.insert(
        ApplicationDomainModel(
            application_id=first.id, origin="https://app.example.com"
        )
    )

    assert await domains.exists(first.id, "https://app.example.com") is True
    assert await domains.exists(second.id, "https://app.example.com") is False
    assert await domains.exists(first.id, "https://app.example.com:8443") is False
    assert await domains.exists(first.id, "https://evil.example.com") is False


async def test_an_origin_cannot_be_repeated_for_an_application(
    applications: ApplicationsRepository, domains: ApplicationDomainsRepository
) -> None:
    created = await applications.insert(application())
    await domains.insert(
        ApplicationDomainModel(
            application_id=created.id, origin="https://a.example.com"
        )
    )

    with pytest.raises(ConflictError):
        await domains.insert(
            ApplicationDomainModel(
                application_id=created.id, origin="https://a.example.com"
            )
        )


async def test_deleting_an_application_deletes_its_origins(
    applications: ApplicationsRepository, domains: ApplicationDomainsRepository
) -> None:
    created = await applications.insert(application())
    await domains.insert(
        ApplicationDomainModel(
            application_id=created.id, origin="https://a.example.com"
        )
    )

    await applications.delete(created)

    assert (await domains.select_many([], 1, 10)).total == 0


async def test_a_pending_session_with_its_login_data_is_accepted(
    applications: ApplicationsRepository, sessions: SessionsRepository
) -> None:
    created = await applications.insert(application())

    stored = await insert_session(sessions, created.id, **pending())

    assert stored.status == SessionStatus.PENDING


@pytest.mark.parametrize(
    "missing",
    [
        "state_hash",
        "nonce_hash",
        "code_verifier_encrypted",
        "browser_binding_hash",
    ],
)
async def test_a_pending_session_without_login_data_is_rejected(
    missing: str, applications: ApplicationsRepository, sessions: SessionsRepository
) -> None:
    created = await applications.insert(application())

    with pytest.raises(ArgumentError):
        await insert_session(sessions, created.id, **pending(**{missing: None}))


async def test_an_active_session_with_its_user_data_is_accepted(
    applications: ApplicationsRepository, sessions: SessionsRepository
) -> None:
    created = await applications.insert(application())

    stored = await insert_session(sessions, created.id, **active())

    assert stored.status == SessionStatus.ACTIVE


@pytest.mark.parametrize(
    "missing",
    ["token_hash", "subject", "access_token_encrypted", "access_token_expires_at"],
)
async def test_an_active_session_without_user_data_is_rejected(
    missing: str, applications: ApplicationsRepository, sessions: SessionsRepository
) -> None:
    created = await applications.insert(application())

    with pytest.raises(ArgumentError):
        await insert_session(sessions, created.id, **active(**{missing: None}))


async def test_an_unknown_status_is_rejected(
    applications: ApplicationsRepository, sessions: SessionsRepository
) -> None:
    created = await applications.insert(application())

    with pytest.raises(ArgumentError):
        await insert_session(sessions, created.id, status="OTHER")


async def test_an_application_with_sessions_cannot_be_deleted(
    applications: ApplicationsRepository,
    sessions: SessionsRepository,
) -> None:
    created = await applications.insert(application())
    await insert_session(sessions, created.id, **pending())

    with pytest.raises(ConflictError):
        await applications.delete(created)

    assert (await applications.select(created.id)).id == created.id


@pytest.mark.parametrize(
    "model", [ApplicationModel, ApplicationDomainModel, SessionModel]
)
def test_every_table_and_column_has_a_comment(model: type[BaseModel]) -> None:
    table = cast("Table", model.__table__)

    assert table.comment
    for column in table.c:
        assert column.comment, f"{table.name}.{column.name}"


@pytest.mark.parametrize("name", ["ip_address", "subject", "user_name", "user_email"])
def test_the_personal_data_columns_are_marked(name: str) -> None:
    table = cast("Table", SessionModel.__table__)

    assert "Personal data" in str(table.c[name].comment)
