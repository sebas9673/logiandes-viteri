#!/bin/sh
# Ejecutar en una VM con RabbitMQ levantado, desde messaging/.
set -eu
sudo docker compose exec -T rabbitmq rabbitmqctl cluster_status
sudo docker compose exec -T rabbitmq rabbitmq-diagnostics -q listeners
sudo docker compose exec -T rabbitmq rabbitmqctl list_queues name type durable leader members
