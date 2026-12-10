#!/bin/sh
# Ejecutar SOLO en rmq-a, una vez importada la topología.
set -eu
cd "$(dirname "$0")/.."
if [ ! -f generated/services.env ]; then
  echo "Falta generated/services.env (producido por generar-pki-y-entornos.sh)" >&2
  exit 1
fi
. generated/services.env
user() {
  NAME="$1"; PASS="$2"; WRITE="$3"; READ="$4"
  # La topología ya existe: ningún consumidor debe configurar colas.
  if ! sudo docker exec logi-rabbitmq rabbitmqctl list_users -q | grep -q "^logi-$NAME[[:space:]]"; then
    sudo docker exec logi-rabbitmq rabbitmqctl add_user "logi-$NAME" "$PASS"
  fi
  sudo docker exec logi-rabbitmq rabbitmqctl set_permissions -p / "logi-$NAME" '^$' "$WRITE" "$READ"
}
user pedidos "$PASS_PEDIDOS" '^logiandes\.eventos$' '^$'
user credito "$PASS_CREDITO" '^logiandes\.eventos$' '^q\.credito$'
user despacho "$PASS_DESPACHO" '^logiandes\.eventos$' '^q\.despacho$'
user saga "$PASS_SAGA" '^logiandes\.(eventos|comandos|reintentos\.(5s|30s|120s))$' '^q\.saga$'
user rastreo "$PASS_RASTREO" '^logiandes\.reintentos\.(5s|30s|120s)$' '^q\.rastreo$'
user facturacion "$PASS_FACTURACION" '^logiandes\.reintentos\.(5s|30s|120s)$' '^q\.facturacion$'
user notificaciones "$PASS_NOTIFICACIONES" '^logiandes\.reintentos\.(5s|30s|120s)$' '^q\.notificaciones$'
sudo docker exec logi-rabbitmq rabbitmqctl list_users
