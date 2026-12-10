#!/bin/bash
# Ejecutar en APP A. CLI local para una alarma visible (sin credenciales impresas).
set -euo pipefail
cd "$(dirname "$0")/../../messaging"
set -a
. ./.env
set +a
curl --max-time 15 --fail --silent --show-error -u "$ADMIN_USER:$ADMIN_PASSWORD" \
  'http://127.0.0.1:15672/api/queues/%2F' | python3 -c '
import sys,json
queues=json.load(sys.stdin)
found=False
for q in queues:
    if q["name"].startswith("q.dlq."):
        n=q.get("messages",0)
        print(f"{q["name"]}: {n} mensajes")
        if n>0: found=True
if found: print("ALERTA: mensajes sin procesar en DLQ")
else: print("OK: todas las DLQ vacias")
'
