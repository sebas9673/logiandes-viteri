#!/usr/bin/env python3
"""Compare the authenticated load journal against the read-only SQL export."""

import argparse
from collections import Counter
import csv
from datetime import datetime
import json
from pathlib import Path
import sys


def reconcile(attempts, rows, expected_201, fault):
    stored = {}
    for row in rows:
        stored.setdefault(row["cliente"], []).append(row)
    confirmed = [item for item in attempts if item["http"] == 201]
    if len(confirmed) != expected_201 or len({i["cliente"] for i in attempts}) != len(attempts):
        raise ValueError("Bitácora incompleta o identificadores de intento repetidos")
    observed = [r for item in attempts for r in stored.get(item["cliente"], [])]
    expected_clients = {item["cliente"] for item in attempts}
    confirmed_clients = {item["cliente"] for item in confirmed}
    missing = [item["cliente"] for item in confirmed
               if not any(str(item["pedido_id"]) == row["id"] for row in stored.get(item["cliente"], []))]
    after_fault = [item for item in confirmed
                   if item["pedido_id"] is not None and datetime.fromisoformat(item["inicio_utc"]) >= fault]
    first = min((datetime.fromisoformat(item["fin_utc"]) for item in after_fault), default=None)
    return {
        "intentos_post": len(attempts),
        "http_201": len(confirmed),
        "http_201_sin_fila_coincidente": missing,
        "persistidos_sin_http_201": sorted(set(stored) & (expected_clients - confirmed_clients)),
        "persistidos_sin_intento_registrado": sorted(set(stored) - expected_clients),
        "clientes_con_mas_de_un_pedido": sorted(k for k, v in stored.items() if len(v) > 1),
        "pedidos_no_terminales": sorted(r["id"] for r in observed if r["saga"] not in ("CONFIRMADO", "CANCELADO")),
        "efectos_confirmados_incompletos": sorted(
            r["id"] for r in observed if r["saga"] == "CONFIRMADO" and
            (r["outbox_pendiente"], r["facturas"], r["notificaciones_confirmadas"]) != ("0", "1", "1")
        ),
        "primer_201_de_post_iniciado_tras_fallo_utc": first.isoformat() if first else None,
        "segundos_hasta_primer_201_posterior": (first - fault).total_seconds() if first else None,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run-id", required=True)
    for name in ("journal", "csv", "summary"):
        p.add_argument(f"--{name}", required=True, type=Path)
    p.add_argument("--fault-utc", required=True)
    args = p.parse_args()
    attempts = []
    for line in args.journal.read_text(encoding="utf-8").splitlines():
        if not line.startswith("{"):
            continue
        item = json.loads(line)
        if item.get("tipo") == "pedido_http":
            if item["run_id"] != args.run_id:
                p.error("La bitácora incluye otro RUN_ID")
            attempts.append(item)
    try:
        metrics = json.loads(args.summary.read_text(encoding="utf-8"))["metrics"]
        expected = {
            name: metrics.get(name, {}).get("count", 0)
            for name in ("pedidos_http_201", "pedidos_http_429", "pedidos_otras_respuestas")
        }
        counts = Counter(
            {201: "pedidos_http_201", 429: "pedidos_http_429"}.get(
                attempt["http"], "pedidos_otras_respuestas"
            )
            for attempt in attempts
        )
        if counts != Counter(expected) or not attempts:
            raise ValueError("La bitácora de pedidos no coincide con los contadores de k6")
        with args.csv.open(encoding="utf-8", newline="") as stream:
            fault = datetime.fromisoformat(args.fault_utc)
            if fault.utcoffset() is None:
                raise ValueError("El marcador debe incluir zona horaria")
            result = reconcile(attempts, list(csv.DictReader(stream)), expected["pedidos_http_201"], fault)
    except (ValueError, KeyError, TypeError) as error:
        p.error(str(error))
    json.dump(result, sys.stdout, ensure_ascii=False, indent=2)
    print()


if __name__ == "__main__":
    main()
