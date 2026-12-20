# Experimentos del Proyecto Final

Procedimientos para una ventana autorizada sobre las VMs existentes. Ejecutar un experimento a la vez. Registrar revisión, configuración efectiva, versión de imágenes, operador, `RUN_ID`, horas UTC y desfase de relojes. Antes de provocar un fallo confirmar recuperación por consola, backups y quorum. Si falta una dependencia redundante, detener y registrar el bloqueo. [Despliegue y reversión](../deployment/README.md)

```bash
export RUN_ID=$(date -u +%Y%m%dT%H%M%SZ)
export EVIDENCE="$HOME/logiandes-chaos/$RUN_ID"
umask 077
mkdir -p "$EVIDENCE"
python3 docs/scripts/monitor-failover.py mark > "$EVIDENCE/eventos.csv"
python3 docs/scripts/monitor-failover.py mark inicio >> "$EVIDENCE/eventos.csv"
```

Añadir al mismo CSV marcas de fallo confirmado, primera recuperación observada y cierre con `monitor-failover.py mark EVENTO`. Guardar capturas y resúmenes sin secretos. Las horas de diagnóstico de dos máquinas solo se restan si se verificó su sincronización.

## Conciliación por RUN_ID

k6 identifica cada pedido como `T7-<RUN_ID>-<VU>-<ITER>`. El humo usa `PF-SMOKE-<RUN_ID>`. Cada RUN_ID corresponde a una corrida y se conserva en la evidencia. Usar `PGHOST`, `PGPORT`, `PGDATABASE`, `PGUSER` y `PGPASSFILE` privados de una identidad SQL de lectura a través de HAProxy. Usar certificados según la configuración aprobada.

```bash
psql -X -w -A -F ',' -v run_id="$RUN_ID" -f chaos/reconcile.sql > "$EVIDENCE/conciliacion.csv"
```

Conciliar HTTP 201 del resumen k6 con las filas del lote. Un timeout puede haber dejado una escritura confirmada en PostgreSQL sin respuesta HTTP. Registrar esas discrepancias y los pedidos no terminales o con Outbox pendiente. La prueba SQL de failover crea un UUID propio, registrado en `run.json`, y se conserva junto al RUN_ID de la sesión. [Métricas agregadas existentes](../services/sql/metrics.sql)

## 1. Caída de nodo de aplicación

**Prerrequisitos.** HAProxy responde al cliente y los backends A y B están sanos. Confirmar que el nodo intervenido no sea el único primario operativo, miembro indispensable de un quorum ni dependencia exclusiva de almacenamiento. Si su apagado afecta dependencias compartidas, registrar el alcance real o posponer. La parada de un servicio HTTP es una variante y se identifica como tal.

**Hipótesis y éxito.** Tras confirmar la caída de VM 210, HAProxy retira A y B sigue sirviendo. Al recuperar A, aparece de nuevo una respuesta de ese backend. Registrar fallos y latencias observados.

```bash
python3 docs/scripts/monitor-failover.py monitor http://192.168.204.20/ --seconds 360 > "$EVIDENCE/http.csv"
```

En consola Proxmox autorizada ejecutar `qm shutdown 210 --timeout 60` y confirmar `qm status 210` antes de marcar el fallo. Si no se apaga normalmente, abortar el ensayo. Guardar el DOWN/UP real de HAProxy con horas, backend y códigos. Recuperar con `qm start 210` y verificar ambas respuestas y las dependencias. Medir retirada y reincorporación con sus eventos y la resolución del muestreo. [Evidencia histórica de HAProxy](../docs/registro-tarea2.md)

## 2. Caída del primario PostgreSQL

**Prerrequisitos.** Confirmar un primario y una réplica sana elegible, quorum etcd, WAL suficiente, nodo correcto y base de ensayo dedicada. El 19/12 APP A quedó como líder y APP B como réplica síncrona con lag 0. Verificar roles y elegibilidad otra vez antes de cualquier ensayo futuro.

**Hipótesis y éxito.** Patroni concuerda en un nuevo líder, HAProxy recupera escritura y el informe identifica RTO, RPO aproximado y ACK confirmados perdidos. Acordar los límites de aceptación para el modo de replicación antes de intervenir.

Usar `PG_TEST_DSN` privado con el puerto de escritura de HAProxy. En la base de ensayo, inicializar una vez:

```bash
python3 data/scripts/failover_probe.py init --expected-db "$TEST_DB"
python3 data/scripts/failover_probe.py run --expected-db "$TEST_DB" --mode "$REPL_MODE" --out "$EVIDENCE/pg"
```

En la VM que **sea** el primario, detener solo su contenedor Patroni con `sudo docker stop logiandes-patroni` y marcar inmediatamente desde la terminal de medición al confirmar la parada:

```bash
python3 data/scripts/failover_probe.py mark --out "$EVIDENCE/pg" --event fallo_confirmado
# Tras finalizar el generador y confirmar el nuevo líder vía HAProxy:
python3 data/scripts/failover_probe.py report --out "$EVIDENCE/pg"
```

Registrar `patronictl list`, modo confirmado, marcador, primer ACK posterior y resumen JSON. RTO se mide del marcador al primer COMMIT confirmado posterior. Pérdida es la diferencia entre los ACK registrados y las filas recuperadas de esa corrida. RPO temporal es una estimación del script a partir de los ACK persistidos antes del fallo. Al finalizar arrancar el contenedor anterior y comprobar que se reincorpora como réplica según Patroni. Evitar promoverlo manualmente o tocar sus volúmenes. [Ensayos PostgreSQL existentes](../docs/registro-tarea3.md)

## 3. Caída del consumidor de Facturación

**Prerrequisitos.** Identificar quién consume `q.facturacion`, anotar sus réplicas y el estado de KEDA y confirmar que solo una modalidad (Docker o K3s) tiene consumidores. Verificar readiness AMQP, profundidad inicial y continuidad del orquestador y relay.

**Hipótesis y éxito.** La cola acumula trabajo durante la ausencia del consumidor y drena tras recuperarlo. Cada pedido confirmado del lote tiene una factura y no se repite la factura de un mensaje reentregado. Medir inicio, ausencia confirmada, retorno y cola drenada.

- En modalidad Docker, desde APP B y el directorio de servicios: `sudo docker compose -f compose.app-b.yml stop facturacion`. Para recuperar: `sudo docker compose -f compose.app-b.yml start facturacion`.
- En modalidad K3s con una réplica activa, seleccionar el pod de Facturación por `app=worker-facturacion`, registrar su nombre y eliminar ese pod mediante `kubectl -n logiandes delete pod "$FACTURACION_POD" --wait=false` durante la carga autorizada. Observar la sustitución por Deployment/KEDA. El controlador puede acortar la ausencia. No atribuir backlog ni reentrega si no se observaron.
- Generar el lote con el perfil aprobado y el mismo RUN_ID. Comparar `messages_ready`, `messages_unacknowledged`, consumidores, DLQ y conciliación antes y después. Si no hay evidencia del mismo `message_id` reentregado, reportar ausencia de facturas duplicadas en el lote y dejar pendiente la demostración aislada de reentrega. Recuperar la modalidad inicial sin arrancar consumidores competidores.

### Preparación para repetir los tres ensayos

Los ensayos del 19/12 quedaron documentados en el [cierre técnico](../docs/proyecto-final/resultados.md#19-de-diciembre-de-2026). Para una nueva ventana autorizada, usar los [comandos PowerShell y SSH](ventana-powershell.md). Si APP A sigue como líder, no repetir su apagado según el ensayo de aplicación.

Reservar ventanas separadas. Usar un `RUN_ID` y directorio de evidencias por ensayo, relojes sincronizados, objetivos RTO/RPO acordados y acceso de recuperación comprobado. Registrar línea base, fallo confirmado, primera respuesta o ACK posterior, recuperación y conciliación al terminar. Pasar al siguiente ensayo solo después de verificar el estado inicial de las dependencias.

| Ensayo | Prerrequisitos y criterio para iniciar | Evidencia y recuperación |
| --- | --- | --- |
| APP A (VM 210) | Validar ambos backends, quórum de etcd y RabbitMQ sin APP A, primario PostgreSQL accesible en APP B, consola Proxmox y pedidos autenticados exitosos antes de intervenir. Cancelar si APP A sostiene por sí sola una dependencia crítica. [Procedimiento](#1-caída-de-nodo-de-aplicación) · [Carga y conciliación](../deployment/pendientes-final.md#1-caída-de-app-a-con-pedidos-autenticados) | Registrar DOWN/UP de HAProxy y HTTP 201 durante la caída con el mismo RUN_ID. Encender APP A por consola, verificar tráfico A/B y dependencias, esperar el drenaje y conciliar respuestas y pedidos. Separar continuidad HTTP de recuperación de la SAGA. |
| Primario PostgreSQL | Confirmar quién es el primario, réplica elegible y al día, modo de replicación, quórum de etcd y base de prueba dedicada. La comprobación de WAL y elegibilidad es obligatoria antes de detener Patroni. [Procedimiento](#2-caída-del-primario-postgresql) | Guardar marcadores, ACK y filas recuperadas con `failover_probe.py`. Medir RTO y RPO y contar ACK perdidos. Comprobar un único líder y escritura vía HAProxy. Reincorporar el contenedor anterior y confirmar rol de réplica sin tocar volúmenes. |
| Consumidor de Facturación | Identificar modalidad activa, consumidor de `q.facturacion`, cola y DLQ iniciales, relay operativo y capacidad de recuperación. En K3s confirmar que existe una réplica disponible para el ensayo. [Procedimiento](#3-caída-del-consumidor-de-facturación) | Registrar consumidor ausente, cola lista y no confirmada, retorno y drenaje. Recuperar la modalidad original sin activar un consumidor Docker competidor. Conciliar facturas y duplicados. Solo atribuir reentrega si se observó el mismo `message_id`. |

## 4. Pedido autenticado extremo a extremo

**Prerrequisitos.** WAF accesible con CA confiable, JWT vigente con rol `cliente-corporativo` y audiencia `logi-api`, relay y consumidores activos, PostgreSQL de lectura y Tempo mediante un port-forward local ya autorizado.

**Hipótesis y éxito.** Un POST explícito devuelve HTTP 201 y el mismo pedido alcanza estado confirmado en pedido y SAGA, tiene un Outbox de creación publicado y sin mensajes pendientes para ese pedido, una factura y una notificación de confirmación persistida. Tempo incluye spans HTTP, PostgreSQL, Outbox, publicación y consumo bajo el mismo trace ID. La notificación verificada es el registro de negocio persistido.

```bash
(
  read -rs -p 'JWT de prueba: ' LOGI_JWT; printf '\n'
  export LOGI_JWT
  python3 chaos/smoke-order.py --create-test-order --run-id "$RUN_ID" \
    --waf-url "$WAF_URL" --ca-file "$WAF_CA" --tempo-url http://127.0.0.1:3200
) | tee "$EVIDENCE/pedido-humo.jsonl"
```

En Bash usar `set -o pipefail` para que `tee` no oculte un fallo. La sonda funcional emite un único POST, sin reintentos automáticos. Exige entregas procesadas del mismo pedido en Saga, Crédito, Despacho, Rastreo, Facturación y Notificaciones. Cada span debe identificar su rol, cola y evento esperado y registrar el resultado después de COMMIT y ACK. Un span genérico, una reentrega idempotente o un span de otro pedido no cubren esa evidencia. Si vence el plazo o la respuesta es ambigua, conciliar por nombre antes de iniciar otra corrida. Conservar el pedido y evidencia. Usar el `trace_id` de salida para comprobar los logs correlacionados en Grafana. [Verificación por VM](../deployment/procedimiento-por-vm.md)

## 5. Restauración desde MinIO

**Prerrequisitos.** Confirmar acceso TLS, claves disponibles en Vault/KES, configuración pgBackRest de solo lectura dirigida al repositorio **MinIO** aislado, FULL seleccionado y WAL necesario. Confirmar espacio, propietario y puerto 5544 libre en una VM existente con PostgreSQL de la misma versión mayor. Preparar un directorio de restauración nuevo y vacío, fuera de las rutas y montajes de Patroni. Usar la configuración privada comprobada para el entorno aislado.

**Hipótesis y éxito.** `pgbackrest verify` termina correctamente, la restauración alcanza un estado consistente y una consulta confirma un dato testigo preexistente del respaldo, con valor esperado registrado previamente.

```bash
pgbackrest --config="$MINIO_CONF" --stanza=logiandes info
pgbackrest --config="$MINIO_CONF" --stanza=logiandes verify
test -d "$RESTORE_DIR" && test -z "$(ls -A -- "$RESTORE_DIR")" || exit 1
pgbackrest --config="$MINIO_CONF" --stanza=logiandes --repo=1 \
  --set="$BACKUP_SET" --pg1-path="$RESTORE_DIR" --type=immediate --target-action=pause restore
```

Como usuario de PostgreSQL, iniciar únicamente el PGDATA aislado con los binarios compatibles, socket privado y configuración aprobada:

```bash
pg_ctl -D "$RESTORE_DIR" -l "$RESTORE_LOG" \
  -o "-c config_file=$RESTORE_POSTGRES_CONF -c listen_addresses='' -c port=5544 -c unix_socket_directories=$RESTORE_SOCKET -c archive_mode=off" -w start
psql -X -w -h "$RESTORE_SOCKET" -p 5544 -d "$RESTORE_DB" \
  -c 'SELECT pg_is_in_recovery(), pg_last_wal_replay_lsn();'
psql -X -w -h "$RESTORE_SOCKET" -p 5544 -d "$RESTORE_DB" -f "$RESTORE_CHECK_SQL"
pg_ctl -D "$RESTORE_DIR" -m fast -w stop
```

La configuración aislada debe habilitar hot standby, usar `pg_hba.conf` privado y conservar el `restore_command` de lectura del repositorio MinIO. Revisar el destino efectivo, impedir que siga el primario de producción y comparar el dato con el testigo registrado. Marcar inicio y fin de la copia y hora de validación SQL. Conservar logs y la instancia apagada. [Prueba histórica MinIO](../storage/EVIDENCIAS.md#pgbackrest-repositorio-minio-aislado)

## 6. Escalado de API y consumidores

**Prerrequisitos.** Verificar HPA y KEDA, capacidad de K3s y primario PostgreSQL, scrape por pod, WAF en perfil aprobado compatible con 12 solicitudes/s y consumidores sin duplicación Docker/K3s. Configurar JWT automático con `LOGI_CLIENT_SECRET` y certificado WAF según la guía vigente. Preparar la captura antes de la carga.

**Hipótesis y éxito.** Comparar 4 solicitudes/s habituales con un pico ofrecido de 12/s. Registrar escalado de salida y regreso hacia el mínimo de HPA y de cada ScaledObject, incluyendo el drenaje. Si una cola no supera el objetivo o una réplica no cambia, registrar la observación sin declarar escalado.

```bash
BROKER_SSH=logi-app-a bash tests/tarea7/capturar.sh "$EVIDENCE/muestras"
# En otra terminal, con el mismo RUN_ID y credenciales en el entorno privado:
PERFIL=habitual-3x k6 run --summary-export "$EVIDENCE/k6-resumen.json" \
  --out "json=$EVIDENCE/k6-datos.json" tests/tarea7/pedidos.js
```

Conservar capturas cada 15 s durante línea base, pico y posterior drenaje. Comparar carga ofrecida y HTTP 201 efectivos, p95 de pedidos, 429, errores, iteraciones descartadas, CPU/RAM, réplicas, profundidad y ACK. Registrar la primera y última réplica observada y la resolución del muestreo. Respetar las ventanas de estabilización de HPA y cooldown de KEDA. No reducir umbrales para fabricar un resultado. Recuperar al finalizar la carga y comprobar los mínimos configurados, colas y conciliación. [Perfiles](../load/README.md) · [Guía de Tarea 7](../docs/tarea7/README.md)
