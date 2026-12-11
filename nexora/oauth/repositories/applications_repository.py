from sqlalchemy import select

from nexora.oauth.models.application_model import ApplicationModel
from nexora.persistence import BaseRepository


class ApplicationsRepository(BaseRepository[ApplicationModel]):
    """Repository of the applications that can authenticate."""

    async def find_by_client_id(self, client_id: str) -> ApplicationModel | None:
        """Return the application with a client identifier.

        Args:
            client_id: The client identifier defined in the identity provider.

        Returns:
            The application, or ``None`` when no application has that identifier.
        """
        statement = select(ApplicationModel).where(
            ApplicationModel.client_id == client_id
        )
        return await self._session.scalar(statement)
