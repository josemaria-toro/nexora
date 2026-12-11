"""Errors component: the root of the framework errors and the common errors."""

from nexora.errors.argument_error import ArgumentError
from nexora.errors.authentication_error import AuthenticationError
from nexora.errors.base_error import BaseError
from nexora.errors.configuration_error import ConfigurationError
from nexora.errors.conflict_error import ConflictError
from nexora.errors.cryptography_error import CryptographyError
from nexora.errors.identity_provider_error import IdentityProviderError
from nexora.errors.not_found_error import NotFoundError
from nexora.errors.rate_limit_error import RateLimitError
from nexora.errors.trace_context_error import TraceContextError
from nexora.errors.type_cast_error import TypeCastError

__all__ = [
    "ArgumentError",
    "AuthenticationError",
    "BaseError",
    "ConfigurationError",
    "ConflictError",
    "CryptographyError",
    "IdentityProviderError",
    "NotFoundError",
    "RateLimitError",
    "TraceContextError",
    "TypeCastError",
]
