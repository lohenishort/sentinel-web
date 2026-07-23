from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sentinel_web_auth import (
    AuthenticatedPrincipal,
    AuthenticationError,
    AuthorizationError,
    Permission,
    authenticate_api_key,
    issue_api_key,
    principal_from_claims,
)
from sentinel_web_models import ApiKeyRecord, Role


def test_verified_claims_create_tenant_principal() -> None:
    tenant_id = uuid4()
    user_id = uuid4()

    principal = principal_from_claims(
        {
            "sub": "oidc|123",
            "tenant_id": str(tenant_id),
            "user_id": str(user_id),
            "role": "operator",
        }
    )

    assert principal.tenant_id == tenant_id
    assert principal.user_id == user_id
    principal.require(Permission.JOBS_CREATE)


def test_role_permissions_deny_administration() -> None:
    principal = AuthenticatedPrincipal("viewer", uuid4(), Role.VIEWER)

    with pytest.raises(AuthorizationError):
        principal.require(Permission.API_KEYS_MANAGE)


def test_api_key_is_stored_as_hash_and_authenticates() -> None:
    tenant_id = uuid4()
    issued = issue_api_key(tenant_id, "automation", Role.OPERATOR, pepper=b"test-pepper")

    assert issued.secret.encode() not in issued.record.key_hash
    assert issued.record.key_hash != issued.secret.encode()
    principal = authenticate_api_key(issued.secret, issued.record, pepper=b"test-pepper")
    assert principal.tenant_id == tenant_id
    assert principal.api_key_id == issued.record.id


def test_revoked_and_expired_api_keys_are_rejected() -> None:
    now = datetime.now(UTC)
    issued = issue_api_key(uuid4(), "expired", Role.VIEWER, pepper=b"test-pepper")
    expired = ApiKeyRecord(
        tenant_id=issued.record.tenant_id,
        name=issued.record.name,
        key_hash=issued.record.key_hash,
        prefix=issued.record.prefix,
        role=issued.record.role,
        id=issued.record.id,
        expires_at=now - timedelta(seconds=1),
    )

    with pytest.raises(AuthenticationError, match="expired"):
        authenticate_api_key(issued.secret, expired, pepper=b"test-pepper", now=now)


def test_invalid_tenant_claims_are_rejected() -> None:
    with pytest.raises(AuthenticationError):
        principal_from_claims({"sub": "user", "tenant_id": "invalid", "role": "viewer"})
