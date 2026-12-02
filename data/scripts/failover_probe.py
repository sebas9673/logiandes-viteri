#!/usr/bin/env python3
"""LogiAndes Tarea 3: generador de carga y medicion de failover.

No modifica el cluster ni ejecuta acciones destructivas. Solo usa una tabla
independiente creada explicitamente con el subcomando init.
"""

import argparse
import csv
import json
import math
import os
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

TABLE = "t3_prueba_failover"
HEADER = ["run_id", "seq", "utc", "monotonic_ns", "estado", "latencia_ms", "error_tipo"]
MARKER_HEADER = ["evento", "utc", "monotonic_ns"]


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def db_connect():
    try:
        import psycopg
    except ImportError as exc:
        raise RuntimeError("Instala la dependencia: pip install 'psycopg[binary]>=3.2,<4'") from exc
    dsn = os.getenv("PG_TEST_DSN")
    if not dsn:
        raise RuntimeError("Falta PG_TEST_DSN. Configuralo localmente, nunca en Git.")
    # La URL/contrasena no se imprime en salidas ni archivos.
    return psycopg.connect(dsn, autocommit=True, connect_timeout=2)


def check_database(conn, expected):
    dbname = conn.execute("SELECT current_database()").fetchone()[0]
    if dbname != expected:
        raise RuntimeError(f"Base conectada: {dbname!r}; se esperaba {expected!r}. Operacion cancelada.")


def init(args):
    with db_connect() as conn:
        check_database(conn, args.expected_db)
        if conn.execute("SELECT pg_is_in_recovery()").fetchone()[0]:
            raise RuntimeError("El endpoint apunta a una replica de solo lectura, no al primario.")
        conn.execute(f"""CREATE TABLE IF NOT EXISTS {TABLE} (
            run_id uuid NOT NULL,
            seq bigint NOT NULL,
            creado timestamptz NOT NULL DEFAULT clock_timestamp(),
            PRIMARY KEY (run_id, seq)
        )""")
    print(f"Tabla {TABLE} preparada solo en {args.expected_db}.")


def run(args):
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=False)
    run_id = str(uuid.uuid4())
    meta = {"run_id": run_id, "modo": args.mode, "periodo_ms": args.period_ms,
            "duracion_s": args.duration_sec, "base_esperada": args.expected_db,
            "inicio_utc": utc_now()}
    (out / "run.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    with (out / "intentos.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=HEADER)
        writer.writeheader()
        handle.flush()
        os.fsync(handle.fileno())
        conn = None
        seq = 0
        stop_at = time.monotonic() + args.duration_sec
        print(f"RUN_ID={run_id}  modo={args.mode}  salida={out}", flush=True)
        print("Deja corriendo esta consola. Marca la caida desde otra consola con 'mark'.", flush=True)
        try:
            while time.monotonic() < stop_at:
                seq += 1
                start_ns = time.monotonic_ns()
                status = "ERROR"
                error_type = ""
                try:
                    if conn is None or conn.closed:
                        conn = db_connect()
                        check_database(conn, args.expected_db)
                        if conn.execute("SELECT pg_is_in_recovery()").fetchone()[0]:
                            raise RuntimeError("El endpoint RW esta enviando escrituras a una replica")
                    conn.execute(f"INSERT INTO {TABLE} (run_id, seq) VALUES (%s, %s)",
                                 (run_id, seq))
                    status = "ACK"
                except Exception as exc:
                    error_type = type(exc).__name__
                    if conn is not None:
                        try:
                            conn.close()
                        except Exception:
                            pass
                    conn = None
                latency_ms = (time.monotonic_ns() - start_ns) / 1_000_000
                writer.writerow({"run_id": run_id, "seq": seq, "utc": utc_now(),
                                 "monotonic_ns": time.monotonic_ns(), "estado": status,
                                 "latencia_ms": f"{latency_ms:.3f}", "error_tipo": error_type})
                handle.flush()
                os.fsync(handle.fileno())  # Persistir cada ACK en disco del cliente
                if seq % 25 == 0 or status == "ERROR":
                    print(f"intento={seq} {status} {latency_ms:.1f}ms {error_type}", flush=True)
                remaining = args.period_ms / 1000 - (time.monotonic_ns() - start_ns) / 1e9
                if remaining > 0:
                    time.sleep(remaining)
        except KeyboardInterrupt:
            print("Interrumpido por usuario; se conservan los intentos registrados.", flush=True)
        finally:
            if conn is not None:
                conn.close()
            (out / "finalizado.txt").write_text(utc_now() + "\n", encoding="utf-8")
    print(f"Fin: {seq} intentos. Para calcular resultados: report --out {out}")


def mark(args):
    out = Path(args.out)
    if not (out / "run.json").is_file():
        raise RuntimeError("No existe run.json. Utiliza el mismo --out que en run.")
    path = out / "marcadores.csv"
    exists = path.exists()
    with path.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=MARKER_HEADER)
        if not exists:
            writer.writeheader()
        row = {"evento": args.event, "utc": utc_now(), "monotonic_ns": time.monotonic_ns()}
        writer.writerow(row)
        handle.flush()
        os.fsync(handle.fileno())
    print(f"Marcador {args.event}: {row['utc']} (misma maquina que el generador)")


def percentile(values, pct):
    if not values:
        return None
    xs = sorted(values)
    pos = (len(xs) - 1) * pct / 100
    i = math.floor(pos)
    return xs[i] + (xs[math.ceil(pos)] - xs[i]) * (pos - i)


def report(args):
    out = Path(args.out)
    if not (out / "finalizado.txt").exists():
        raise RuntimeError("La prueba aun no finalizo (falta finalizado.txt).")
    meta = json.loads((out / "run.json").read_text(encoding="utf-8"))
    with (out / "intentos.csv").open(newline="", encoding="utf-8") as handle:
        attempts = list(csv.DictReader(handle))
    if not attempts:
        raise RuntimeError("No hay intentos registrados.")
    acks = [r for r in attempts if r["estado"] == "ACK"]
    markers = []
    if (out / "marcadores.csv").exists():
        with (out / "marcadores.csv").open(newline="", encoding="utf-8") as handle:
            markers = list(csv.DictReader(handle))
    faults = [x for x in markers if x["evento"] == "fallo_confirmado"]
    if len(faults) != 1:
        raise RuntimeError("Registra exactamente un marcador 'fallo_confirmado' por prueba.")
    fault_ns = int(faults[0]["monotonic_ns"])
    before = [r for r in acks if int(r["monotonic_ns"]) < fault_ns]
    after = [r for r in acks if int(r["monotonic_ns"]) > fault_ns]
    if not before or not after:
        raise RuntimeError("Se requieren ACK confirmados antes y despues del marcador de fallo.")
    with db_connect() as conn:
        check_database(conn, meta["base_esperada"])
        if conn.execute("SELECT pg_is_in_recovery()").fetchone()[0]:
            raise RuntimeError("La consulta debe ir al nuevo primario mediante endpoint RW.")
        rows = conn.execute(f"SELECT seq FROM {TABLE} WHERE run_id=%s",
                            (meta["run_id"],)).fetchall()
    present = {int(r[0]) for r in rows}
    lost = [r for r in acks if int(r["seq"]) not in present]
    # Solo calcular RPO temporal si se ve un ACK anterior al fallo recuperado.
    recovered_before = [r for r in before if int(r["seq"]) in present]
    rpo_s = round((fault_ns - max(int(r["monotonic_ns"]) for r in recovered_before)) / 1e9, 3) if lost and recovered_before else (0.0 if not lost else None)
    recovery_ack = min(after, key=lambda r: int(r["monotonic_ns"]))
    rto_s = round((int(recovery_ack["monotonic_ns"]) - fault_ns) / 1e9, 3)
    result = {"run_id": meta["run_id"], "modo": meta["modo"],
              "total_intentos": len(attempts), "acks": len(acks),
              "errores_no_confirmados": len(attempts) - len(acks),
              "acks_perdidos": len(lost), "ids_confirmados_perdidos": [int(x["seq"]) for x in lost],
              "rto_observado_s": rto_s, "rpo_aproximado_s": rpo_s,
              "p95_ms_acks_antes_del_fallo": round(percentile([float(x["latencia_ms"]) for x in before], 95), 3),
              "p95_ms_acks_totales": round(percentile([float(x["latencia_ms"]) for x in acks], 95), 3),
              "marcador_fallo_utc": faults[0]["utc"], "primer_ack_posterior_utc": recovery_ack["utc"],
              "nota": "RTO desde marcador manual de fallo confirmado al primer ACK posterior; validar hora real del fallo. RPO temporal estimado usando ACK recuperados previos al fallo; no representa PITR. P95 incluye solo ACK exitosos."}
    (out / "resumen.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2, ensure_ascii=False))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    q = sub.add_parser("init", help="Crear tabla de prueba (solo en la BD esperada)")
    q.add_argument("--expected-db", required=True)
    q.set_defaults(func=init)
    q = sub.add_parser("run", help="Enviar INSERT con ACK y registrar latencias")
    q.add_argument("--expected-db", required=True)
    q.add_argument("--mode", choices=["async", "sync"], required=True)
    q.add_argument("--out", required=True)
    q.add_argument("--duration-sec", type=int, default=180)
    q.add_argument("--period-ms", type=int, default=200)
    q.set_defaults(func=run)
    q = sub.add_parser("mark", help="Registrar instante del fallo confirmado")
    q.add_argument("--out", required=True)
    q.add_argument("--event", choices=["fallo_confirmado"], required=True)
    q.set_defaults(func=mark)
    q = sub.add_parser("report", help="Calcular perdida, RTO y p95 contra el nuevo primario")
    q.add_argument("--out", required=True)
    q.set_defaults(func=report)
    a = p.parse_args()
    if getattr(a, "duration_sec", 1) <= 0 or getattr(a, "period_ms", 1) <= 0:
        p.error("La duracion y periodo deben ser mayores a cero")
    try:
        a.func(a)
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
