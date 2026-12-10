#!/bin/sh
# Ejecutar UNA SOLA VEZ en Linux con OpenSSL. No versionar generated/.
set -eu
umask 077
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
OUT="$ROOT/generated"
if [ -e "$OUT" ]; then
  echo "ABORTADO: $OUT ya existe; no regenerar secretos de un clúster existente" >&2
  exit 1
fi
mkdir -p "$OUT/ca" "$OUT/rmq-a/certs" "$OUT/rmq-b/certs" "$OUT/rmq-lb/certs"
openssl req -new -newkey rsa:2048 -nodes -x509 -sha256 -days 365 \
  -keyout "$OUT/ca/ca.key" -out "$OUT/ca/ca.crt" \
  -subj '/CN=LogiAndes RabbitMQ CA (laboratorio)' >/dev/null 2>&1
COOKIE=$(openssl rand -hex 32)
ADMIN_PASS=$(openssl rand -hex 24)
for item in rmq-a:10.0.21.10 rmq-b:10.0.21.11 rmq-lb:10.0.21.2; do
  NODE=${item%%:*}
  IP=${item#*:}
  CERTS="$OUT/$NODE/certs"
  openssl req -new -newkey rsa:2048 -nodes -sha256 \
    -keyout "$CERTS/server.key" -out "$CERTS/server.csr" \
    -subj "/CN=$NODE" >/dev/null 2>&1
  printf 'subjectAltName=DNS:%s,IP:%s\nextendedKeyUsage=serverAuth\nkeyUsage=digitalSignature,keyEncipherment\n' "$NODE" "$IP" > "$CERTS/server.ext"
  openssl x509 -req -in "$CERTS/server.csr" -CA "$OUT/ca/ca.crt" \
    -CAkey "$OUT/ca/ca.key" -CAcreateserial -out "$CERTS/server.crt" \
    -days 365 -sha256 -extfile "$CERTS/server.ext" >/dev/null 2>&1
  cp "$OUT/ca/ca.crt" "$CERTS/ca.crt"
  rm "$CERTS/server.csr" "$CERTS/server.ext"
  if [ "$NODE" = rmq-a ]; then DATA_DIR=/srv/logiandes-data/rabbitmq;
  else DATA_DIR=/opt/logiandes/rabbitmq/data; fi
  cat > "$OUT/$NODE/.env" <<EOF
NODE_HOST=$NODE
DATA_DIR=$DATA_DIR
ERLANG_COOKIE=$COOKIE
ADMIN_USER=logiadmin
ADMIN_PASSWORD=$ADMIN_PASS
EOF
done
cat > "$OUT/services.env" <<EOF
PASS_PEDIDOS=$(openssl rand -hex 20)
PASS_CREDITO=$(openssl rand -hex 20)
PASS_DESPACHO=$(openssl rand -hex 20)
PASS_SAGA=$(openssl rand -hex 20)
PASS_RASTREO=$(openssl rand -hex 20)
PASS_FACTURACION=$(openssl rand -hex 20)
PASS_NOTIFICACIONES=$(openssl rand -hex 20)
EOF
printf 'PKI y entornos generados en %s\n' "$OUT"
printf 'NO guardar generated/ en Git; conservar copia segura de ca.key.\n'
