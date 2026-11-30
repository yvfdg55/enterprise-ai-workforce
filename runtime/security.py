"""Shared production authentication and tenant authorization primitives.

The issuer, audience, JWKS endpoint, and claim names are deployment configuration.
No request field is treated as an identity or tenant grant.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

import jwt
from fastapi import Header, HTTPException
from jwt import PyJWKClient
from jwt.exceptions import PyJWKClientConnectionError


# Permit only asymmetric algorithms whose signing keys can be obtained from JWKS.
# Narrow this list to the algorithms actually configured at the identity provider.
SUPPORTED_OIDC_ALGORITHMS = frozenset(
    {"RS256", "RS384", "RS512", "ES256", "ES384", "ES512", "PS256", "PS384", "PS512"}
)


@dataclass(frozen=True)
class Principal:
    subject: str
    roles: frozenset[str]
    company_ids: frozenset[str]
    claims: dict[str, Any]

    @property
    def is_group_admin(self) -> bool:
        return bool(self.roles.intersection({"eaw-admin", "group-admin", "platform-admin"}))


def _required_env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(f"{name} must be configured when authentication is required")
    return value


def _claim_values(claims: dict[str, Any], name: str) -> set[str]:
    value = claims.get(name, [])
    if isinstance(value, str):
        values = [value]
    elif isinstance(value, list):
        values = value
    elif value is None:
        values = []
    else:
        raise ValueError(f"OIDC claim {name} must be a string or a list of strings")

    if any(not isinstance(item, str) or not item.strip() for item in values):
        raise ValueError(f"OIDC claim {name} contains an invalid value")
    return {item.strip() for item in values}


def _configured_algorithms() -> list[str]:
    configured = os.environ.get("EAW_OIDC_ALLOWED_ALGORITHMS", "RS256")
    algorithms = [item.strip() for item in configured.split(",") if item.strip()]
    if not algorithms or any(item not in SUPPORTED_OIDC_ALGORITHMS for item in algorithms):
        raise HTTPException(status_code=503, detail="OIDC signing algorithms are not configured safely")
    return sorted(set(algorithms))


@lru_cache(maxsize=1)
def _jwks_client(url: str) -> PyJWKClient:
    return PyJWKClient(url, cache_jwk_set=True, lifespan=300, timeout=5)


def _auth_required() -> bool:
    return os.environ.get("EAW_REQUIRE_AUTH", "true").strip().lower() in {"1", "true", "yes", "on"}


def authenticate(authorization: str | None) -> Principal:
    """Validate a bearer token against configured OIDC metadata."""
    if not _auth_required():
        raise HTTPException(status_code=503, detail="Authentication is not configured")
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Bearer authentication is required", headers={"WWW-Authenticate": "Bearer"})
    token = authorization[7:].strip()
    if not token:
        raise HTTPException(status_code=401, detail="Bearer token is empty", headers={"WWW-Authenticate": "Bearer"})
    try:
        issuer = _required_env("EAW_OIDC_ISSUER_URL")
        audience = _required_env("EAW_OIDC_AUDIENCE")
        jwks_url = _required_env("EAW_OIDC_JWKS_URL")
        algorithms = _configured_algorithms()
        roles_claim = os.environ.get("EAW_OIDC_ROLES_CLAIM", "roles").strip()
        company_claim = os.environ.get("EAW_OIDC_COMPANY_CLAIM", "company_ids").strip()
        if not roles_claim or not company_claim:
            raise HTTPException(status_code=503, detail="OIDC authorization claims are not configured")
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail="OIDC authentication is not configured") from exc
    try:
        signing_key = _jwks_client(jwks_url).get_signing_key_from_jwt(token).key
        claims = jwt.decode(
            token,
            signing_key,
            algorithms=algorithms,
            audience=audience,
            issuer=issuer,
            options={"require": ["exp", "iat", "iss", "sub"]},
        )
    except PyJWKClientConnectionError as exc:
        raise HTTPException(status_code=503, detail="OIDC signing keys are temporarily unavailable") from exc
    except Exception as exc:  # never expose token-validation details
        raise HTTPException(status_code=401, detail="Invalid bearer token", headers={"WWW-Authenticate": "Bearer"}) from exc
    if not isinstance(claims, dict) or not isinstance(claims.get("sub"), str) or not claims["sub"].strip():
        raise HTTPException(status_code=401, detail="Token subject is missing")
    try:
        roles = _claim_values(claims, roles_claim)
        company_ids = _claim_values(claims, company_claim)
    except ValueError as exc:
        raise HTTPException(status_code=401, detail="Invalid authorization claims") from exc
    return Principal(str(claims["sub"]), frozenset(roles), frozenset(company_ids), claims)


def require_principal(authorization: str | None = Header(default=None)) -> Principal:
    return authenticate(authorization)


def authorize_company(principal: Principal, requested_company_id: str | None) -> str:
    """Resolve a tenant only from the authenticated principal's grants."""
    # Only an explicit platform-wide role can select an otherwise ungranted tenant.
    if "platform-admin" in principal.roles and requested_company_id:
        return requested_company_id
    if requested_company_id:
        if requested_company_id not in principal.company_ids:
            raise HTTPException(status_code=403, detail="Company scope is not authorized")
        return requested_company_id
    if len(principal.company_ids) == 1:
        return next(iter(principal.company_ids))
    if not principal.company_ids:
        raise HTTPException(status_code=403, detail="Authenticated principal has no company scope")
    raise HTTPException(status_code=400, detail="company_id is required for multi-company principals")
