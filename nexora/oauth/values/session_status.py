from enum import StrEnum


class SessionStatus(StrEnum):
    """The status of a row of the table ``sessions``."""

    ACTIVE = "ACTIVE"
    INVALIDATED = "INVALIDATED"
    PENDING = "PENDING"
