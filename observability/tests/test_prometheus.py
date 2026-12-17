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
            "alerting": {"alertmanagers": [{"static_configs": [{"targets": ["existing:9093"]}]}]},
        }

    def test_preserves_existing_config_and_is_idempotent(self):
        merged = render.merge_config(self.original, self.extra)
        self.assertEqual(merged["scrape_configs"][0], self.original["scrape_configs"][0])
        self.assertEqual(merged["rule_files"][0], "original.yml")
        self.assertEqual(merged["alerting"]["alertmanagers"],
                         self.original["alerting"]["alertmanagers"] + self.extra["alerting"]["alertmanagers"])
        self.assertEqual(merged, render.merge_config(merged, self.extra))

    def test_upgrades_original_rabbitmq_scrape_to_three_targets(self):
        expected = next(j for j in self.extra["scrape_configs"] if j["job_name"] == "pf-rabbitmq")
        self.original["scrape_configs"].append(
            {**expected, "static_configs": [{"targets": ["10.0.21.10:15692"]}]},
        )
        merged = render.merge_config(self.original, self.extra)
        rabbitmq = next(j for j in merged["scrape_configs"] if j["job_name"] == "pf-rabbitmq")
        self.assertEqual(len(rabbitmq["static_configs"][0]["targets"]), 3)

    def test_rejects_conflicting_job_and_missing_saga(self):
        self.original["scrape_configs"].append({"job_name": "pf-sql"})
        with self.assertRaises(ValueError):
            render.merge_config(self.original, self.extra)
        with self.assertRaises(ValueError):
            render.merge_config({}, self.extra)
