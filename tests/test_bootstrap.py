from __future__ import annotations

import contextlib
import importlib.util
import io
import os
import subprocess
import sys
import unittest
import uuid
from pathlib import Path
from unittest.mock import Mock, patch

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BOOTSTRAP = PROJECT_ROOT / "bootstrap" / "create_agents.py"
AGENT_CONFIG = PROJECT_ROOT / "agents" / "company-a.yaml"
MODEL = "openai/gpt-5.2-codex"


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

    def _load_bootstrap(self):
        spec = importlib.util.spec_from_file_location(
            "eaw_bootstrap_create_agents_test",
            BOOTSTRAP,
        )
        if spec is None or spec.loader is None:
            raise RuntimeError("Could not load Bootstrap module for unit tests")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        module.BASE_URL = "http://paperclip.test"
        module.TOKEN = "test-token-not-a-real-credential"
        module.COMPANY_ID = "test-company-id"
        return module

    @staticmethod
    def _response(payload: dict):
        response = Mock()
        response.json.return_value = payload
        response.raise_for_status.return_value = None
        return response

    @staticmethod
    def _demo_assistant() -> dict:
        return {
            "id": str(uuid.uuid4()),
            "name": "Demo Assistant",
            "role": "general",
            "adapterType": "process",
            "status": "paused",
            "metadata": {},
        }

    @staticmethod
    def _new_agent(payload: dict) -> dict:
        return {
            "id": str(uuid.uuid4()),
            "name": payload["name"],
            "title": payload["title"],
            "role": payload["role"],
            "reportsTo": payload["reportsTo"],
            "adapterType": payload["adapterType"],
            "adapterConfig": payload["adapterConfig"],
            "runtimeConfig": payload["runtimeConfig"],
            "status": "idle",
            "metadata": payload["metadata"],
        }

    def test_dry_run_needs_no_paperclip_credentials_or_model_override(self) -> None:
        env = self._clean_env()
        env["PAPERCLIP_BASE_URL"] = "http://127.0.0.1:9"
        result = subprocess.run(
            [sys.executable, str(BOOTSTRAP), "--config", str(AGENT_CONFIG)],
            cwd=PROJECT_ROOT,
            env=env,
            check=False,
            capture_output=True,
            text=True,
            timeout=15,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.count("\nAGENT: "), 10)
        self.assertEqual(result.stdout.count(f'"model": "{MODEL}"'), 10)
        self.assertIn("Bootstrap completed.", result.stdout)
        self.assertNotIn("CREATED:", result.stdout)
        self.assertNotIn("PAUSED:", result.stdout)

    def test_apply_requires_company_id_before_any_network_request(self) -> None:
        env = self._clean_env()
        env["PAPERCLIP_BASE_URL"] = "http://127.0.0.1:9"
        result = subprocess.run(
            [
                sys.executable,
                str(BOOTSTRAP),
                "--config",
                str(AGENT_CONFIG),
                "--apply",
            ],
            cwd=PROJECT_ROOT,
            env=env,
            check=False,
            capture_output=True,
            text=True,
            timeout=15,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(
            "PAPERCLIP_COMPANY_ID is required when --apply is used",
            result.stderr,
        )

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

    def test_apply_creates_missing_templates_pauses_them_and_rerun_is_idempotent(self) -> None:
        module = self._load_bootstrap()
        roster = [self._demo_assistant()]

        def get_roster(*_args, **_kwargs):
            return self._response({"agents": roster})

        def post(url: str, **kwargs):
            if url.endswith("/pause"):
                agent_id = url.rstrip("/").split("/")[-2]
                agent = next(item for item in roster if item["id"] == agent_id)
                agent["status"] = "paused"
                self.assertEqual(kwargs["params"], {"companyId": "test-company-id"})
                return self._response(dict(agent))

            if url.endswith("/agents"):
                agent = self._new_agent(kwargs["json"])
                roster.append(agent)
                return self._response(dict(agent))

            raise AssertionError(f"Unexpected Paperclip POST path: {url}")

        output = io.StringIO()
        with (
            patch.object(module.requests, "get", side_effect=get_roster) as get_mock,
            patch.object(module.requests, "post", side_effect=post) as post_mock,
            contextlib.redirect_stdout(output),
        ):
            module.main(str(AGENT_CONFIG), apply=True)

        create_calls = [call for call in post_mock.call_args_list if call.args[0].endswith("/agents")]
        pause_calls = [call for call in post_mock.call_args_list if call.args[0].endswith("/pause")]
        self.assertEqual(get_mock.call_count, 1)
        self.assertEqual(len(create_calls), 10)
        self.assertEqual(len(pause_calls), 10)
        self.assertEqual(output.getvalue().count("CREATED:"), 10)
        self.assertEqual(output.getvalue().count("PAUSED:"), 10)

        create_payloads = [call.kwargs["json"] for call in create_calls]
        payload_by_template = {payload["metadata"]["templateId"]: payload for payload in create_payloads}
        self.assertEqual(len(payload_by_template), 10)
        self.assertTrue(all(payload["adapterConfig"]["model"] == MODEL for payload in create_payloads))
        self.assertTrue(all(payload["runtimeConfig"]["heartbeat"]["enabled"] is False for payload in create_payloads))
        self.assertTrue(all("aiConnection" not in payload["runtimeConfig"] for payload in create_payloads))
        self.assertEqual(payload_by_template["hr-analyst"]["title"], "HR Analyst")

        ceo_id = next(
            agent["id"] for agent in roster
            if agent["metadata"].get("templateId") == "company-ceo"
        )
        for template_id, payload in payload_by_template.items():
            if template_id == "company-ceo":
                self.assertIsNone(payload["reportsTo"])
            else:
                self.assertEqual(payload["reportsTo"], ceo_id)

        eaw_templates = [agent for agent in roster if agent.get("metadata", {}).get("templateId")]
        self.assertEqual(len(eaw_templates), 10)
        self.assertTrue(all(agent["status"] == "paused" for agent in eaw_templates))
        self.assertEqual(sum(agent["name"] == "Demo Assistant" for agent in roster), 1)

        with (
            patch.object(module.requests, "get", side_effect=get_roster),
            patch.object(module.requests, "post") as second_post,
            contextlib.redirect_stdout(io.StringIO()),
        ):
            module.main(str(AGENT_CONFIG), apply=True)
        second_post.assert_not_called()

    def test_rerun_pauses_existing_unpaused_template_without_creating_duplicate(self) -> None:
        module = self._load_bootstrap()
        ceo = {
            "id": str(uuid.uuid4()),
            "name": "General Manager Assistant",
            "role": "ceo",
            "adapterType": "opencode_local",
            "status": "idle",
            "metadata": {"templateId": "company-ceo"},
        }
        roster = [self._demo_assistant(), ceo]

        def get_roster(*_args, **_kwargs):
            return self._response({"agents": roster})

        def post(url: str, **kwargs):
            if url.endswith("/pause"):
                agent_id = url.rstrip("/").split("/")[-2]
                agent = next(item for item in roster if item["id"] == agent_id)
                agent["status"] = "paused"
                return self._response(dict(agent))
            if url.endswith("/agents"):
                agent = self._new_agent(kwargs["json"])
                roster.append(agent)
                return self._response(dict(agent))
            raise AssertionError(f"Unexpected Paperclip POST path: {url}")

        with (
            patch.object(module.requests, "get", side_effect=get_roster),
            patch.object(module.requests, "post", side_effect=post) as post_mock,
            contextlib.redirect_stdout(io.StringIO()),
        ):
            module.main(str(AGENT_CONFIG), apply=True)

        create_calls = [call for call in post_mock.call_args_list if call.args[0].endswith("/agents")]
        pause_calls = [call for call in post_mock.call_args_list if call.args[0].endswith("/pause")]
        self.assertEqual(len(create_calls), 9)
        self.assertEqual(len(pause_calls), 10)
        self.assertEqual(
            sum(agent.get("metadata", {}).get("templateId") == "company-ceo" for agent in roster),
            1,
        )
        self.assertTrue(
            all(
                agent["status"] == "paused"
                for agent in roster
                if agent.get("metadata", {}).get("templateId")
            )
        )
        self.assertTrue(any(agent["name"] == "Demo Assistant" for agent in roster))

    def test_apply_stops_if_paperclip_does_not_confirm_pause(self) -> None:
        module = self._load_bootstrap()
        roster = [self._demo_assistant()]

        def get_roster(*_args, **_kwargs):
            return self._response({"agents": roster})

        def post(url: str, **kwargs):
            if url.endswith("/agents"):
                agent = self._new_agent(kwargs["json"])
                roster.append(agent)
                return self._response(dict(agent))
            if url.endswith("/pause"):
                agent_id = url.rstrip("/").split("/")[-2]
                agent = next(item for item in roster if item["id"] == agent_id)
                return self._response(dict(agent))
            raise AssertionError(f"Unexpected Paperclip POST path: {url}")

        with (
            patch.object(module.requests, "get", side_effect=get_roster),
            patch.object(module.requests, "post", side_effect=post) as post_mock,
            contextlib.redirect_stdout(io.StringIO()),
        ):
            with self.assertRaisesRegex(RuntimeError, "company-ceo is paused"):
                module.main(str(AGENT_CONFIG), apply=True)

        create_calls = [call for call in post_mock.call_args_list if call.args[0].endswith("/agents")]
        pause_calls = [call for call in post_mock.call_args_list if call.args[0].endswith("/pause")]
        self.assertEqual(len(create_calls), 1)
        self.assertEqual(len(pause_calls), 1)
        self.assertEqual(len(roster), 2)


if __name__ == "__main__":
    unittest.main()
