from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, Uuid

from tests.persistence.models import ORDERS_TABLE


def test_a_model_has_the_common_columns() -> None:
    columns = ORDERS_TABLE.c

    assert {"id", "created_at", "updated_at"} <= set(columns.keys())
    assert ORDERS_TABLE.primary_key.columns.keys() == ["id"]
    assert isinstance(columns.id.type, Uuid)
    assert columns.id.type.python_type is UUID


def test_the_audit_columns_have_a_time_zone_and_are_never_null() -> None:
    for name in ("created_at", "updated_at"):
        column = ORDERS_TABLE.c[name]
        assert isinstance(column.type, DateTime)
        assert column.type.timezone is True
        assert column.nullable is False
        assert column.type.python_type is datetime


def test_the_constraints_are_named_after_the_convention() -> None:
    assert ORDERS_TABLE.primary_key.name == "pk_orders"
    unique = [
        constraint.name
        for constraint in ORDERS_TABLE.constraints
        if constraint.name != "pk_orders"
    ]
    assert unique == ["uq_orders_reference"]


def test_the_common_columns_have_a_comment() -> None:
    for name in ("id", "created_at", "updated_at"):
        assert ORDERS_TABLE.c[name].comment
