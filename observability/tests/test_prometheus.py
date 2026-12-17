import importlib.util
from pathlib import Path
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1] / "prometheus"
SPEC = importlib.util.spec_from_file_location("render", ROOT / "render.py")
render = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(render)


class PrometheusConfigTests(unittest.TestCase):
    def setUp(self):
        self.extra = yaml.safe_load((ROOT / "scrape.yaml").read_text())
        self.original = {
            "scrape_configs": [{"job_name": "saga-t7"}],
            "rule_files": ["original.yml"],
            "alerting": {"alertmanagers": []},
        }

    def test_preserves_existing_config_and_is_idempotent(self):
        merged = render.merge_config(self.original, self.extra)
        self.assertEqual(merged["scrape_configs"][0], self.original["scrape_configs"][0])
        self.assertEqual(merged["rule_files"][0], "original.yml")
        self.assertEqual(merged["alerting"], self.original["alerting"])
        self.assertEqual(merged, render.merge_config(merged, self.extra))

    def test_rejects_conflicting_job_and_missing_saga(self):
        self.original["scrape_configs"].append({"job_name": "pf-sql"})
        with self.assertRaises(ValueError):
            render.merge_config(self.original, self.extra)
        with self.assertRaises(ValueError):
            render.merge_config({}, self.extra)
