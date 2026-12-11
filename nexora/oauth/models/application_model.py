from sqlalchemy import true
from sqlalchemy.orm import Mapped, mapped_column

from nexora.persistence import BaseModel


class ApplicationModel(BaseModel):
    """A row of the table ``applications`` in the schema ``public``.

    An application is a client that can authenticate against the identity provider.
    ``client_id`` is the identifier defined in the identity provider, which the
    frontend sends to start the login. The client secret is never stored here:
    ``client_secret_key`` is the configuration key it is read from.
    """

    __tablename__ = "applications"
    __table_args__ = {  # noqa: RUF012
        "schema": "public",
        "comment": "Clients that can authenticate against the identity provider.",
    }

    client_id: Mapped[str] = mapped_column(
        unique=True, comment="Client identifier defined in the identity provider"
    )
    name: Mapped[str] = mapped_column(unique=True, comment="Name of the application")
    is_enabled: Mapped[bool] = mapped_column(
        default=True, server_default=true(), comment="Whether it can authenticate"
    )
    tenant_id: Mapped[str] = mapped_column(comment="Tenant of the identity provider")
    client_secret_key: Mapped[str] = mapped_column(
        comment="Configuration key of the client secret; never the secret"
    )
    scopes: Mapped[str] = mapped_column(comment="Scopes requested, separated by spaces")
    error_url: Mapped[str] = mapped_column(
        comment="URL where the frontend is sent when the login fails"
    )
