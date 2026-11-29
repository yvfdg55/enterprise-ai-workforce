from __future__ import annotations

import os
import unittest
from unittest.mock import patch

from fastapi import HTTPException

from runtime.security import Principal, authenticate, authorize_company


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

    def test_group_admin_can_select_granted_runtime_scope(self) -> None:
        principal = Principal("admin-1", frozenset({"group-admin"}), frozenset(), {})
        self.assertEqual(authorize_company(principal, "company-b"), "company-b")

    def test_missing_bearer_is_rejected(self) -> None:
        with patch.dict(os.environ, {"EAW_REQUIRE_AUTH": "true"}, clear=False):
            with self.assertRaisesRegex(HTTPException, "Bearer authentication is required"):
                authenticate(None)


if __name__ == "__main__":
    unittest.main()
