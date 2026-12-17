#!/usr/bin/env python3
"""Explicitly create one authorized test order and verify durable effects."""

import argparse
import json
import os
import re
import secrets
import ssl
import subprocess
import sys
import time
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, HTTPSHandler, ProxyHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def psql(query, **variables):
    argv = ["psql", "-X", "-A", "-t", "-w", "-v", "ON_ERROR_STOP=1"]
    for key, value in variables.items():
        argv.extend(("-v", f"{key}={value}"))
    result = subprocess.run(argv, input=query, capture_output=True, text=True, timeout=10)
    if result.returncode:
        raise RuntimeError("Falló la consulta de verificación PostgreSQL")
    return result.stdout.strip()


BUSINESS = """
SELECT EXISTS(
  SELECT 1 FROM logi_t5.pedidos p
  JOIN logi_t5.sagas s ON s.pedido_id=p.id
  WHERE p.id=:'pedido_id'::bigint AND p.cliente=:'cliente'
    AND p.estado='CONFIRMADO' AND s.estado='CONFIRMADO'
    AND (SELECT count(*) FROM logi_t5.outbox o WHERE o.pedido_id=p.id
          AND o.routing_key='pedido.creado' AND o.enviado_en IS NOT NULL)=1
    AND (SELECT count(*) FROM logi_t5.facturas f WHERE f.pedido_id=p.id)=1
    AND (SELECT count(*) FROM logi_t5.notificaciones n WHERE n.pedido_id=p.id
          AND n.tipo='pedido.confirmado')=1
    AND NOT EXISTS (SELECT 1 FROM logi_t5.outbox o WHERE o.pedido_id=p.id AND o.enviado_en IS NULL)
);
"""
EXPECTED_SPANS = {"POST /api/pedidos", "postgresql.transaction", "outbox.enqueue",
                  "rabbitmq.publish", "rabbitmq.process"}


def span_names(value):
    if isinstance(value, dict):
        if ("spanId" in value or "span_id" in value) and isinstance(value.get("name"), str):
            yield value["name"]
        for child in value.values():
            yield from span_names(child)
    elif isinstance(value, list):
        for child in value:
            yield from span_names(child)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--waf-url", required=True)
    parser.add_argument("--tempo-url", required=True, help="URL local de port-forward a Tempo")
    parser.add_argument("--ca-file", required=True)
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument("--create-test-order", action="store_true", required=True)
    args = parser.parse_args()
    token = os.getenv("LOGI_JWT")
    if not token or not re.fullmatch(r"[a-zA-Z0-9-]{1,48}", args.run_id) or args.timeout <= 0:
        parser.error("Se requiere LOGI_JWT, RUN_ID válido y timeout positivo")
    if not re.fullmatch(r"https://[a-zA-Z0-9.-]+:30080/?", args.waf_url):
        parser.error("Use el HTTPS privado del WAF en 30080")
    if not re.fullmatch(r"http://(?:localhost|127\.0\.0\.1):[0-9]+/?", args.tempo_url):
        parser.error("Use un port-forward local de Tempo")
    customer = f"PF-SMOKE-{args.run_id}"
    if psql("SELECT EXISTS(SELECT 1 FROM logi_t5.pedidos WHERE cliente=:'cliente');", cliente=customer) != "f":
        sys.exit("RUN_ID ya utilizado o resultado imprevisto. No se envió un pedido.")
    trace_id = secrets.token_hex(16)
    request = Request(args.waf_url.rstrip("/") + "/api/pedidos",
                      data=json.dumps({"cliente": customer, "importe": 100}).encode(),
                      headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json",
                               "traceparent": f"00-{trace_id}-{secrets.token_hex(8)}-01"})
    opener = build_opener(
        NoRedirect(), ProxyHandler({}), HTTPSHandler(context=ssl.create_default_context(cafile=args.ca_file)),
    )
    try:
        with opener.open(args.tempo_url.rstrip("/") + "/ready", timeout=5) as ready:
            if ready.status != 200:
                raise OSError("Tempo no está listo")
    except OSError:
        sys.exit("Tempo no está listo. No se envió un pedido.")
    try:
        with opener.open(request, timeout=10) as response:
            result = json.load(response)
            order = result.get("pedido_id")
            if response.status != 201 or type(order) is not int or order <= 0:
                raise ValueError("Respuesta de creación inesperada")
    except HTTPError as error:
        sys.exit(f"POST devolvió HTTP {error.code}. Conciliar por RUN_ID antes de reintentar.")
    except (OSError, ValueError, AttributeError):
        sys.exit("Resultado del POST indeterminado. Conciliar por RUN_ID antes de reintentar.")
    print(json.dumps({"run_id": args.run_id, "pedido_id": order, "trace_id": trace_id, "http": 201}), flush=True)
    deadline = time.monotonic() + args.timeout
    business_ok = trace_ok = False
    while time.monotonic() < deadline:
        if not business_ok:
            business_ok = psql(BUSINESS, pedido_id=order, cliente=customer) == "t"
        if not trace_ok:
            try:
                trace_request = Request(
                    args.tempo_url.rstrip("/") + "/api/traces/" + trace_id,
                    headers={"Accept": "application/json"},
                )
                with opener.open(trace_request, timeout=5) as trace:
                    trace_ok = EXPECTED_SPANS <= set(span_names(json.load(trace)))
            except (OSError, ValueError):
                pass
        if business_ok and trace_ok:
            print(json.dumps({"negocio_verificado": True, "traza_verificada": True}))
            return
        time.sleep(3)
    sys.exit(f"Verificación parcial: negocio={business_ok}, traza={trace_ok}. No reenviar el POST.")


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, subprocess.TimeoutExpired):
        sys.exit("PostgreSQL no pudo verificarse. Conciliar antes de reenviar el POST.")
