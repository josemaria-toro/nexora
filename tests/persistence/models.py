from typing import cast
from uuid import UUID

from sqlalchemy import Table
from sqlalchemy.orm import Mapped, mapped_column

from nexora.persistence import BaseModel, BaseRepository


class Order(BaseModel):
    """Model of the tests: the table ``orders`` of the schema ``app``."""

    __tablename__ = "orders"
    __table_args__ = {"schema": "app"}  # noqa: RUF012

    reference: Mapped[str] = mapped_column(unique=True)
    status: Mapped[str | None] = mapped_column(default=None)
    total_cents: Mapped[int | None] = mapped_column(default=None)


class NoSchemaOrder(BaseModel):
    """Model of the tests that defines a table but no schema."""

    __tablename__ = "orders_without_schema"

    reference: Mapped[str]


class OrdersRepository(BaseRepository[Order]):
    """Repository of the tests."""


def order(reference: str, status: str | None = None, **values: object) -> Order:
    """Create an order model that is not in a session."""
    return Order(reference=reference, status=status, **values)


def identifier(model: Order) -> UUID:
    """Return the identifier of a model that has been inserted."""
    return model.id


ORDERS_TABLE = cast("Table", Order.__table__)
