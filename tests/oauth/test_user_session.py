from datetime import UTC, datetime
from uuid import uuid4

import pytest
from starlette.requests import Request

from nexora.errors import AuthenticationError
from nexora.oauth import UserSession
from nexora.oauth.values.user_session import STATE_KEY


def request(state: dict[str, object] | None) -> Request:
    scope: dict[str, object] = {"type": "http", "headers": []}
    if state is not None:
        scope["state"] = state
    return Request(scope)


def user_session() -> UserSession:
    return UserSession(uuid4(), uuid4(), "user-1", "Ada", None, "secret-token")


def test_the_expiration_of_the_access_token_is_optional_and_visible() -> None:
    expires_at = datetime(2026, 1, 1, tzinfo=UTC)
    session = UserSession(
        uuid4(), uuid4(), "user-1", None, None, "secret-token", expires_at
    )

    assert user_session().access_token_expires_at is None
    assert session.access_token_expires_at == expires_at
    assert "secret-token" not in repr(session)


def test_the_session_is_read_from_the_request() -> None:
    session = user_session()

    assert UserSession.of(request({STATE_KEY: session})) is session


@pytest.mark.parametrize("state", [None, {}, {STATE_KEY: "not a session"}])
def test_a_request_without_a_session_is_refused(
    state: dict[str, object] | None,
) -> None:
    with pytest.raises(AuthenticationError):
        UserSession.of(request(state))


def test_the_access_token_is_not_in_the_representation() -> None:
    assert "secret-token" not in repr(user_session())
