from datetime import datetime
from typing import Any, cast
from uuid import UUID

from sqlalchemy import ColumnElement, CursorResult, Delete, delete, func, or_, select

from nexora.oauth.models.session_model import SessionModel
from nexora.oauth.values.session_status import SessionStatus
from nexora.persistence import BaseRepository


class SessionsRepository(BaseRepository[SessionModel]):
    """Repository of the sessions and the logins in progress.

    Besides the common operations it offers the queries that return ``None`` when
    nothing matches, which is normal for an unknown cookie, and updates that can
    write nulls, which the partial ``update`` of the base cannot. Like every
    repository it flushes but never commits.
    """

    async def activate(
        self,
        model: SessionModel,
        *,
        token_hash: str,
        subject: str,
        user_name: str | None,
        user_email: str | None,
        access_token_encrypted: str,
        refresh_token_encrypted: str | None,
        access_token_expires_at: datetime,
        idle_expires_at: datetime,
        absolute_expires_at: datetime,
        now: datetime,
    ) -> SessionModel:
        """Turn a pending session into an active one and clear its login data."""
        model.status = SessionStatus.ACTIVE
        model.token_hash = token_hash
        model.subject = subject
        model.user_name = user_name
        model.user_email = user_email
        model.access_token_encrypted = access_token_encrypted
        model.refresh_token_encrypted = refresh_token_encrypted
        model.access_token_expires_at = access_token_expires_at
        model.idle_expires_at = idle_expires_at
        model.absolute_expires_at = absolute_expires_at
        model.last_activity_at = now
        model.state_hash = None
        model.nonce_hash = None
        model.browser_binding_hash = None
        model.code_verifier_encrypted = None
        return await self._save(model)

    async def count_pending_by_address(self, ip_address: str, now: datetime) -> int:
        """Count the logins in progress of a client address.

        Returns:
            The number of ``PENDING`` sessions of the address that have not expired.
        """
        statement = (
            select(func.count())
            .select_from(SessionModel)
            .where(
                SessionModel.status == SessionStatus.PENDING,
                SessionModel.ip_address == ip_address,
                SessionModel.idle_expires_at > now,
                SessionModel.absolute_expires_at > now,
            )
        )
        return int(await self._session.scalar(statement) or 0)

    async def delete_by_subject(self, application_id: UUID, subject: str) -> int:
        """Delete every session of a user in an application.

        Returns:
            The number of rows deleted.
        """
        statement = delete(SessionModel).where(
            SessionModel.application_id == application_id,
            SessionModel.subject == subject,
        )
        return await self._delete(statement)

    async def delete_expired(self, now: datetime) -> int:
        """Delete the invalidated sessions and those whose expiration has passed.

        Returns:
            The number of rows deleted.
        """
        statement = delete(SessionModel).where(
            or_(
                SessionModel.status == SessionStatus.INVALIDATED,
                SessionModel.idle_expires_at < now,
                SessionModel.absolute_expires_at < now,
            )
        )
        return await self._delete(statement)

    async def find_by_state_hash(self, state_hash: str) -> SessionModel | None:
        """Return the session with the hash of a state, or ``None``."""
        return await self._find(SessionModel.state_hash == state_hash)

    async def find_by_token_hash(self, token_hash: str) -> SessionModel | None:
        """Return the session with the hash of a cookie value, or ``None``."""
        return await self._find(SessionModel.token_hash == token_hash)

    async def invalidate(self, model: SessionModel) -> SessionModel:
        """Mark a session as invalidated."""
        model.status = SessionStatus.INVALIDATED
        return await self._save(model)

    async def lock_for_refresh(self, identifier: UUID) -> SessionModel | None:
        """Lock an active session so that only one request refreshes its tokens.

        The row is locked until the transaction ends (``FOR UPDATE SKIP LOCKED``,
        which SQLite ignores).

        Returns:
            The session with its current values, or ``None`` when it does not exist,
            is not active or is already locked by another transaction.
        """
        statement = (
            select(SessionModel)
            .where(
                SessionModel.id == identifier,
                SessionModel.status == SessionStatus.ACTIVE,
            )
            .with_for_update(skip_locked=True)
            .execution_options(populate_existing=True)
        )
        return await self._session.scalar(statement)

    async def store_tokens(
        self,
        model: SessionModel,
        *,
        access_token_encrypted: str,
        refresh_token_encrypted: str | None,
        access_token_expires_at: datetime,
        now: datetime,
    ) -> SessionModel:
        """Store the tokens of a refresh; the refresh token is kept if none came."""
        model.access_token_encrypted = access_token_encrypted
        if refresh_token_encrypted is not None:
            model.refresh_token_encrypted = refresh_token_encrypted
        model.access_token_expires_at = access_token_expires_at
        model.last_refreshed_at = now
        return await self._save(model)

    async def touch(
        self, model: SessionModel, *, idle_expires_at: datetime, now: datetime
    ) -> SessionModel:
        """Record the activity of a session and move its idle expiration."""
        model.idle_expires_at = idle_expires_at
        model.last_activity_at = now
        return await self._save(model)

    async def _delete(self, statement: Delete) -> int:
        result = await self._session.execute(statement)
        await self._session.flush()
        return cast("CursorResult[Any]", result).rowcount

    async def _find(self, criterion: ColumnElement[bool]) -> SessionModel | None:
        return await self._session.scalar(select(SessionModel).where(criterion))

    async def _save(self, model: SessionModel) -> SessionModel:
        model.updated_at = self._clock()
        await self._session.flush()
        return model
