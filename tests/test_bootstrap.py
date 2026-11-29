from __future__ import annotations

import os
import subprocess
import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BOOTSTRAP = PROJECT_ROOT / "bootstrap" / "create_agents.py"


class BootstrapSafetyTests(unittest.TestCase):
    def _clean_env(self) -> dict[str, str]:
        env = os.environ.copy()
        for key in (
            "PAPERCLIP_BASE_URL",
            "PAPERCLIP_TOKEN",
            "PAPERCLIP_COMPANY_ID",
            "PAPERCLIP_OPENCODE_MODEL",
        ):
            env.pop(key, None)
        return env

    def test_dry_run_needs_no_paperclip_credentials_and_creates_nothing(self) -> None:
        env = self._clean_env()
        env["PAPERCLIP_BASE_URL"] = "http://127.0.0.1:9"
        env["PAPERCLIP_OPENCODE_MODEL"] = "ollama/qwen3:8b"
        result = subprocess.run(
            [sys.executable, str(BOOTSTRAP), "--config", "agents/company-a.yaml"],
            cwd=PROJECT_ROOT,
            env=env,
            check=False,
            capture_output=True,
            text=True,
            timeout=15,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.count("\nAGENT: "), 10)
        self.assertIn("Bootstrap completed.", result.stdout)
        self.assertNotIn("CREATED:", result.stdout)

    def test_apply_requires_company_id_before_any_network_request(self) -> None:
        env = self._clean_env()
        env["PAPERCLIP_BASE_URL"] = "http://127.0.0.1:9"
        result = subprocess.run(
            [sys.executable, str(BOOTSTRAP), "--config", "agents/company-a.yaml", "--apply"],
            cwd=PROJECT_ROOT,
            env=env,
            check=False,
            capture_output=True,
            text=True,
            timeout=15,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("PAPERCLIP_COMPANY_ID is required when --apply is used", result.stderr)

    def test_root_environment_example_matches_safe_local_defaults(self) -> None:
        lines = (PROJECT_ROOT / ".env.example").read_text(encoding="utf-8").splitlines()
        values = {
            line.split("=", 1)[0]: line.split("=", 1)[1]
            for line in lines
            if line and not line.lstrip().startswith("#") and "=" in line
        }
        self.assertEqual(values["APP_DB_PASSWORD"], "CHANGE_TO_LONG_RANDOM_SECRET")
        self.assertEqual(values["EAW_DEMO_MODE"], "false")
        self.assertEqual(values["AGENT_AUTONOMY"], "advisory_only")
        for key in ("APP_DB", "APP_DB_USER", "OLLAMA_BASE_URL", "QDRANT_URL", "REDIS_URL"):
            self.assertTrue(values.get(key), key)


if __name__ == "__main__":
    unittest.main()
