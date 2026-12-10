#!/bin/sh
# Ejecutar solo DESPUÉS de verificar 3 miembros en cluster_status.
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
cd "$ROOT"
sudo docker cp definitions.json logi-rabbitmq:/tmp/logiandes-definitions.json
sudo docker exec logi-rabbitmq rabbitmqctl import_definitions /tmp/logiandes-definitions.json
sudo docker exec logi-rabbitmq rabbitmqctl list_queues name type durable leader members
