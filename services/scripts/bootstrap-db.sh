#!/bin/bash
# Ejecutar SOLO en APP A, en la VM que sea leader Patroni.
set -euo pipefail
cd "$(dirname "$0")/.."
if [ -e .env ] || [ -e .pg.env ]; then
  echo 'ABORTADO: entornos existentes; no alterar credenciales de un despliegue anterior' >&2
  exit 1
fi
if [ ! -r ../messaging/generated/services.env ]; then
  echo 'Falta ../messaging/generated/services.env; ejecutar en APP A' >&2
  exit 1
fi
if ! sudo docker ps --format '{{.Names}}' | grep -qx logiandes-patroni; then
  echo 'Patroni no esta activo en esta VM' >&2
  exit 1
fi
IS_REPLICA=$(sudo docker exec logiandes-patroni psql -U postgres -d postgres -tAc 'SELECT pg_is_in_recovery()' | tr -d '[:space:]')
if [ "$IS_REPLICA" != f ]; then
  echo 'APP A no es el leader. Crear el rol en el leader actual (no escribir en la replica).' >&2
  exit 1
fi
DB_PASS=$(openssl rand -hex 20)
# Password hexadecimal, sin comillas ni caracteres de control; no mostrar.
sudo docker exec logiandes-patroni psql -U postgres -d postgres -v ON_ERROR_STOP=1 -c \
  "DO \$\$ BEGIN IF NOT EXISTS(SELECT 1 FROM pg_roles WHERE rolname='logi_t5') THEN CREATE ROLE logi_t5 LOGIN PASSWORD '$DB_PASS'; ELSE ALTER ROLE logi_t5 PASSWORD '$DB_PASS'; END IF; END \$\$;"
sudo docker exec -i logiandes-patroni psql -U postgres -d postgres -v ON_ERROR_STOP=1 < sql/schema.sql
sudo docker exec logiandes-patroni psql -U postgres -d postgres -v ON_ERROR_STOP=1 -c \
  'GRANT USAGE ON SCHEMA logi_t5 TO logi_t5; GRANT SELECT,INSERT,UPDATE,DELETE ON ALL TABLES IN SCHEMA logi_t5 TO logi_t5; GRANT USAGE,SELECT ON ALL SEQUENCES IN SCHEMA logi_t5 TO logi_t5;'
umask 077
cat > .pg.env <<ENV
PGHOST=10.0.21.2
PGPORT=5432
PGDATABASE=postgres
PGUSER=logi_t5
PGPASSWORD=$DB_PASS
ENV
cp ../messaging/generated/services.env .env
chmod 600 .env .pg.env
# Un solo archivo para trasladar las variables entre VM sin versionarlas.
tar -czf t5-entornos-privados.tar.gz .pg.env .env
chmod 600 t5-entornos-privados.tar.gz
echo 'Esquema logi_t5 y rol PostgreSQL creados. Entornos privados preparados para APP A y B.'
