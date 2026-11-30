from __future__ import annotations

import os
import unittest
from unittest.mock import Mock, patch

from fastapi import HTTPException

from runtime.security import Principal, _claim_values, authenticate, authorize_company


class AuthorizationTests(unittest.TestCase):
    def test_single_company_principal_is_scoped(self) -> None:
        principal = Principal("user-1", frozenset({"analyst"}), frozenset({"company-a"}), {})
        self.assertEqual(authorize_company(principal, None), "company-a")
        self.assertEqual(authorize_company(principal, "company-a"), "company-a")

    def test_cross_company_request_is_denied(self) -> None:
        principal = Principal("user-1", frozenset({"analyst"}), frozenset({"company-a"}), {})
        with self.assertRaisesRegex(HTTPException, "Company scope is not authorized"):
            authorize_company(principal, "company-b")

    def test_multi_company_principal_must_select_scope(self) -> None:
        principal = Principal(
            "user-1", frozenset({"analyst"}), frozenset({"company-a", "company-b"}), {}
        )
        with self.assertRaisesRegex(HTTPException, "company_id is required"):
            authorize_company(principal, None)

    def test_group_admin_still_requires_company_grant(self) -> None:
        principal = Principal("admin-1", frozenset({"group-admin"}), frozenset(), {})
        with self.assertRaisesRegex(HTTPException, "not authorized"):
            authorize_company(principal, "company-b")
        with self.assertRaisesRegex(HTTPException, "no company scope"):
            authorize_company(principal, None)

    def test_platform_admin_can_select_a_company_scope(self) -> None:
        principal = Principal("admin-1", frozenset({"platform-admin"}), frozenset(), {})
        self.assertEqual(authorize_company(principal, "company-b"), "company-b")

    def test_missing_bearer_is_rejected(self) -> None:
        with patch.dict(os.environ, {"EAW_REQUIRE_AUTH": "true"}, clear=False):
            with self.assertRaisesRegex(HTTPException, "Bearer authentication is required"):
                authenticate(None)

    def test_missing_oidc_configuration_fails_closed_with_service_unavailable(self) -> None:
        env = {
            "EAW_REQUIRE_AUTH": "true",
            "EAW_OIDC_ISSUER_URL": "",
            "EAW_OIDC_AUDIENCE": "",
            "EAW_OIDC_JWKS_URL": "",
        }
        with patch.dict(os.environ, env):
            with self.assertRaises(HTTPException) as error:
                authenticate("Bearer test-token")
        self.assertEqual(error.exception.status_code, 503)

    def test_oidc_decode_uses_configured_asymmetric_algorithms_and_validates_scope_claims(self) -> None:
        claims = {
            "sub": "user-1",
            "iss": "https://id.example/",
            "aud": "eaw-api",
            "iat": 100,
            "exp": 200,
            "roles": ["analyst"],
            "company_ids": ["company-a"],
        }
        env = {
            "EAW_REQUIRE_AUTH": "true",
            "EAW_OIDC_ISSUER_URL": "https://id.example/",
            "EAW_OIDC_AUDIENCE": "eaw-api",
            "EAW_OIDC_JWKS_URL": "https://id.example/jwks",
            "EAW_OIDC_ALLOWED_ALGORITHMS": "RS256",
            "EAW_OIDC_ROLES_CLAIM": "roles",
            "EAW_OIDC_COMPANY_CLAIM": "company_ids",
        }
        jwks = Mock()
        jwks.get_signing_key_from_jwt.return_value.key = "public-key"
        with patch.dict(os.environ, env), patch("runtime.security._jwks_client", return_value=jwks), patch(
            "runtime.security.jwt.decode", return_value=claims
        ) as decode:
            principal = authenticate("Bearer signed-token")

        self.assertEqual(principal.subject, "user-1")
        self.assertEqual(principal.company_ids, frozenset({"company-a"}))
        self.assertEqual(principal.roles, frozenset({"analyst"}))
        self.assertEqual(decode.call_args.kwargs["algorithms"], ["RS256"])

    def test_unsafe_hmac_oidc_algorithm_is_rejected(self) -> None:
        env = {
            "EAW_REQUIRE_AUTH": "true",
            "EAW_OIDC_ISSUER_URL": "https://id.example/",
            "EAW_OIDC_AUDIENCE": "eaw-api",
            "EAW_OIDC_JWKS_URL": "https://id.example/jwks",
            "EAW_OIDC_ALLOWED_ALGORITHMS": "HS256",
        }
        with patch.dict(os.environ, env):
            with self.assertRaises(HTTPException) as error:
                authenticate("Bearer signed-token")
        self.assertEqual(error.exception.status_code, 503)

    def test_jwks_network_failure_is_not_reported_as_bad_user_token(self) -> None:
        from jwt.exceptions import PyJWKClientConnectionError

        env = {
            "EAW_REQUIRE_AUTH": "true",
            "EAW_OIDC_ISSUER_URL": "https://id.example/",
            "EAW_OIDC_AUDIENCE": "eaw-api",
            "EAW_OIDC_JWKS_URL": "https://id.example/jwks",
        }
        jwks = Mock()
        jwks.get_signing_key_from_jwt.side_effect = PyJWKClientConnectionError("network down")
        with patch.dict(os.environ, env), patch("runtime.security._jwks_client", return_value=jwks):
            with self.assertRaises(HTTPException) as error:
                authenticate("Bearer signed-token")
        self.assertEqual(error.exception.status_code, 503)

    def test_malformed_authorization_claims_are_rejected(self) -> None:
        with self.assertRaises(ValueError):
            _claim_values({"roles": {"admin": True}}, "roles")
        with self.assertRaises(ValueError):
            _claim_values({"company_ids": ["company-a", 42]}, "company_ids")

    def test_non_string_subject_is_rejected(self) -> None:
        env = {
            "EAW_REQUIRE_AUTH": "true",
            "EAW_OIDC_ISSUER_URL": "https://id.example/",
            "EAW_OIDC_AUDIENCE": "eaw-api",
            "EAW_OIDC_JWKS_URL": "https://id.example/jwks",
        }
        jwks = Mock()
        jwks.get_signing_key_from_jwt.return_value.key = "public-key"
        with patch.dict(os.environ, env), patch("runtime.security._jwks_client", return_value=jwks), patch(
            "runtime.security.jwt.decode", return_value={"sub": 42}
        ):
            with self.assertRaises(HTTPException) as error:
                authenticate("Bearer signed-token")
        self.assertEqual(error.exception.status_code, 401)


if __name__ == "__main__":
    unittest.main()
