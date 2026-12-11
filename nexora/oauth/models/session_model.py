from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from nexora.persistence import BaseModel


class SessionModel(BaseModel):
    """A row of the table ``sessions`` in the schema ``public``.

    It is a login in progress (``PENDING``) or a session (``ACTIVE`` until it is
    ``INVALIDATED``). Credentials are never stored in the clear: the cookie, the
    state, the nonce and the browser binding are SHA-256 hashes and the code verifier
    and the tokens are encrypted. The database rejects a pending session without its
    login data and an active session without its user data.

    Personal data: ``subject``, ``user_name``, ``user_email`` and ``ip_address``.
    """

    __tablename__ = "sessions"
    __table_args__ = (
        CheckConstraint(
            "status IN ('PENDING', 'ACTIVE', 'INVALIDATED')", name="status_values"
        ),
        CheckConstraint(
            "status <> 'PENDING' OR (state_hash IS NOT NULL AND nonce_hash IS NOT NULL"
            " AND code_verifier_encrypted IS NOT NULL"
            " AND browser_binding_hash IS NOT NULL)",
            name="pending_has_login_data",
        ),
        CheckConstraint(
            "status <> 'ACTIVE' OR (token_hash IS NOT NULL AND subject IS NOT NULL"
            " AND access_token_encrypted IS NOT NULL"
            " AND access_token_expires_at IS NOT NULL"
            " AND last_activity_at IS NOT NULL)",
            name="active_has_user_data",
        ),
        Index("ix_sessions_subject", "subject"),
        Index("ix_sessions_idle_expires_at", "idle_expires_at"),
        Index("ix_sessions_absolute_expires_at", "absolute_expires_at"),
        {
            "schema": "public",
            "comment": "Logins in progress and sessions of the users.",
        },
    )

    application_id: Mapped[UUID] = mapped_column(
        ForeignKey("public.applications.id", ondelete="RESTRICT"),
        comment="Application the session belongs to; it cannot be deleted while used",
    )
    status: Mapped[str] = mapped_column(
        String, comment="PENDING (login in progress), ACTIVE or INVALIDATED"
    )
    redirect_url: Mapped[str] = mapped_column(
        comment="Frontend URL to return to when the login ends"
    )
    ip_address: Mapped[str] = mapped_column(
        String(45),
        comment="Address of the client that started the login. Personal data.",
    )
    state_hash: Mapped[str | None] = mapped_column(
        unique=True, default=None, comment="SHA-256 of the state of the login"
    )
    nonce_hash: Mapped[str | None] = mapped_column(
        default=None, comment="SHA-256 of the nonce of the login"
    )
    code_verifier_encrypted: Mapped[str | None] = mapped_column(
        default=None, comment="Encrypted PKCE code verifier"
    )
    browser_binding_hash: Mapped[str | None] = mapped_column(
        default=None,
        comment="SHA-256 of the value that binds the login to its browser",
    )
    token_hash: Mapped[str | None] = mapped_column(
        unique=True, default=None, comment="SHA-256 of the value of the session cookie"
    )
    subject: Mapped[str | None] = mapped_column(
        default=None,
        comment="Identifier of the user in the identity provider. Personal data.",
    )
    user_name: Mapped[str | None] = mapped_column(
        default=None, comment="Name of the user; null when unknown. Personal data."
    )
    user_email: Mapped[str | None] = mapped_column(
        default=None, comment="Email of the user; null when unknown. Personal data."
    )
    access_token_encrypted: Mapped[str | None] = mapped_column(
        default=None, comment="Encrypted access token"
    )
    refresh_token_encrypted: Mapped[str | None] = mapped_column(
        default=None, comment="Encrypted refresh token; null when none was issued"
    )
    access_token_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), default=None, comment="Expiration of the access token"
    )
    idle_expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), comment="Expiration by inactivity"
    )
    absolute_expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), comment="Expiration that activity cannot extend"
    )
    last_activity_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), default=None, comment="Last request of the session"
    )
    last_refreshed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), default=None, comment="Last refresh of the tokens"
    )
