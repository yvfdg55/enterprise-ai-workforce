from __future__ import annotations

import stat
import unittest
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
K8S = ROOT / "deployment" / "k8s"


class KubernetesManifestTests(unittest.TestCase):
    def test_manifests_parse_and_do_not_contain_secret_objects_or_values(self) -> None:
        files = list(K8S.rglob("*.yaml"))
        self.assertTrue(files)
        for path in files:
            documents = list(yaml.safe_load_all(path.read_text(encoding="utf-8")))
            self.assertTrue(documents, path)
            for document in documents:
                if not document:
                    continue
                self.assertNotEqual(document.get("kind"), "Secret", path)
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("GENERATE_", text)
            self.assertNotIn("supersecret", text.lower())

    def test_workloads_have_probes_and_restricted_defaults(self) -> None:
        for filename in ("deployments.yaml", "statefulsets.yaml"):
            documents = list(yaml.safe_load_all((K8S / "base" / filename).read_text(encoding="utf-8")))
            for document in documents:
                pod = document["spec"]["template"]
                self.assertFalse(pod["spec"]["automountServiceAccountToken"])
                self.assertTrue(pod["spec"]["securityContext"]["runAsNonRoot"])
                for container in pod["spec"]["containers"]:
                    self.assertIn("readinessProbe", container)
                    self.assertIn("livenessProbe", container)

    def test_network_policy_starts_with_default_deny(self) -> None:
        documents = list(yaml.safe_load_all((K8S / "base" / "networkpolicies.yaml").read_text(encoding="utf-8")))
        names = {document["metadata"]["name"] for document in documents}
        self.assertIn("default-deny-ingress", names)
        self.assertIn("default-deny-egress", names)

    def test_preflight_is_executable(self) -> None:
        mode = (ROOT / "deployment" / "scripts" / "k8s-preflight.sh").stat().st_mode
        self.assertTrue(mode & stat.S_IXUSR)

    def test_staging_smoke_test_is_executable_and_fails_closed_for_demo(self) -> None:
        script = ROOT / "deployment" / "scripts" / "staging-smoke.sh"
        self.assertTrue(script.stat().st_mode & stat.S_IXUSR)
        text = script.read_text(encoding="utf-8")
        self.assertIn("EAW_DEMO_MODE", text)
        self.assertIn("EAW_DEMO_MODE:-false", text)
        self.assertIn("down --remove-orphans", text)

    def test_recovery_drill_requires_explicit_confirmation_and_restores_sentinel(self) -> None:
        script = ROOT / "deployment" / "scripts" / "staging-recovery-drill.sh"
        self.assertTrue(script.stat().st_mode & stat.S_IXUSR)
        text = script.read_text(encoding="utf-8")
        self.assertIn("STAGING_RECOVERY_DRILL", text)
        self.assertIn("EAW_DEMO_MODE", text)
        self.assertIn("sentinel_restored=true", text)

    def test_staging_validation_requires_auth_and_immutable_images(self) -> None:
        script = ROOT / "deployment" / "scripts" / "staging-validate.sh"
        self.assertTrue(script.stat().st_mode & stat.S_IXUSR)
        text = script.read_text(encoding="utf-8")
        self.assertIn("EAW_REQUIRE_AUTH", text)
        self.assertIn("EAW_DEMO_MODE", text)
        self.assertIn("@sha256:", text)
        self.assertIn("staging-smoke.sh", text)


if __name__ == "__main__":
    unittest.main()
