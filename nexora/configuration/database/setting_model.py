from sqlalchemy import false
from sqlalchemy.orm import Mapped, mapped_column

from nexora.persistence import BaseModel


class SettingModel(BaseModel):
    """A row of the table ``settings`` in the schema ``public``.

    It is the table of the configuration kept in the database: ``key`` is the
    unique key of the setting (``<section>:<key>``), ``value`` its text and
    ``is_secret`` tells whether the value is encrypted with the master key. The
    rest of the columns, ``id``, ``created_at`` and ``updated_at``, are those of
    every model.
    """

    __tablename__ = "settings"
    __table_args__ = {"schema": "public"}  # noqa: RUF012

    key: Mapped[str] = mapped_column(unique=True)
    value: Mapped[str]
    is_secret: Mapped[bool] = mapped_column(default=False, server_default=false())
