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
    __table_args__ = {  # noqa: RUF012
        "schema": "public",
        "comment": "Application settings read by the configuration provider.",
    }

    key: Mapped[str] = mapped_column(
        unique=True,
        comment="Setting key in the form section:key (for example, session:idleTime).",
    )
    value: Mapped[str] = mapped_column(
        comment="Value as text; base64(nonce + ciphertext) when is_secret is true."
    )
    is_secret: Mapped[bool] = mapped_column(
        default=False,
        server_default=false(),
        comment="True when the value is encrypted with the master key.",
    )
