#!/usr/bin/env python3
"""Record real phase boundaries during one future rollout from one workstation."""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import time

PHASES = ("inicio", "infra_lista", "datos_listos", "imagenes_listas",
          "servicios_listos", "observabilidad_lista", "humo_aprobado")


def record(path, phase):
    previous = []
    if path.exists():
        previous = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    if len(previous) >= len(PHASES) or phase != PHASES[len(previous)]:
        raise ValueError("Fase repetida o fuera del orden del procedimiento")
    now = time.monotonic_ns()
    if previous and now < previous[-1]["monotonic_ns"]:
        raise ValueError("Reloj monotónico discontinuo; conservar la captura parcial")
    marker = {"fase": phase, "utc": datetime.now(timezone.utc).isoformat(),
              "monotonic_ns": now}
    if previous:
        marker["segundos_desde_anterior"] = (now - previous[-1]["monotonic_ns"]) / 1e9
        marker["segundos_desde_inicio"] = (now - previous[0]["monotonic_ns"]) / 1e9
    with path.open("a" if previous else "x", encoding="utf-8") as stream:
        stream.write(json.dumps(marker) + "\n")
    return marker


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("journal", type=Path)
    parser.add_argument("phase", choices=PHASES)
    args = parser.parse_args()
    try:
        print(json.dumps(record(args.journal, args.phase)))
    except (ValueError, OSError) as error:
        parser.error(str(error))
