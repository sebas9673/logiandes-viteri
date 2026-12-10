# LogiAndes — servicios Tarea 5

Base de implementación de un productor de pedidos, relay de outbox, orquestador SAGA, dos actores de negocio y tres consumidores idempotentes en Python. **No acredita resultados de carga sin ejecutarlos**. No incluye datos originales de tareas anteriores ni modifica PostgreSQL/Patroni, MinIO, KES o HAProxy: crea solo `logi_t5.*`.

## Organización

- `logiandes5/producer.py`: `pedidos` + evento `pedido.creado` en la misma transacción.
- `logiandes5/relay.py`: publica filas `outbox` con confirmaciones RabbitMQ; marca como enviadas *después* de recibir confirmación; puede reenviar tras caída y los consumidores soportan duplicados.
- `logiandes5/consumer.py`: `basic_ack` manual después de commit, `prefetch_count=10`, `mensajes_procesados` insertado en misma transacción del efecto; reintentos 5/30/120s para consumidores de eventos, `nack(requeue=True)` y `delivery-limit` del broker para comandos.
- `logiandes5/domains.py`: SAGA, crédito, despacho, rastreo, facturación y notificaciones. **Las notificaciones son registros persistentes simulados, no correos externos**.
- `sql/schema.sql`: objetos aislados en PostgreSQL de la Tarea 3, `sql/metrics.sql`: consultas.
- `compose.app-a.yml` y `compose.app-b.yml`: servicios repartidos entre las VM sin tocar sus contenedores previos.

## Preparación en APP A (Ubuntu, desde `~/services`)

```bash
sudo bash scripts/bootstrap-db.sh
sudo docker compose -f compose.app-a.yml config --quiet
sudo docker compose -f compose.app-a.yml up -d --build
```

El script requiere que APP A sea el líder de PostgreSQL y que `sudo docker exec logiandes-patroni psql -U postgres -d postgres` funcione por socket local. Si no hay autenticación local, **no cambiar `pg_hba.conf` a ciegas**: revisar autenticación y ejecutar la inicialización de base antes de proseguir. El script nunca imprime contraseñas y se detiene si ya hay entornos. `services/.pg.env` solo contiene acceso DB; `.env` contiene contraseñas RabbitMQ solo para la sustitución de Compose. Los contenedores reciben únicamente la contraseña RabbitMQ de su rol; la del usuario `logiadmin` NO se usa.

Copiar `services/` de tu repositorio a APP A y APP B por los alias SSH ya configurados. Copiar `t5-entornos-privados.tar.gz` desde APP A a APP B de forma privada (por PowerShell con scp), extraer dentro de `~/services` con `tar xzf`; **no incluir este archivo en Git**.

En APP B:

```bash
cd ~/services
sudo docker compose -f compose.app-b.yml config --quiet
sudo docker compose -f compose.app-b.yml up -d --build
```

## Verificación funcional (no ejecutar carga todavía)

En APP A:

```bash
cd ~/services
sudo docker compose -f compose.app-a.yml run --rm --no-deps relay create --count 10
```

Posteriormente consultar métricas en la base mediante `sudo docker exec -i logiandes-patroni psql -U postgres -d postgres < sql/metrics.sql` (en el nodo PostgreSQL líder).

Para la prueba sostenida: el generador admite `create --count 15000 --rate 50 --fail-every 10`. **No equivalen a 50 pedidos/s reales si la CPU emulada no lo sostiene**. Guardar el rendimiento real y las estadísticas de fallas. Para simular un consumidor fuera 60+ segundos, usar `docker compose -f compose.app-b.yml stop notificaciones`, y para reanudar `start notificaciones`. El nodo de RabbitMQ debe detenerse y reponerse únicamente después de verificar mayoría y alarmas.

## Seguridad y límites

- CA RabbitMQ obligatoria y verificación de hostname; TLS 5671. Un usuario de RabbitMQ por rol y permisos declarados en `messaging/scripts/crear-usuarios.sh`.
- Outbox y efectos de negocio en transacciones ACID locales; no hay transacción distribuida. Compartir una base PostgreSQL para las tablas del prototipo simplifica el laboratorio, pero no representa propiedad independiente de datos de microservicios productivos.
- La prueba de fallos es una actividad **pendiente** hasta ejecutar y medir; no inferir cero pérdidas por la sola presencia de colas de quorum.
- No publicar `.env`, `.pg.env`, ni `t5-entornos-privados.tar.gz`.
