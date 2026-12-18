#!/usr/bin/env python3
"""Render application workloads in explicit rollout phases, without applying them."""

import argparse
from pathlib import Path
import re
import sys

import yaml

ROOT = Path(__file__).resolve().parents[1]
OTLP = "http://pf-collector.logi-observabilidad.svc:4318"
ROLES = ("credito", "despacho", "facturacion", "rastreo", "notificaciones", "relay")


def load(path):
    return list(yaml.safe_load_all((ROOT / path).read_text(encoding="utf-8")))


def render(phase, image):
    if not re.fullmatch(r"(docker\.io/)?logiandes/proyecto-final:[0-9a-f]{40}-[0-9a-f]{64}", image):
        raise ValueError("Use la referencia completa del build con SHA del commit y digest de la base")
    if phase == "api":
        resources = [
            *load("k8s/tarea7/saga.yaml"),
            *(obj for obj in load("k8s/tarea6/saga.yaml") if obj["kind"] == "Service"),
            *(obj for role in ROLES for obj in load(f"k8s/tarea6/{role}.yaml")),
        ]
    elif phase == "workers":
        resources = load("k8s/tarea7/workers.yaml")
    else:
        raise ValueError("Fase desconocida")
    for resource in resources:
        resource["metadata"]["namespace"] = "logiandes"
        if resource["kind"] != "Deployment":
            continue
        name = resource["metadata"]["name"]
        container, = resource["spec"]["template"]["spec"]["containers"]
        container["image"] = image
        container["imagePullPolicy"] = "Never"
        container["command"] = ["python", "-m", "logiandes5"]
        env = [e for e in container["env"] if e["name"] not in
               {"OTEL_EXPORTER_OTLP_ENDPOINT", "OTEL_SERVICE_NAME"}]
        container["env"] = env + [
            {"name": "OTEL_EXPORTER_OTLP_ENDPOINT", "value": OTLP},
            {"name": "OTEL_SERVICE_NAME", "value": f"logiandes-{name}"},
        ]
    return resources


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("api", "workers"))
    parser.add_argument("image")
    args = parser.parse_args()
    try:
        yaml.safe_dump_all(render(args.phase, args.image), sys.stdout, sort_keys=False)
    except ValueError as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
