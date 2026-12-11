"""Clients of the identity providers."""

from nexora.oauth.clients.base_identity_provider_client import (
    BaseIdentityProviderClient,
)
from nexora.oauth.clients.entra_id_client import EntraIdClient

__all__ = [
    "BaseIdentityProviderClient",
    "EntraIdClient",
]
