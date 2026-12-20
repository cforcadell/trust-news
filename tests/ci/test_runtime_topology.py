"""Local checks for the reusable journal topology gate."""

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "ci"))
spec = importlib.util.spec_from_file_location("runtime_topology", ROOT / "scripts" / "ci" / "check-runtime-topology.py")
topology = importlib.util.module_from_spec(spec)
spec.loader.exec_module(topology)


def deployment(name, claim, *, replicas=1):
    return {"kind": "Deployment", "metadata": {"name": name, "namespace": "apis"},
            "spec": {"replicas": replicas, "strategy": {"type": "Recreate"},
                     "selector": {"matchLabels": {"app": name}},
                     "template": {"spec": {
                         "containers": [{"name": name, "volumeMounts": [
                             {"name": "runtime", "mountPath": topology.MOUNT_PATH}]}],
                         "volumes": [{"name": "runtime", "persistentVolumeClaim": {"claimName": claim}}]}}},
            "status": {"readyReplicas": 1}}


def pvc(claim, uid="original"):
    return {"kind": "PersistentVolumeClaim", "metadata": {"name": claim, "uid": uid},
            "spec": {"accessModes": ["ReadWriteOnce"], "volumeName": "pv-original",
                     "resources": {"requests": {"storage": "2Gi"}}},
            "status": {"phase": "Bound", "capacity": {"storage": "2Gi"}}}


class RuntimeTopologyTest(unittest.TestCase):
    def test_rejects_shared_claim_and_multiple_writers(self):
        first = [deployment("worker-a", "shared"), pvc("shared")]
        second = [deployment("worker-b", "shared"), pvc("shared")]
        with patch.object(topology, "render", side_effect=[first, second]):
            with self.assertRaisesRegex(ValueError, "shared by"):
                topology.expected_topology(["a", "b"])
        with patch.object(topology, "render", return_value=[deployment("worker-a", "private", replicas=2), pvc("private")]):
            with self.assertRaisesRegex(ValueError, "one replica"):
                topology.expected_topology(["a"])

    def test_rollout_keeps_same_bound_claim_and_volume(self):
        manifest = [deployment("worker-a", "private"), pvc("private")]
        with patch.object(topology, "render", return_value=manifest):
            expected = topology.expected_topology(["a"])
        current_pvc = pvc("private")
        pod = {"spec": manifest[0]["spec"]["template"]["spec"],
               "status": {"phase": "Running", "conditions": [{"type": "Ready", "status": "True"}]}}

        def fake_kubectl(*args, missing_ok=False):
            if args[1] == "deployment":
                return manifest[0]
            if args[1] == "pvc":
                return current_pvc
            if args[1] == "pods":
                return {"items": [pod]}
            raise AssertionError(args)

        with tempfile.TemporaryDirectory() as directory, patch.object(topology, "kubectl_json", side_effect=fake_kubectl):
            snapshot = Path(directory) / "before.json"
            topology.capture_before(expected, snapshot)
            self.assertEqual(json.loads(snapshot.read_text())["apis/worker-a"]["claim_uid"], "original")
            topology.check_live(expected, snapshot)
            current_pvc["metadata"]["uid"] = "replaced"
            with self.assertRaisesRegex(ValueError, "changed during rollout"):
                topology.check_live(expected, snapshot)


if __name__ == "__main__":
    unittest.main()
