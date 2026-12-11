from uuid import UUID

from sqlalchemy import ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from nexora.persistence import BaseModel


class ApplicationDomainModel(BaseModel):
    """A row of the table ``application_domains`` in the schema ``public``.

    It is a frontend origin (scheme, host and port) an application may return to
    when the login ends. It is deleted with its application.
    """

    __tablename__ = "application_domains"
    __table_args__ = (
        UniqueConstraint(
            "application_id",
            "origin",
            name="uq_application_domains_application_id_origin",
        ),
        {
            "schema": "public",
            "comment": "Frontend origins an application may return to after the login.",
        },
    )

    application_id: Mapped[UUID] = mapped_column(
        ForeignKey("public.applications.id", ondelete="CASCADE"),
        comment="Application the origin belongs to; deleted with it",
    )
    origin: Mapped[str] = mapped_column(
        comment="Scheme, host and port, for example https://app.example.com"
    )
