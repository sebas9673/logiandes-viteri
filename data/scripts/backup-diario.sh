#!/bin/sh
# Cron de root en APP A y APP B: solo respalda el lider.
set -eu
rol=$(docker exec -u postgres logiandes-patroni psql -tAc 'SELECT pg_is_in_recovery()')
[ "$rol" = "f" ] || exit 0
tipo=diff
[ "$(date +%u)" = "7" ] && tipo=full
docker exec logiandes-patroni pgbackrest --stanza=logiandes --type="$tipo" backup
