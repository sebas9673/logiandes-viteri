import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from logiandes5 import worker_health


class WorkerImageTests(unittest.TestCase):
    def test_probe_deployments_do_not_reuse_pre_readiness_image(self):
        root = Path(__file__).resolve().parents[2]
        manifest = (root / "k8s/tarea7/workers.yaml").read_text(encoding="utf-8")
        deployment_images = re.findall(r"^\s+image:\s+(\S+)\s*$", manifest, re.MULTILINE)
        self.assertEqual(len(deployment_images), 3)
        self.assertNotIn("logiandes/t7-scale:local", deployment_images)


class WorkerHealthTests(unittest.TestCase):
    def setUp(self):
        self.directory = self.enterContext(tempfile.TemporaryDirectory())
        self.path = Path(self.directory) / worker_health.marker_path().name
        self.enterContext(patch.object(worker_health, "marker_path", return_value=self.path))

    def test_refresh_clear_and_expiry(self):
        self.assertFalse(worker_health.is_ready(os.getpid()))
        with patch.object(worker_health.time, "monotonic", return_value=100):
            worker_health.refresh()
        self.assertEqual(json.loads(self.path.read_text()), {"pid": os.getpid(), "monotonic": 100})
        for now, ready in ((99, False), (100, True), (160, True), (160.01, False)):
            with self.subTest(now=now), patch.object(worker_health.time, "monotonic", return_value=now):
                self.assertEqual(worker_health.is_ready(os.getpid()), ready)
        worker_health.clear()
        self.assertFalse(self.path.exists())

    def test_corrupt_and_other_pid(self):
        for content in ('{', 'null', '{}', '{"pid":2,"monotonic":100}',
                        '{"pid":true,"monotonic":100}', '{"pid":1,"monotonic":NaN}',
                        '{"pid":1,"monotonic":"100"}'):
            with self.subTest(content=content):
                self.path.write_text(content, encoding="utf-8")
                with patch.object(worker_health.time, "monotonic", return_value=100):
                    self.assertFalse(worker_health.is_ready())

    def test_failed_replace_leaves_no_partial_marker(self):
        worker_health.refresh()
        original = self.path.read_bytes()
        with patch.object(Path, "replace", side_effect=PermissionError), self.assertLogs(worker_health.LOG):
            worker_health.refresh()
        self.assertEqual(self.path.read_bytes(), original)
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_exec_probe_exit_codes(self):
        cwd = Path(__file__).resolve().parents[1]
        env = {**os.environ, "TMPDIR": self.directory, "TEMP": self.directory, "TMP": self.directory,
               "PYTHONDONTWRITEBYTECODE": "1"}
        for pid, expected in ((2, 1), (1, 0)):
            self.path.write_text(
                json.dumps({"pid": pid, "monotonic": worker_health.time.monotonic()}), encoding="utf-8",
            )
            result = subprocess.run(
                [sys.executable, "-B", "-m", "logiandes5.worker_health"], cwd=cwd, env=env,
                capture_output=True, timeout=10,
            )
            self.assertEqual(result.returncode, expected, result.stderr)
