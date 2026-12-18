import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


def module(file):
    spec = importlib.util.spec_from_file_location(file, ROOT / (file + ".py"))
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


guard = module("check-adoption-plan")
renderer = module("render-workloads")


class DeploymentTests(unittest.TestCase):
    def test_images_and_single_saga_definition(self):
        image = "docker.io/logiandes/proyecto-final:" + "a" * 40 + "-" + "b" * 64
        for phase, count in (("api", 7), ("workers", 3)):
            docs = renderer.render(phase, image)
            deployments = [d for d in docs if d["kind"] == "Deployment"]
            self.assertEqual(len(deployments), count)
            self.assertEqual(len({d["metadata"]["name"] for d in deployments}), count)
            for d in deployments:
                pod = d["spec"]["template"]["spec"]
                container, = pod["containers"]
                self.assertEqual(container["image"], image)
                self.assertEqual(container["imagePullPolicy"], "Never")
                self.assertEqual(container["command"], ["python", "-m", "logiandes5"])
                name = d["metadata"]["name"]
                expected_args = ["api"] if phase == "api" else ["consumer", name.removeprefix("worker-")]
                self.assertEqual(container["args"], expected_args)
                pool_env = {
                    e["name"]: e.get("value") for e in container["env"]
                    if e["name"].startswith("PGPOOL_")
                }
                expected_pool = {"PGPOOL_MIN": "3", "PGPOOL_MAX": "6"} if name == "saga" else {}
                self.assertEqual(pool_env, expected_pool)
                self.assertEqual(sum(e["name"] == "OTEL_EXPORTER_OTLP_ENDPOINT" for e in container["env"]), 1)
                if phase == "workers" or d["metadata"]["name"] == "saga":
                    self.assertNotIn("replicas", d["spec"])
        with self.assertRaises(ValueError):
            renderer.render("api", "logiandes/proyecto-final:latest")

    def test_guard_allows_only_full_import_without_vm_changes(self):
        names = [
            *(f'module.compute.proxmox_virtual_environment_vm.servers["{role}"]'
              for role in ("app-a", "app-b", "lb", "bastion")),
            *(f'module.network.proxmox_network_linux_bridge.private["{name}"]'
              for name in ("app_a", "app_b", "data")),
        ]
        changes = [{"address": n, "mode": "managed", "change": {"actions": ["no-op"]}} for n in names]
        changes.append({
            "address": 'proxmox_virtual_environment_vm.k3s["existing"]',
            "mode": "managed",
            "change": {"actions": ["no-op"], "importing": {"id": "pve/214"}},
        })
        plan = {"errored": False, "resource_changes": changes}
        guard.validate(plan, "pve")
        with self.assertRaises(ValueError):
            guard.validate({**plan, "resource_changes": changes[1:]}, "pve")
        with self.assertRaises(ValueError):
            guard.validate(plan, "otro")
        for action in (["update"], ["delete", "create"], ["create"], ["delete"]):
            changes[0]["change"]["actions"] = action
            with self.assertRaises(ValueError):
                guard.validate(plan, "pve")
