from __future__ import annotations

import unittest
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]


class ComposeConfigurationTests(unittest.TestCase):
    def test_langgraph_receives_auth_and_retrieval_configuration(self) -> None:
        compose = yaml.safe_load(
            (ROOT / "deployment" / "docker-compose.yml").read_text(encoding="utf-8")
        )
        environment = compose["services"]["langgraph"]["environment"]
        for variable in (
            "EAW_REQUIRE_AUTH",
            "EAW_OIDC_ISSUER_URL",
            "EAW_OIDC_AUDIENCE",
            "EAW_OIDC_JWKS_URL",
            "EAW_OIDC_COMPANY_CLAIM",
            "EAW_OIDC_ROLES_CLAIM",
            "QDRANT_URL",
        ):
            self.assertIn(variable, environment)

        self.assertIn(":?", environment["EAW_OIDC_ISSUER_URL"])
        self.assertIn(":?", environment["EAW_OIDC_AUDIENCE"])
        self.assertIn(":?", environment["EAW_OIDC_JWKS_URL"])
        self.assertIn(":?", environment["QDRANT_URL"])


if __name__ == "__main__":
    unittest.main()
