"""Authentication and tenant authorization for Sentinel Web."""

from .auth import (
    AuthenticatedPrincipal,
    AuthenticationError,
    AuthorizationError,
    IssuedApiKey,
    JwtDecoder,
    OidcJwtDecoder,
    Permission,
    authenticate_api_key,
    issue_api_key,
    principal_from_claims,
)

__all__ = [
    "AuthenticatedPrincipal",
    "AuthenticationError",
    "AuthorizationError",
    "IssuedApiKey",
    "JwtDecoder",
    "OidcJwtDecoder",
    "Permission",
    "authenticate_api_key",
    "issue_api_key",
    "principal_from_claims",
]
