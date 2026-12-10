#!/bin/sh
# Ejecutar como root desde messaging/ una vez que .env/certs existan.
set -eu
cd "$(dirname "$0")/.."
if [ ! -f .env ] || [ ! -f certs/server.key ] || [ ! -f certs/ca.crt ]; then
  echo "Faltan .env y/o certs de este nodo" >&2
  exit 1
fi
set -a
. ./.env
set +a
mkdir -p "$DATA_DIR"
chown -R 999:999 "$DATA_DIR" certs
chmod 700 certs
chmod 600 certs/server.key
chmod 644 certs/*.crt
chmod 600 .env
docker compose config --quiet
echo "Archivos y permisos preparados para $NODE_HOST"
