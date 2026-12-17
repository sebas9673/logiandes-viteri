"""Build a merge patch for the existing prometheus-t7 ConfigMap."""

import argparse
import json
from pathlib import Path
import sys

import yaml

ROOT = Path(__file__).parent


def merge_config(base, extra):
    base = dict(base)
    jobs = {job["job_name"]: job for job in base.get("scrape_configs", [])}
    for job in extra["scrape_configs"]:
        name = job["job_name"]
        previous = {**job, "static_configs": [{"targets": ["10.0.21.10:15692"]}]}
        if name in jobs and jobs[name] != job and not (
            name == "pf-rabbitmq" and jobs[name] == previous
        ):
            raise ValueError(f"Existe otro scrape con nombre {name}")
        jobs[name] = job
    if "saga-t7" not in jobs:
        raise ValueError("Falta el scrape existente saga-t7")
    base["scrape_configs"] = list(jobs.values())
    base["rule_files"] = list(dict.fromkeys([*base.get("rule_files", []), *extra["rule_files"]]))
    if "alerting" in extra:
        alerting = dict(base.get("alerting", {}))
        managers = list(alerting.get("alertmanagers", []))
        for manager in extra["alerting"]["alertmanagers"]:
            if manager not in managers:
                managers.append(manager)
        alerting["alertmanagers"] = managers
        base["alerting"] = alerting
    return base


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config-only", action="store_true", help="Leer y emitir Prometheus YAML")
    args = parser.parse_args()
    original = yaml.safe_load(sys.stdin)
    config = original if args.config_only else yaml.safe_load(original["data"]["prometheus.yml"])
    extra = yaml.safe_load((ROOT / "scrape.yaml").read_text(encoding="utf-8"))
    config_text = yaml.safe_dump(merge_config(config, extra), sort_keys=False)
    if args.config_only:
        print(config_text, end="")
    else:
        json.dump({"data": {
            "prometheus.yml": config_text,
            "pf-rules.yml": (ROOT / "rules.yaml").read_text(encoding="utf-8"),
        }}, sys.stdout)


if __name__ == "__main__":
    main()
