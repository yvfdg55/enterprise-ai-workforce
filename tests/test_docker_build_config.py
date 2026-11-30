from __future__ import annotations

import unittest
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]


class DockerBuildConfigurationTests(unittest.TestCase):
    def test_langgraph_uses_the_pinned_python_base_image(self) -> None:
        compose = yaml.safe_load(
            (ROOT / "deployment" / "docker-compose.yml").read_text(encoding="utf-8")
        )
        build = compose["services"]["langgraph"]["build"]
        self.assertIn("PYTHON_BASE_IMAGE", build["args"])
        self.assertIn(":?", build["args"]["PYTHON_BASE_IMAGE"])

        dockerfile = (ROOT / "runtime" / "langgraph" / "Dockerfile").read_text(
            encoding="utf-8"
        )
        self.assertIn("ARG PYTHON_BASE_IMAGE", dockerfile)
        self.assertIn("FROM ${PYTHON_BASE_IMAGE}", dockerfile)
        self.assertNotIn("FROM python:3.12-slim", dockerfile)


if __name__ == "__main__":
    unittest.main()
