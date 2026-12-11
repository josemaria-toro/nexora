from typing import cast
from uuid import UUID

from sqlalchemy import ForeignKey, Table
from sqlalchemy.orm import Mapped, mapped_column

from nexora.persistence import BaseModel, BaseRepository, VersionedModel


class Order(BaseModel):
    """Model of the tests: the table ``orders`` of the schema ``app``."""

    __tablename__ = "orders"
    __table_args__ = {"schema": "app"}  # noqa: RUF012

    reference: Mapped[str] = mapped_column(unique=True)
    status: Mapped[str | None] = mapped_column(default=None)
    total_cents: Mapped[int | None] = mapped_column(default=None)


class OrderLine(BaseModel):
    """Model of the tests that references an order and has a required column."""

    __tablename__ = "order_lines"
    __table_args__ = {"schema": "app"}  # noqa: RUF012

    order_id: Mapped[UUID] = mapped_column(ForeignKey("app.orders.id"))
    sku: Mapped[str]


class Ticket(VersionedModel):
    """Model of the tests that protects its updates with a version."""

    __tablename__ = "tickets"
    __table_args__ = {"schema": "app"}  # noqa: RUF012

    title: Mapped[str]
    status: Mapped[str | None] = mapped_column(default=None)


class NoSchemaOrder(BaseModel):
    """Model of the tests that defines a table but no schema."""

    __tablename__ = "orders_without_schema"

    reference: Mapped[str]


class OrdersRepository(BaseRepository[Order]):
    """Repository of the tests."""


class OrderLinesRepository(BaseRepository[OrderLine]):
    """Repository of the tests over the lines of the orders."""


class TicketsRepository(BaseRepository[Ticket]):
    """Repository of the tests over the versioned tickets."""


def order(reference: str, status: str | None = None, **values: object) -> Order:
    """Create an order model that is not in a session."""
    return Order(reference=reference, status=status, **values)


def identifier(model: Order) -> UUID:
    """Return the identifier of a model that has been inserted."""
    return model.id


ORDERS_TABLE = cast("Table", Order.__table__)
ORDER_LINES_TABLE = cast("Table", OrderLine.__table__)
TICKETS_TABLE = cast("Table", Ticket.__table__)
