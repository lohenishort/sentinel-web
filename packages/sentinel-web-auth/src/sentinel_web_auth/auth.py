"""Authentication, API-key, and tenant authorization primitives."""

from __future__ import annotations

import hashlib
import hmac
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any, Protocol
from uuid import UUID

from sentinel_web_config import ApiSettings
from sentinel_web_models import ApiKeyRecord, Role


class AuthenticationError(ValueError):
    """Raised when credentials cannot be authenticated."""


class AuthorizationError(PermissionError):
    """Raised when a principal lacks a required permission."""


class Permission(StrEnum):
    """Stable authorization capabilities used by API and worker services."""

    SITES_READ = "sites:read"
    SITES_WRITE = "sites:write"
    JOBS_READ = "jobs:read"
    JOBS_CREATE = "jobs:create"
    JOBS_CANCEL = "jobs:cancel"
    FINDINGS_READ = "findings:read"
    REPORTS_READ = "reports:read"
    MEMBERS_MANAGE = "members:manage"
    API_KEYS_MANAGE = "api_keys:manage"
    AUDIT_READ = "audit:read"


_ROLE_PERMISSIONS: dict[Role, frozenset[Permission]] = {
    Role.ADMIN: frozenset(Permission),
    Role.OPERATOR: frozenset(
        {
            Permission.SITES_READ,
            Permission.SITES_WRITE,
            Permission.JOBS_READ,
            Permission.JOBS_CREATE,
            Permission.JOBS_CANCEL,
            Permission.FINDINGS_READ,
            Permission.REPORTS_READ,
            Permission.AUDIT_READ,
        }
    ),
    Role.ANALYST: frozenset(
        {
            Permission.SITES_READ,
            Permission.JOBS_READ,
            Permission.FINDINGS_READ,
            Permission.REPORTS_READ,
        }
    ),
    Role.VIEWER: frozenset(
        {
            Permission.SITES_READ,
            Permission.JOBS_READ,
            Permission.FINDINGS_READ,
            Permission.REPORTS_READ,
        }
    ),
}


@dataclass(frozen=True, slots=True)
class AuthenticatedPrincipal:
    """Verified caller identity and its authoritative tenant role."""

    subject: str
    tenant_id: UUID
    role: Role
    user_id: UUID | None = None
    api_key_id: UUID | None = None

    def require(self, permission: Permission) -> None:
        """Raise unless this principal has the requested capability."""
        if permission not in _ROLE_PERMISSIONS[self.role]:
            raise AuthorizationError(
                f"Role {self.role.value!r} lacks permission {permission.value!r}"
            )


@dataclass(frozen=True, slots=True)
class IssuedApiKey:
    """One-time plaintext API key and the recoverable-safe stored record."""

    secret: str
    record: ApiKeyRecord


class JwtDecoder(Protocol):
    """Provider-neutral JWT decoder contract."""

    def decode(self, token: str) -> dict[str, Any]:
        """Verify a token and return its claims."""
        ...


class OidcJwtDecoder:
    """Verify OIDC JWTs against a configured remote JWKS endpoint."""

    def __init__(self, settings: ApiSettings) -> None:
        """Initialize strict issuer, audience, and JWKS verification."""
        if not settings.jwt_issuer or not settings.jwt_jwks_url:
            raise ValueError("OIDC JWT verification requires issuer and JWKS URL")
        self.settings = settings

    def decode(self, token: str) -> dict[str, Any]:
        """Verify JWT signature and registered claims."""
        import jwt

        key = jwt.PyJWKClient(self.settings.jwt_jwks_url).get_signing_key_from_jwt(token)
        return dict(
            jwt.decode(
                token,
                key.key,
                algorithms=["RS256", "ES256"],
                audience=self.settings.jwt_audience,
                issuer=self.settings.jwt_issuer,
                options={"require": ["exp", "iat", "sub"]},
            )
        )


def principal_from_claims(claims: dict[str, Any]) -> AuthenticatedPrincipal:
    """Build a tenant principal only from verified token claims."""
    try:
        subject = str(claims["sub"])
        tenant_id = UUID(str(claims["tenant_id"]))
        role = Role(str(claims["role"]))
        user_id = UUID(str(claims["user_id"])) if claims.get("user_id") else None
    except (KeyError, TypeError, ValueError) as exc:
        raise AuthenticationError("Token lacks valid Sentinel tenant claims") from exc
    if not subject:
        raise AuthenticationError("Token subject must not be empty")
    return AuthenticatedPrincipal(subject, tenant_id, role, user_id=user_id)


def issue_api_key(
    tenant_id: UUID,
    name: str,
    role: Role,
    *,
    pepper: bytes,
    expires_at: datetime | None = None,
) -> IssuedApiKey:
    """Create a random API key and a non-recoverable stored representation."""
    if not name.strip():
        raise ValueError("API key name must not be empty")
    secret = f"swk_{secrets.token_urlsafe(32)}"
    prefix = secret[:12]
    record = ApiKeyRecord(
        tenant_id=tenant_id,
        name=name.strip(),
        key_hash=_api_key_digest(secret, pepper),
        prefix=prefix,
        role=role,
        expires_at=expires_at,
    )
    return IssuedApiKey(secret=secret, record=record)


def authenticate_api_key(
    secret: str,
    record: ApiKeyRecord,
    *,
    pepper: bytes,
    now: datetime | None = None,
) -> AuthenticatedPrincipal:
    """Authenticate an API key using constant-time digest comparison."""
    timestamp = datetime.now(UTC) if now is None else now
    if record.revoked_at is not None:
        raise AuthenticationError("API key is revoked")
    if record.expires_at is not None and record.expires_at <= timestamp:
        raise AuthenticationError("API key is expired")
    if not secret.startswith(record.prefix):
        raise AuthenticationError("API key prefix does not match")
    supplied = _api_key_digest(secret, pepper)
    if not hmac.compare_digest(supplied, record.key_hash):
        raise AuthenticationError("API key is invalid")
    return AuthenticatedPrincipal(
        subject=f"api-key:{record.id}",
        tenant_id=record.tenant_id,
        role=record.role,
        api_key_id=record.id,
    )


def _api_key_digest(secret: str, pepper: bytes) -> bytes:
    """Derive a keyed, non-recoverable API-key digest."""
    if not pepper:
        raise ValueError("API key pepper must not be empty")
    return hmac.new(pepper, secret.encode(), hashlib.sha256).digest()
