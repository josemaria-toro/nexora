from sqlalchemy.orm import Mapped, declared_attr, mapped_column

from nexora.persistence.base_model import BaseModel


class VersionedModel(BaseModel):
    """Base of the models that protect their updates from lost updates.

    It adds the column ``version``, an integer that is never null. The database
    layer sets it to 1 when the row is inserted and increments it on every update
    (the ``version_id_col`` mapper argument of SQLAlchemy), and an update is only
    applied when the stored version is the one that was read.

    ``BaseRepository.update`` compares the version of the model it receives with
    the stored one: a client sends back the ``version`` it read, and a stale
    value raises ``ConflictError``. A model whose ``version`` is ``None`` is not
    compared. Models that do not inherit from it keep the previous behaviour.
    """

    __abstract__ = True

    version: Mapped[int] = mapped_column(
        nullable=False,
        comment="Row version for optimistic concurrency; incremented on every update",
    )

    @declared_attr.directive
    def __mapper_args__(cls) -> dict[str, object]:  # noqa: N805
        return {"version_id_col": cls.version}
