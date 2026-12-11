from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, MetaData
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class BaseModel(DeclarativeBase):
    """Base of the models: the columns every table has and the names of its constraints.

    Every table has a UUID primary key ``id``, which the application sets, and the
    audit columns ``created_at`` and ``updated_at``, timestamps with time zone that
    are never null. The constraints and indexes are named after the database guide:
    ``pk_``, ``fk_``, ``uq_``, ``ck_`` and ``ix_`` followed by the table and columns.

    A model inherits from it and defines ``__tablename__`` and the schema in
    ``__table_args__ = {"schema": "<schema>", "comment": "<purpose>"}``, so the
    table has a comment.
    """

    __abstract__ = True

    metadata = MetaData(
        naming_convention={
            "pk": "pk_%(table_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s",
            "uq": "uq_%(table_name)s_%(column_0_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "ix": "ix_%(table_name)s_%(column_0_label)s",
        }
    )

    id: Mapped[UUID] = mapped_column(
        primary_key=True, comment="Primary key, a UUID set by the application"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), comment="Creation instant, with time zone"
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), comment="Instant of the last update, with time zone"
    )
