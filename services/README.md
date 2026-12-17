# LogiAndes — servicios Tarea 5

Base de implementación de un productor de pedidos, relay de outbox, orquestador SAGA, dos actores de negocio y tres consumidores idempotentes en Python. El escenario funcional y las pruebas de caída de consumidor y de nodo RabbitMQ se ejecutaron en laboratorio. Los resultados y sus límites están documentados. No incluye datos originales de tareas anteriores ni modifica PostgreSQL/Patroni, MinIO, KES o HAProxy: crea solo `logi_t5.*`. [Resultados y limitaciones](../docs/tarea5/resultados-y-limitaciones.md)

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

## Verificación funcional

En APP A:

```bash
cd ~/services
sudo docker compose -f compose.app-a.yml run --rm --no-deps relay create --count 10
```

Posteriormente consultar métricas en la base mediante `sudo docker exec -i logiandes-patroni psql -U postgres -d postgres < sql/metrics.sql` (en el nodo PostgreSQL líder).

Para la prueba sostenida: el generador admite `create --count 15000 --rate 50 --fail-every 10`. **No equivalen a 50 pedidos/s reales si la CPU emulada no lo sostiene**. Guardar el rendimiento real y las estadísticas de fallas. Para simular un consumidor fuera 60+ segundos, usar `docker compose -f compose.app-b.yml stop notificaciones`, y para reanudar `start notificaciones`. El nodo de RabbitMQ debe detenerse y reponerse únicamente después de verificar mayoría y alarmas.

## Seguridad y límites

- CA RabbitMQ obligatoria y verificación de hostname; TLS 5671. Los permisos se declaran en `messaging/scripts/crear-usuarios.sh`. El relay y el orquestador SAGA comparten las credenciales de `logi-saga`, lo que limita la separación de privilegios entre ambos.
- Outbox y efectos de negocio en transacciones ACID locales; no hay transacción distribuida. Compartir una base PostgreSQL para las tablas del prototipo simplifica el laboratorio, pero no representa propiedad independiente de datos de microservicios productivos.
- Las pruebas con muestras pequeñas finalizaron correctamente. La carga de 15.000 pedidos no terminó de procesarse y la evidencia disponible es insuficiente para afirmar cero pérdidas en esa corrida.
- Siguen pendientes la prueba aislada de reentrega del mismo `message_id` y la medición de los reintentos de 5, 30 y 120 segundos.
- No publicar `.env`, `.pg.env`, ni `t5-entornos-privados.tar.gz`.

## Proyecto Final — Trazas y logs

La API de pedidos, el productor, el relay y los consumidores propagan contexto W3C mediante `traceparent` y `tracestate`. El outbox conserva el contexto en el JSON de la misma transacción. El relay lo extrae antes de publicar y lo envía en cabeceras AMQP. Las filas anteriores sin contexto siguen siendo válidas. Los reintentos conservan el identificador del mensaje y propagan el contexto del intento.

Los procesos emiten logs JSON con `trace_id` y `span_id` cuando hay una traza activa. La instrumentación registra rutas, estado HTTP, transacciones y destinos de mensajería. Los JWT, cuerpos de pedidos y consultas SQL quedan fuera de los atributos de los spans.

La exportación usa OTLP/HTTP cuando el entorno define `OTEL_EXPORTER_OTLP_ENDPOINT` o `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT`. El primero es la URL base y el segundo puede indicar directamente la ruta `/v1/traces`. `OTEL_SERVICE_NAME` permite identificar cada proceso en el colector. Proporcionar cualquier cabecera de autenticación fuera de Git. Sin endpoint configurado, los procesos generan contexto y logs correlacionados sin exportar spans.

Para comprobar el flujo sin servicios reales, ejecutar `python -m unittest discover -s tests -v` desde `services/` con las dependencias instaladas.
