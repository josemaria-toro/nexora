import logging
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from typing import Any, ClassVar, cast, get_args
from uuid import UUID

from sqlalchemy import ColumnElement, func, inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm.exc import StaleDataError

from nexora.core import IdentifierGenerator
from nexora.errors import (
    ArgumentError,
    ConfigurationError,
    ConflictError,
    NotFoundError,
)
from nexora.persistence.base_model import BaseModel
from nexora.persistence.page import Page
from nexora.persistence.versioned_model import VersionedModel

logger = logging.getLogger(__name__)


class BaseRepository[M: BaseModel]:
    """Generic repository over the table of one model.

    The class that inherits from it states the model with the generic parameter
    (``class OrdersRepository(BaseRepository[Order])``), and the model defines its
    table and its schema. The database session is given when it is created.

    The repository sends its changes to the database (``flush``) but never commits
    or rolls back: the transaction belongs to the caller. Its errors and log records
    name the model and never contain the values of the rows.

    Args:
        session: The database session.
        clock: Function that returns the current time as a timezone-aware UTC
            ``datetime``, for the audit dates; the system clock when it is ``None``.

    Raises:
        ConfigurationError: If the class does not state its model, or the model has
            no table or no schema.
    """

    PAGE_SIZES: ClassVar[tuple[int, ...]] = (10, 25, 50, 100)
    MAX_PAGE: ClassVar[int] = 10_000

    _model: ClassVar[type[BaseModel] | None] = None

    def __init__(
        self,
        session: AsyncSession,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        model = type(self)._model
        if model is None:
            raise ConfigurationError("The repository does not state its model")
        table = getattr(model, "__table__", None)
        if table is None or not table.name or not table.schema:
            raise ConfigurationError("The model must define its table and its schema")
        self._model_type = cast("type[M]", model)
        self._session = session
        self._clock = clock or self._utc_now

    def __init_subclass__(cls, **kwargs: object) -> None:
        super().__init_subclass__(**kwargs)
        for base in cls.__dict__.get("__orig_bases__", ()):
            for argument in get_args(base):
                if isinstance(argument, type) and issubclass(argument, BaseModel):
                    cls._model = argument

    async def delete(self, target: UUID | M) -> None:
        """Delete a row.

        Args:
            target: The identifier of the row, or its model, which supplies it.

        Raises:
            NotFoundError: If the row does not exist.
            ConflictError: If the row is still referenced or the database rejects
                the deletion. The session remains usable.
        """
        identifier = target if isinstance(target, UUID) else target.id
        logger.debug("Deleting %s: id=%s", self._model_type.__name__, identifier)
        row = await self._load(identifier)
        try:
            async with self._session.begin_nested():
                await self._session.delete(row)
                await self._session.flush()
        except IntegrityError:
            logger.warning(
                "Deleting %s rejected by the database: id=%s",
                self._model_type.__name__,
                identifier,
            )
            raise ConflictError(f"The {self._model_type.__name__} is in use") from None

    async def insert(self, model: M) -> M:
        """Insert a model.

        A UUID v7 is generated when the model has no identifier, and both audit
        dates are set to the current UTC time.

        Args:
            model: The model to insert.

        Returns:
            The inserted model.

        Raises:
            ConflictError: If a row with that identifier exists or a unique value is
                repeated. The session remains usable.
            ArgumentError: If a value violates another database constraint (foreign
                key, not null or check). The session remains usable.
        """
        if model.id is None:
            model.id = IdentifierGenerator.uuid7()
        elif await self._session.get(self._model_type, model.id) is not None:
            raise self._conflict()
        logger.debug("Inserting %s: id=%s", self._model_type.__name__, model.id)
        model.created_at = model.updated_at = self._clock()
        try:
            async with self._session.begin_nested():
                self._session.add(model)
                await self._session.flush()
        except IntegrityError as error:
            raise self._map_integrity_error(error) from None
        return model

    async def select(self, identifier: UUID) -> M:
        """Return the model with an identifier.

        Args:
            identifier: The identifier of the row.

        Returns:
            The model.

        Raises:
            NotFoundError: If the row does not exist.
        """
        logger.debug("Selecting %s: id=%s", self._model_type.__name__, identifier)
        return await self._load(identifier)

    async def select_many(
        self,
        criteria: Sequence[ColumnElement[bool]],
        page: int,
        page_size: int,
        order_by: Sequence[ColumnElement[Any]] = (),
    ) -> Page[M]:
        """Return one page of the models that meet every criterion.

        Args:
            criteria: SQLAlchemy boolean expressions, combined with AND; without
                criteria every model matches.
            page: The page number, a positive integer starting at 1.
            page_size: The page size: 10, 25, 50 or 100.
            order_by: SQLAlchemy ordering expressions. The identifier, ascending,
                is always added as the last key, so the pages are stable when the
                given order has ties.

        Returns:
            The page, with the models in the requested order (by identifier
            without ``order_by``) and the total of models that meet the criteria;
            it has no items when none matches or the page is beyond the last one.

        Raises:
            ArgumentError: If the page number is not between 1 and ``MAX_PAGE``, or
                the page size is not valid.
        """
        if isinstance(page, bool) or not isinstance(page, int) or page < 1:
            raise ArgumentError("The page number must be a positive integer")
        if page > self.MAX_PAGE:
            raise ArgumentError(f"The page number must not exceed {self.MAX_PAGE}")
        if (
            isinstance(page_size, bool)
            or not isinstance(page_size, int)
            or page_size not in self.PAGE_SIZES
        ):
            raise ArgumentError(
                "The page size must be one of " + ", ".join(map(str, self.PAGE_SIZES))
            )
        logger.debug(
            "Selecting %s: page=%s, pageSize=%s",
            self._model_type.__name__,
            page,
            page_size,
        )
        total = await self._session.scalar(
            select(func.count()).select_from(self._model_type).where(*criteria)
        )
        statement = (
            select(self._model_type)
            .where(*criteria)
            .order_by(*order_by, self._model_type.id)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        items = list(await self._session.scalars(statement))
        return Page(items, page, page_size, total or 0)

    async def update(self, model: M) -> M:
        """Update the row of a model, copying only its values that are not null.

        The identifier and the creation date do not change, and the update date is
        set to the current UTC time. A value cannot be set to null with this
        operation.

        When the model is a ``VersionedModel`` and its ``version`` is not null, the
        update is applied only if it equals the stored version (optimistic
        concurrency); the stored version is incremented by the update.

        Args:
            model: The model, with the identifier of the row and the new values.

        Returns:
            The updated model.

        Raises:
            NotFoundError: If the row does not exist.
            ConflictError: If a unique value is repeated, or the version of a
                versioned model is not the stored one (the row was changed by
                someone else).
            ArgumentError: If a value violates another database constraint (foreign
                key, not null or check). The session remains usable.
        """
        logger.debug("Updating %s: id=%s", self._model_type.__name__, model.id)
        row = await self._load(model.id)
        if row is not model and self._is_stale(model, row):
            raise self._stale()
        try:
            async with self._session.begin_nested():
                if row is not model:
                    self._copy_values(model, row)
                row.updated_at = self._clock()
                await self._session.flush()
        except IntegrityError as error:
            raise self._map_integrity_error(error) from None
        except StaleDataError:
            raise self._stale() from None
        return row

    def _conflict(self) -> ConflictError:
        return ConflictError(
            f"The {self._model_type.__name__} already exists or repeats a unique value"
        )

    def _copy_values(self, source: M, target: M) -> None:
        for name in inspect(self._model_type).column_attrs.keys():  # noqa: SIM118
            if name in ("id", "created_at", "updated_at"):
                continue
            if name == "version" and issubclass(self._model_type, VersionedModel):
                continue
            value = getattr(source, name)
            if value is not None:
                setattr(target, name, value)

    def _map_integrity_error(
        self, error: IntegrityError
    ) -> ArgumentError | ConflictError:
        name = self._model_type.__name__
        if self._is_unique_violation(error):
            logger.warning("Unique violation on %s", name)
            return self._conflict()
        logger.warning("Integrity violation on %s", name)
        return ArgumentError(f"The {name} has a value that violates a constraint")

    async def _load(self, identifier: UUID | None) -> M:
        row = (
            None
            if identifier is None
            else await self._session.get(self._model_type, identifier)
        )
        if row is None:
            raise NotFoundError(f"The {self._model_type.__name__} was not found")
        return row

    def _stale(self) -> ConflictError:
        name = self._model_type.__name__
        logger.warning("Stale version on %s", name)
        return ConflictError(f"The {name} was changed by someone else")

    @staticmethod
    def _is_stale(source: BaseModel, row: BaseModel) -> bool:
        if not isinstance(source, VersionedModel) or not isinstance(
            row, VersionedModel
        ):
            return False
        return source.version is not None and source.version != row.version

    @staticmethod
    def _is_unique_violation(error: IntegrityError) -> bool:
        original = error.orig
        return getattr(original, "sqlstate", None) == "23505" or (
            getattr(original, "sqlite_errorcode", None) in (1555, 2067)
        )

    @staticmethod
    def _utc_now() -> datetime:
        return datetime.now(UTC)
