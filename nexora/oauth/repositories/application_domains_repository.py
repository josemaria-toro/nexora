import logging
from uuid import UUID

from sqlalchemy import func, select

from nexora.oauth.models.application_domain_model import ApplicationDomainModel
from nexora.persistence import BaseRepository

logger = logging.getLogger(__name__)


class ApplicationDomainsRepository(BaseRepository[ApplicationDomainModel]):
    """Repository of the frontend origins that each application may return to."""

    async def exists(self, application_id: UUID, origin: str) -> bool:
        """Tell whether an origin is registered for an application.

        Args:
            application_id: The identifier of the application.
            origin: The exact origin: scheme, host and port.

        Returns:
            ``True`` only when that exact origin is registered for that application.
        """
        statement = (
            select(func.count())
            .select_from(ApplicationDomainModel)
            .where(
                ApplicationDomainModel.application_id == application_id,
                ApplicationDomainModel.origin == origin,
            )
        )
        registered = bool(await self._session.scalar(statement))
        logger.debug(
            "Origin checked: application_id=%s registered=%s",
            application_id,
            registered,
        )
        return registered
